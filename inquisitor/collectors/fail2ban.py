"""Health of the fail2ban brute-force defence.

fail2ban is a control, not a log: this collector watches whether the control
is still armed. A jail that was disabled, a server that died, a filter that
watches no file and a ban database that was wiped are all preconditions to a
brute-force attempt that nothing would slow down. Authentication failures
themselves belong to `accounts`, and the hashes of the files under
/etc/fail2ban to `fim`.

The state comes from fail2ban's own ban database and from systemd, never
from the control socket. Since fail2ban 1.x the Debian package runs the
server under a dedicated account and leaves its socket in mode 0700, so
connecting to it would mean granting the whole agent CAP_DAC_OVERRIDE, which
is write access to every file on the host, for one optional collector.
Opening the database read-only needs CAP_DAC_READ_SEARCH, which the agent
already holds for /etc/shadow.

What the socket could tell and the database cannot: whether the server still
answers. A wedged server, with a live process and a database nobody writes
to, looks healthy here. `service_active` and `server_running` catch a server
that died, not one that stopped replying, and that is the price of not
widening the privilege. The same goes for the per-filter failure counters,
which only ever existed in the running server's memory.

Banned addresses are deliberately never exposed as metrics. A label per
address is unbounded cardinality: one scanner can create thousands of series
that never die. Per-address detail goes to the journal only, capped at
MAX_LOGGED_ENTRIES per jail, while the metrics stay aggregated counts.

Most hosts do not run fail2ban, so a missing installation is reported as
`tool_unavailable` and nothing else, not even a service check. Only
`fail2ban_expected` turns a missing or dead fail2ban into an anomaly, on the
hosts where it is actually part of the defence.

Options:
  fail2ban_expected  True when fail2ban is required on this host, so that an
                     inactive service or a dead server counts as an anomaly.
  config_dir         Presence test for the installation itself. No metric
                     beyond `tool_unavailable` is emitted when it is absent,
                     which keeps every host without fail2ban silent.
  database_path      Ban database, opened read-only.
  pid_path           Pid file written by the server, used with /proc to tell
                     a live server from a stale pid file.
  ban_window         Width of the recent-ban window, in `journalctl --since`
                     form, passed through as the `window` label.
  max_jails          Upper bound on the jails inspected individually, so a
                     misconfigured host cannot turn one collection into
                     hundreds of queries.
  command_timeout    Seconds allowed to the systemctl call.
"""

from __future__ import annotations

from contextlib import closing
from dataclasses import dataclass
from pathlib import Path
from sqlite3 import Connection, Error as SqliteError, connect
from time import time
from typing import ClassVar, Iterator, Mapping, Sequence
from urllib.parse import quote

from ..metrics import Metric, gauge
from ..registry import Collector, Context, Tier, register
from ..util import (
    file_mtime,
    is_directory,
    is_regular_file,
    proc_file,
    read_text,
    run_command,
    window_seconds,
)
from ._common import MAX_LOGGED_ENTRIES, diff_metrics

_DEFAULT_COMMAND_TIMEOUT = 5.0
_DEFAULT_MAX_JAILS = 32
_DEFAULT_CONFIG_DIR = "/etc/fail2ban"
_DEFAULT_DATABASE = "/var/lib/fail2ban/fail2ban.sqlite3"
_DEFAULT_PID = "/run/fail2ban/fail2ban.pid"
_DEFAULT_BAN_WINDOW = "1h"

#: Seconds waited for the database lock. The server holds it for the length
#: of one ban, so a short wait is enough and a long one would hold the tier.
_DATABASE_TIMEOUT = 5.0

#: Tables this collector reads. Their absence means fail2ban changed its
#: schema, which is reported rather than guessed around.
_EXPECTED_TABLES = frozenset({"jails", "bans", "bips", "logs"})

#: Command name of the server process, as /proc reports it.
_SERVER_COMM = "fail2ban-server"

_HELP_TOOL = "1 when a tool this collector relies on is not installed"
_HELP_SERVICE_ACTIVE = "1 when the fail2ban service is active"
_HELP_SERVICE_INACTIVE = "1 when fail2ban is expected on this host but not active"
_HELP_SERVER_RUNNING = "1 when the server process named in the pid file is alive"
_HELP_SERVER_DEAD = "1 when fail2ban is expected but its server process is not alive"
_HELP_JAILS = "Number of jails the server last recorded as enabled"
_HELP_JAILS_UNEXPECTED = "Jails absent from the baseline"
_HELP_JAILS_MISSING = "Jails present in the baseline and no longer enabled"
_HELP_JAIL_BANNED = "Addresses currently banned by a jail"
_HELP_JAIL_RECENT = "Bans recorded by a jail within the window"
_HELP_JAIL_LOG_FILES = "Log files a jail filter is following"
_HELP_DATABASE_PRESENT = "1 when the fail2ban ban database file is present"
_HELP_DATABASE_AGE = "Seconds since the ban database was last written"
_HELP_DATABASE_UNREADABLE = "1 when the ban database is present but cannot be read"
_HELP_DATABASE_VERSION = "Schema version fail2ban declares in its ban database"


@dataclass(frozen=True, slots=True)
class _JailState:
    """What the ban database knows about one jail."""

    banned: int
    recent: int
    log_files: int
    addresses: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class _DatabaseState:
    """One read of the ban database."""

    version: int | None
    jails: tuple[str, ...]
    states: Mapping[str, _JailState]


def _database_uri(path: Path) -> str:
    """Return the read-only URI of a database path.

    The path comes from the configuration, so it is percent encoded: a "?"
    in it would otherwise be read as the start of the URI query.
    """
    return f"file:{quote(str(path))}?mode=ro"


def _missing_tables(database: Connection) -> frozenset[str]:
    """Return the expected tables the database does not carry."""
    found = {
        str(row[0])
        for row in database.execute("SELECT name FROM sqlite_master WHERE type = 'table'")
    }
    return frozenset(_EXPECTED_TABLES - found)


def _schema_version(database: Connection) -> int | None:
    """Read the schema version fail2ban stores in its own table.

    Its own failure is swallowed rather than reported: the version is a
    convenience, so a fail2ban that stopped carrying that table must not
    make the collector blind to the jails it still describes.
    """
    try:
        row = database.execute("SELECT version FROM fail2banDb").fetchone()
    except SqliteError:
        return None
    if row is None:
        return None
    try:
        return int(row[0])
    except (TypeError, ValueError):
        return None


def _enabled_jails(database: Connection) -> tuple[str, ...]:
    """Return the jails the server last recorded as enabled."""
    return tuple(
        str(row[0])
        for row in database.execute("SELECT name FROM jails WHERE enabled = 1 ORDER BY name")
    )


def _counts(database: Connection, query: str, parameters: Sequence[object]) -> dict[str, int]:
    """Run a "jail, count" grouped query into a mapping."""
    return {str(row[0]): int(row[1]) for row in database.execute(query, tuple(parameters))}


def _jail_addresses(database: Connection, jail: str, now: float) -> tuple[str, ...]:
    """Return the addresses a jail currently bans, capped for the journal."""
    rows = database.execute(
        "SELECT ip FROM bips WHERE jail = ? AND (bantime < 0 OR timeofban + bantime > ?) "
        "ORDER BY timeofban DESC LIMIT ?",
        (jail, now, MAX_LOGGED_ENTRIES),
    )
    return tuple(str(row[0]) for row in rows)


def _read_database(path: Path, now: float, window: int, limit: int) -> _DatabaseState | str:
    """Read the ban database read-only, or return why it could not be read.

    Every query is bounded: the counts are grouped by the database itself and
    the addresses are capped per jail, so a host carrying a hundred thousand
    bans never loads them into the agent.
    """
    try:
        with closing(connect(_database_uri(path), uri=True, timeout=_DATABASE_TIMEOUT)) as database:
            missing = _missing_tables(database)
            if missing:
                return f"schema has no {', '.join(sorted(missing))} table"
            jails = _enabled_jails(database)
            # A negative bantime is fail2ban's way of writing "never expires".
            banned = _counts(
                database,
                "SELECT jail, COUNT(*) FROM bips WHERE bantime < 0 OR timeofban + bantime > ? "
                "GROUP BY jail",
                (now,),
            )
            recent = _counts(
                database,
                "SELECT jail, COUNT(*) FROM bans WHERE timeofban >= ? GROUP BY jail",
                (now - window,),
            )
            files = _counts(database, "SELECT jail, COUNT(*) FROM logs GROUP BY jail", ())
            states = {
                jail: _JailState(
                    banned=banned.get(jail, 0),
                    recent=recent.get(jail, 0),
                    log_files=files.get(jail, 0),
                    addresses=_jail_addresses(database, jail, now),
                )
                for jail in jails[:limit]
            }
            return _DatabaseState(
                version=_schema_version(database), jails=jails, states=states
            )
    except SqliteError as failure:
        return str(failure)


def _server_pid(path: Path) -> int | None:
    """Read the pid the server wrote, None when the file says nothing usable."""
    content = read_text(path)
    if content is None:
        return None
    try:
        return int(content.split()[0])
    except (IndexError, ValueError):
        return None


def _is_server(pid: int) -> bool:
    """Tell whether a pid is the fail2ban server and not a recycled number.

    A pid file outlives the process that wrote it when the server is killed,
    and the kernel reuses pids, so the command name is checked too.
    """
    comm = read_text(proc_file(pid, "comm"))
    return comm is not None and comm.strip() == _SERVER_COMM


@register
class Fail2banCollector(Collector):
    """Detect a fail2ban that is installed but no longer defending."""

    name = "fail2ban"
    tier = Tier.SLOW
    description = "fail2ban service health, jail inventory and ban activity"
    defaults: ClassVar[Mapping[str, str]] = {
        "fail2ban_expected": "false",
        "config_dir": _DEFAULT_CONFIG_DIR,
        "database_path": _DEFAULT_DATABASE,
        "pid_path": _DEFAULT_PID,
        "ban_window": _DEFAULT_BAN_WINDOW,
        "max_jails": "32",
        "command_timeout": "5",
    }

    def collect(self, context: Context) -> Iterator[Metric]:
        """Yield the fail2ban samples, never raising."""
        try:
            yield from self._probe(context)
        except Exception as failure:  # pylint: disable=broad-exception-caught
            context.log.warning("fail2ban probe failed: %s", failure)

    def _probe(self, context: Context) -> Iterator[Metric]:
        """Run every section, stopping early when fail2ban is not installed."""
        expected = context.option_bool("fail2ban_expected", False)
        if not is_directory(context.option("config_dir", _DEFAULT_CONFIG_DIR)):
            yield gauge("tool_unavailable", 1, labels={"tool": "fail2ban"}, help_text=_HELP_TOOL)
            if expected:
                context.log.warning("fail2ban is expected on this host but is not installed")
                yield gauge("server_dead", 1, help_text=_HELP_SERVER_DEAD, anomaly=True)
            return
        yield gauge("tool_unavailable", 0, labels={"tool": "fail2ban"}, help_text=_HELP_TOOL)
        yield from self._service_state(context, expected)
        yield from self._server_state(context, expected)
        yield from self._database(context)

    def _service_state(self, context: Context, expected: bool) -> Iterator[Metric]:
        """Expose whether systemd still keeps the fail2ban unit running.

        Read alongside the server process on purpose: the unit can sit in
        "active" while the server behind it is gone, and a check that only
        asked systemd would call that host protected.
        """
        timeout = context.option_float("command_timeout", _DEFAULT_COMMAND_TIMEOUT)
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

    def _server_state(self, context: Context, expected: bool) -> Iterator[Metric]:
        """Expose whether the server process named in the pid file is alive."""
        path = Path(context.option("pid_path", _DEFAULT_PID))
        pid = _server_pid(path)
        running = pid is not None and _is_server(pid)
        if not running:
            context.log.warning(
                "fail2ban server process is not alive, pid file %s reports %s",
                path,
                pid if pid is not None else "nothing",
            )
        yield gauge("server_running", 1 if running else 0, help_text=_HELP_SERVER_RUNNING)
        if expected:
            yield gauge(
                "server_dead",
                0 if running else 1,
                help_text=_HELP_SERVER_DEAD,
                anomaly=True,
            )

    def _database(self, context: Context) -> Iterator[Metric]:
        """Read the ban database, which is the only window on the jails.

        Presence and age come first and keep their own series: a wiped or
        frozen database is the observable part of a destroyed ban history,
        whatever the schema inside turns out to be.
        """
        path = Path(context.option("database_path", _DEFAULT_DATABASE))
        present = is_regular_file(path)
        yield gauge("database_present", 1 if present else 0, help_text=_HELP_DATABASE_PRESENT)
        if not present:
            context.log.warning("fail2ban ban database is absent: %s", path)
            yield gauge(
                "database_unreadable", 0, help_text=_HELP_DATABASE_UNREADABLE, anomaly=True
            )
            return
        mtime = file_mtime(path)
        if mtime is not None:
            yield gauge(
                "database_age_seconds", max(0.0, time() - mtime), help_text=_HELP_DATABASE_AGE
            )
        window = context.option("ban_window", _DEFAULT_BAN_WINDOW).strip() or _DEFAULT_BAN_WINDOW
        state = _read_database(
            path,
            time(),
            window_seconds(window),
            context.option_int("max_jails", _DEFAULT_MAX_JAILS),
        )
        if isinstance(state, str):
            context.log.warning("fail2ban ban database %s cannot be read: %s", path, state)
            yield gauge(
                "database_unreadable", 1, help_text=_HELP_DATABASE_UNREADABLE, anomaly=True
            )
            return
        yield gauge("database_unreadable", 0, help_text=_HELP_DATABASE_UNREADABLE, anomaly=True)
        if state.version is not None:
            yield gauge("database_version", state.version, help_text=_HELP_DATABASE_VERSION)
        yield from self._jails(context, state, window)

    def _jails(self, context: Context, state: _DatabaseState, window: str) -> Iterator[Metric]:
        """Inventory the enabled jails and compare them to the baseline."""
        yield gauge("jails_configured", len(state.jails), help_text=_HELP_JAILS)
        diff = context.baseline.diff_set("jails", set(state.jails))
        if diff.added:
            context.log.warning("jails not in baseline: %s", sorted(diff.added))
        if diff.removed:
            context.log.warning("baseline jails no longer enabled: %s", sorted(diff.removed))
        yield from diff_metrics(
            diff,
            "jails_unexpected",
            "jails_missing",
            help_unexpected=_HELP_JAILS_UNEXPECTED,
            help_missing=_HELP_JAILS_MISSING,
        )
        left_out = len(state.jails) - len(state.states)
        if left_out > 0:
            context.log.warning(
                "jail inspection stopped after %d jails, %d left out", len(state.states), left_out
            )
        for jail in sorted(state.states):
            yield from self._jail_metrics(context, jail, state.states[jail], window)

    @staticmethod
    def _jail_metrics(
        context: Context, jail: str, jail_state: _JailState, window: str
    ) -> Iterator[Metric]:
        """Turn what the database holds on one jail into its samples.

        The recent count is a gauge over a window and not a counter: the ban
        history is purged on `dbpurgeage`, so a total read from the database
        would fall back and Prometheus would read every purge as a reset.
        """
        labels = {"jail": jail}
        yield gauge("jail_banned", jail_state.banned, labels=labels, help_text=_HELP_JAIL_BANNED)
        yield gauge(
            "jail_bans_recent",
            jail_state.recent,
            labels={"jail": jail, "window": window},
            help_text=_HELP_JAIL_RECENT,
        )
        yield gauge(
            "jail_log_files", jail_state.log_files, labels=labels, help_text=_HELP_JAIL_LOG_FILES
        )
        if jail_state.addresses:
            context.log.warning(
                "jail %s currently bans %d addresses: %s",
                jail,
                jail_state.banned,
                " ".join(jail_state.addresses),
            )
