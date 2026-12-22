"""Health of the fail2ban brute-force defence.

fail2ban is a control, not a log: this collector watches whether the
control is still armed. A jail that was disabled, a server socket that no
longer answers, a filter that watches no file and a ban database that was
wiped are all preconditions to a brute-force attempt that nothing would
slow down. Authentication failures themselves belong to `accounts`, and
the hashes of the files under /etc/fail2ban to `fim`.

Banned addresses are deliberately never exposed as metrics. A label per
address is unbounded cardinality: one scanner can create thousands of
series that never die. Per-address detail goes to the journal only, capped
at MAX_LOGGED_ENTRIES per jail, while the metrics stay aggregated counts.

Most hosts do not run fail2ban, so an absent `fail2ban-client` is reported
as `tool_unavailable` and nothing else. Only `fail2ban_expected` turns a
missing or wedged fail2ban into an anomaly, on the hosts where it is
actually part of the defence.

Options:
  fail2ban_expected  True when fail2ban is required on this host, so that
                     an inactive service or an unresponsive server counts
                     as an anomaly.
  command_timeout    Seconds allowed to each fail2ban-client call. The
                     default is 20 rather than the usual 5: `-d` renders
                     every jail, filter and action definition in one go,
                     and on a host carrying many jails that dump takes
                     several seconds to produce.
  max_jails          Upper bound on the jails queried individually, so a
                     misconfigured host cannot turn one collection into
                     hundreds of command invocations.
  database_path      Ban database whose presence and age are stat'ed.
"""

from __future__ import annotations

from pathlib import Path
from time import time
from typing import ClassVar, Iterator, Mapping, Sequence

from ..metrics import Metric, counter, gauge
from ..registry import Collector, Context, Tier, register
from ..util import CommandResult, file_mtime, is_regular_file, run_command, sha256_text
from ._common import MAX_LOGGED_ENTRIES, diff_metrics

_DEFAULT_COMMAND_TIMEOUT = 20.0
_DEFAULT_MAX_JAILS = 32
_DEFAULT_DATABASE = "/var/lib/fail2ban/fail2ban.sqlite3"

#: Characters drawing the ASCII tree fail2ban-client prints around its keys.
_TREE_CHARS = "|`- \t"

_HELP_TOOL = "1 when a tool this collector relies on is not installed"
_HELP_SERVICE_ACTIVE = "1 when the fail2ban service is active"
_HELP_SERVICE_INACTIVE = "1 when fail2ban is expected on this host but not active"
_HELP_RESPONSIVE = "1 when the fail2ban server answers a ping on its socket"
_HELP_UNRESPONSIVE = "1 when fail2ban is expected but its server does not answer"
_HELP_JAILS = "Number of jails currently configured in the running server"
_HELP_JAILS_UNEXPECTED = "Jails absent from the baseline"
_HELP_JAILS_MISSING = "Jails present in the baseline and no longer configured"
_HELP_JAIL_BANNED = "Addresses currently banned by a jail"
_HELP_JAIL_BANNED_TOTAL = "Addresses banned by a jail since the server started"
_HELP_JAIL_FAILED = "Failures currently tracked by a jail filter"
_HELP_JAIL_FAILED_TOTAL = "Failures matched by a jail filter since the server started"
_HELP_JAIL_FILE_LIST = "1 when a file-backed jail filter watches no file at all"
_HELP_CONFIG_CHANGED = "1 when the effective configuration differs from the baseline"
_HELP_DATABASE_PRESENT = "1 when the fail2ban ban database file is present"
_HELP_DATABASE_AGE = "Seconds since the ban database was last written"
_HELP_QUERY_REFUSED = "1 when fail2ban-client is installed but refused this query"


def _refusal(query: str, result: CommandResult) -> Metric:
    """Report a fail2ban-client call that ran and was refused.

    Without this, an agent that cannot reach the fail2ban socket is silent
    rather than alarming: the jail metrics simply stop being emitted, which
    in Prometheus looks the same as a host that never ran fail2ban. The
    series is always emitted, so a refusal shows as a transition from 0 to
    1 and not as a metric appearing out of nowhere. A query that did not
    run at all is already covered by tool_unavailable.
    """
    refused = result.executed and not result.ok
    return gauge(
        "query_refused",
        1 if refused else 0,
        labels={"query": query},
        help_text=_HELP_QUERY_REFUSED,
        anomaly=True,
    )


def _parse_status_fields(lines: Sequence[str]) -> dict[str, str]:
    """Flatten the ASCII tree printed by fail2ban-client into key/value pairs.

    The tree depth carries no information a caller needs, and the key names
    are unique across the whole output, so the drawing characters are
    stripped and every "key: value" line is kept at the same level.
    """
    fields: dict[str, str] = {}
    for line in lines:
        cleaned = line.lstrip(_TREE_CHARS)
        key, separator, value = cleaned.partition(":")
        name = key.strip().lower()
        if separator and name:
            fields[name] = value.strip()
    return fields


def _split_jails(value: str) -> list[str]:
    """Split the comma-and-space separated jail list into jail names."""
    return [name.strip() for name in value.split(",") if name.strip()]


def _parse_count(value: str | None) -> int | None:
    """Parse a fail2ban counter field, returning None when it is not one."""
    if value is None:
        return None
    try:
        return int(value.strip())
    except (TypeError, ValueError):
        return None


@register
class Fail2banCollector(Collector):
    """Detect a fail2ban that is installed but no longer defending."""

    name = "fail2ban"
    tier = Tier.SLOW
    description = "fail2ban service health, jail inventory and ban activity"
    defaults: ClassVar[Mapping[str, str]] = {
        "fail2ban_expected": "false",
        "command_timeout": "20",
        "max_jails": "32",
        "database_path": _DEFAULT_DATABASE,
    }

    def collect(self, context: Context) -> Iterator[Metric]:
        """Yield the fail2ban samples, never raising."""
        try:
            yield from self._probe(context)
        except Exception as failure:  # pylint: disable=broad-exception-caught
            context.log.warning("fail2ban probe failed: %s", failure)

    def _probe(self, context: Context) -> Iterator[Metric]:
        """Run every section, stopping early when the client is absent."""
        timeout = context.option_float("command_timeout", _DEFAULT_COMMAND_TIMEOUT)
        expected = context.option_bool("fail2ban_expected", False)
        yield from self._service_state(context, timeout, expected)
        ping = run_command(["fail2ban-client", "ping"], timeout=timeout)
        if not ping.executed:
            context.log.warning("fail2ban-client is not installed, fail2ban metrics skipped")
            yield gauge(
                "tool_unavailable",
                1,
                labels={"tool": "fail2ban-client"},
                help_text=_HELP_TOOL,
            )
            if expected:
                yield gauge(
                    "server_unresponsive", 1, help_text=_HELP_UNRESPONSIVE, anomaly=True
                )
            return
        yield gauge(
            "tool_unavailable", 0, labels={"tool": "fail2ban-client"}, help_text=_HELP_TOOL
        )
        yield from self._server_state(context, ping.ok and "pong" in ping.stdout.lower(), expected)
        yield from self._jails(context, timeout)
        yield from self._configuration(context, timeout)
        yield from self._database(context)

    def _service_state(
        self, context: Context, timeout: float, expected: bool
    ) -> Iterator[Metric]:
        """Expose whether systemd still keeps the fail2ban unit running.

        Read alongside the server ping on purpose: the unit can sit in
        "active" while the server socket behind it is wedged, and a check
        that only asked systemd would call that host protected.
        """
        result = run_command(["systemctl", "is-active", "fail2ban"], timeout=timeout)
        if not result.executed:
            context.log.warning("systemctl is not installed, fail2ban service state skipped")
            yield gauge(
                "tool_unavailable", 1, labels={"tool": "systemctl"}, help_text=_HELP_TOOL
            )
            return
        active = result.stdout.strip() == "active"
        if not active:
            context.log.warning("fail2ban service is not active: %s", result.stdout.strip())
        yield gauge("service_active", 1 if active else 0, help_text=_HELP_SERVICE_ACTIVE)
        if expected:
            yield gauge(
                "service_inactive",
                0 if active else 1,
                help_text=_HELP_SERVICE_INACTIVE,
                anomaly=True,
            )

    def _server_state(
        self, context: Context, responsive: bool, expected: bool
    ) -> Iterator[Metric]:
        """Expose whether the server answered `fail2ban-client ping`."""
        if not responsive:
            context.log.warning("fail2ban server did not reply pong to a ping")
        yield gauge("server_responsive", 1 if responsive else 0, help_text=_HELP_RESPONSIVE)
        if expected:
            yield gauge(
                "server_unresponsive",
                0 if responsive else 1,
                help_text=_HELP_UNRESPONSIVE,
                anomaly=True,
            )

    def _jails(self, context: Context, timeout: float) -> Iterator[Metric]:
        """Inventory the configured jails and compare them to the baseline."""
        result = run_command(["fail2ban-client", "status"], timeout=timeout)
        yield _refusal("status", result)
        if not result.ok:
            context.log.warning("fail2ban-client status refused: %s", result.stderr.strip())
            return
        fields = _parse_status_fields(result.lines())
        jails = _split_jails(fields.get("jail list", ""))
        yield gauge("jails_configured", len(jails), help_text=_HELP_JAILS)
        diff = context.baseline.diff_set("jails", jails)
        if diff.added:
            context.log.warning("jails not in baseline: %s", list(diff.added))
        if diff.removed:
            context.log.warning("baseline jails no longer configured: %s", list(diff.removed))
        yield from diff_metrics(
            diff,
            "jails_unexpected",
            "jails_missing",
            help_unexpected=_HELP_JAILS_UNEXPECTED,
            help_missing=_HELP_JAILS_MISSING,
        )
        yield from self._jail_details(context, jails, timeout)

    def _jail_details(
        self, context: Context, jails: Sequence[str], timeout: float
    ) -> Iterator[Metric]:
        """Query each jail individually, within the max_jails bound."""
        limit = context.option_int("max_jails", _DEFAULT_MAX_JAILS)
        for index, jail in enumerate(jails):
            if index >= limit:
                context.log.warning(
                    "jail inspection stopped after %d jails, %d left out", limit, len(jails) - limit
                )
                return
            result = run_command(["fail2ban-client", "status", jail], timeout=timeout)
            if not result.ok:
                context.log.warning("status of jail %s refused: %s", jail, result.stderr.strip())
                continue
            yield from self._jail_metrics(context, jail, _parse_status_fields(result.lines()))

    def _jail_metrics(
        self, context: Context, jail: str, fields: Mapping[str, str]
    ) -> Iterator[Metric]:
        """Turn one parsed jail status into its samples.

        The "Total" fields are counters: they restart from zero when the
        server does, which Prometheus already handles, and an increase()
        over them is what separates a jail that is still catching attempts
        from one that has gone deaf while staying configured.
        """
        labels = {"jail": jail}
        banned = _parse_count(fields.get("currently banned"))
        if banned is not None:
            yield gauge("jail_banned", banned, labels=labels, help_text=_HELP_JAIL_BANNED)
        banned_total = _parse_count(fields.get("total banned"))
        if banned_total is not None:
            yield counter(
                "jail_banned_total", banned_total, labels=labels, help_text=_HELP_JAIL_BANNED_TOTAL
            )
        failed = _parse_count(fields.get("currently failed"))
        if failed is not None:
            yield gauge("jail_failed", failed, labels=labels, help_text=_HELP_JAIL_FAILED)
        failed_total = _parse_count(fields.get("total failed"))
        if failed_total is not None:
            yield counter(
                "jail_failed_total", failed_total, labels=labels, help_text=_HELP_JAIL_FAILED_TOTAL
            )
        yield from self._jail_file_list(fields, labels)
        self._log_banned(context, jail, fields.get("banned ip list", ""))

    @staticmethod
    def _jail_file_list(fields: Mapping[str, str], labels: Mapping[str, str]) -> Iterator[Metric]:
        """Report a file-backed filter that watches nothing.

        The metric is emitted only when the output carries a "File list"
        key at all. A jail on the systemd backend prints "Journal matches"
        instead and watches no file by design, so asserting an empty file
        list there would be a permanent false positive.
        """
        if "file list" not in fields:
            return
        yield gauge(
            "jail_file_list_missing",
            0 if fields["file list"] else 1,
            labels=labels,
            help_text=_HELP_JAIL_FILE_LIST,
            anomaly=True,
        )

    @staticmethod
    def _log_banned(context: Context, jail: str, raw: str) -> None:
        """Name the banned addresses in the journal, and only there.

        An address never becomes a label or a metric name: the set is
        attacker-controlled and unbounded, so it would create series that
        outlive the ban by weeks.
        """
        addresses = raw.split()
        if not addresses:
            return
        context.log.warning(
            "jail %s currently bans %d addresses: %s",
            jail,
            len(addresses),
            " ".join(addresses[:MAX_LOGGED_ENTRIES]),
        )

    def _configuration(self, context: Context, timeout: float) -> Iterator[Metric]:
        """Detect a change in the effective fail2ban configuration.

        `-d` renders the configuration fail2ban actually assembled, so a
        change in jail.local, jail.d/*, an action or a filter definition is
        caught without this collector knowing where any of them live.

        The dump embeds secrets: mail destinations, sender addresses and
        the full command line of every action. That is exactly why only its
        hash is ever kept; the dump itself is never logged, never staged in
        the baseline and never exposed as a metric.
        """
        result = run_command(["fail2ban-client", "-d"], timeout=timeout)
        yield _refusal("config", result)
        if not result.ok:
            context.log.warning("fail2ban-client -d refused, configuration hash skipped")
            return
        changed = context.baseline.diff_value("config_digest", sha256_text(result.stdout))
        if changed is None:
            return
        if changed:
            context.log.warning("effective fail2ban configuration differs from the baseline")
        yield gauge(
            "config_changed",
            1 if changed else 0,
            help_text=_HELP_CONFIG_CHANGED,
            anomaly=True,
        )

    def _database(self, context: Context) -> Iterator[Metric]:
        """Stat the ban database, which holds the host's ban history.

        The file is only stat'ed, never opened: its schema is fail2ban's
        private business and a reader here would break at the next upgrade.
        Presence and age are enough, since a wiped or frozen database is
        the observable part of a destroyed ban history.
        """
        path = Path(context.option("database_path", _DEFAULT_DATABASE))
        present = is_regular_file(path)
        yield gauge(
            "database_present", 1 if present else 0, help_text=_HELP_DATABASE_PRESENT
        )
        if not present:
            context.log.warning("fail2ban ban database is absent: %s", path)
            return
        mtime = file_mtime(path)
        if mtime is None:
            return
        yield gauge(
            "database_age_seconds", max(0.0, time() - mtime), help_text=_HELP_DATABASE_AGE
        )
