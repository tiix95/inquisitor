"""HTTP surface of an nginx server: log evidence and configuration posture.

Shipped as a separate package, `inquisitor-nginx`, because a web server is
not on every host: the collector module and its configuration fragment are
installed only where nginx actually runs. The agent core knows it as an
optional module and simply does not register it when the file is absent.

What it reads, and nothing else:

  * the tail of each access log, parsed as `combined` or as a JSON
    log_format, to count what happened over a sliding window;
  * the tail of each error log, for the failures nginx reports about
    itself and its upstreams;
  * the configuration files, for the directives that weaken the server or
    blind its own logging.

`nginx -t` is deliberately never run. The unit sets ProtectSystem=strict
and grants no CAP_DAC_OVERRIDE, so /var/log is read-only for the agent,
and a configuration test opens every declared log file for writing: it
would fail for lack of privilege and report a valid configuration as
broken. Posture is therefore read from the configuration text, which also
means `include` directives are not followed; the default file list covers
the Debian layout, and a host that puts its server blocks elsewhere must
extend config_files.

Volumetric findings are NOT flagged as anomalies, on purpose. An
internet-facing server sees hundreds of scan requests an hour, and feeding
that count into the aggregated `inquisitor_collector_anomalies` gauge
would bury every other finding under the background noise of the open
internet. Only the bounded, binary findings are flagged: a server that
announces its version, an open directory listing, a disabled access log, a
weak TLS protocol, a log file that vanished. The volume is exposed as
plain gauges and the alerting rules decide what a burst is.

Nothing here keeps state between runs. Counts come from re-reading a
bounded tail of the log and filtering on the entry timestamp, the same way
the `accounts` collector counts SSH failures. A log busier than
max_read_bytes over the window is reported as truncated rather than
silently under-counted.

Options:
  access_logs         Access logs to parse, literal paths or globs.
  error_logs          Error logs to parse, literal paths or globs.
  config_files        Configuration files scanned for posture directives.
  event_window        Sliding window of the `_recent` gauges, as a systemd
                      time span such as 1h, 30m or 2d.
  max_read_bytes      Upper bound on the bytes read from the tail of one log.
  suspicious_paths    Substrings naming an attack or a scan in a request path.
  suspicious_agents   Substrings naming a scanner in a User-Agent.
  suspicious_methods  HTTP methods that have no business being served.
  large_response_bytes  Response size above which a reply is counted as large.
  slow_request_seconds  Request duration above which a reply is counted as slow.
  weak_tls_protocols  Protocol names that must not appear in ssl_protocols.
  service             Systemd unit whose active state is reported.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from json import JSONDecodeError, loads
from pathlib import Path
from re import compile as re_compile
from time import time
from typing import ClassVar, Iterable, Iterator, Mapping, Sequence

from ..metrics import Metric, gauge
from ..registry import Collector, Context, Tier, register
from ..util import (
    expand_paths,
    file_size,
    read_tail,
    read_text,
    run_command,
    window_seconds,
)
from ._common import MAX_LOGGED_ENTRIES, count_matches, iter_files, normalize_window, sample

_DEFAULT_ACCESS_LOGS = "/var/log/nginx/*access.log"
_DEFAULT_ERROR_LOGS = "/var/log/nginx/*error.log"
_DEFAULT_CONFIG_FILES = (
    "/etc/nginx/nginx.conf, /etc/nginx/conf.d/*.conf, /etc/nginx/sites-enabled/*"
)
_DEFAULT_WINDOW = "1h"
_DEFAULT_READ_BYTES = 4 * 1024 * 1024
_DEFAULT_LARGE_RESPONSE = 10 * 1024 * 1024
_DEFAULT_SLOW_SECONDS = 5.0
_DEFAULT_SERVICE = "nginx.service"
_COMMAND_TIMEOUT = 10.0

# Substrings looked up in the request path, lowercase. They name a resource
# that no legitimate client of a web server asks for: a secret file an
# application left behind, a management endpoint, or an escape out of the
# document root. Kept narrow on purpose, since every entry is also a string
# an administrator may one day use in a legitimate URL.
_DEFAULT_SUSPICIOUS_PATHS = (
    "../, ..%2f, %2e%2e, /..;/, /.env, /.git, /.aws, /.ssh, /.svn, "
    "wp-login.php, wp-admin, xmlrpc.php, phpmyadmin, /vendor/phpunit, "
    "/actuator, /solr/, /cgi-bin/, /etc/passwd, /shell, eval(, base64_decode, "
    "union+select, union%20select, /config.json, /.well-known/../"
)

# Substrings looked up in the User-Agent, lowercase. Only tools whose whole
# purpose is to find a way in. Generic clients (curl, python-requests,
# go-http-client) are deliberately absent: they are what monitoring and API
# clients announce, and flagging them would make the gauge meaningless.
_DEFAULT_SUSPICIOUS_AGENTS = (
    "sqlmap, nikto, nmap scripting engine, masscan, zgrab, dirbuster, "
    "gobuster, feroxbuster, wpscan, hydra, havij, acunetix, nessus, "
    "openvas, netsparker, arachni, whatweb, xsser, commix"
)

_DEFAULT_SUSPICIOUS_METHODS = "TRACE, TRACK, CONNECT, DEBUG, PROPFIND"
_DEFAULT_WEAK_TLS = "SSLv2, SSLv3, TLSv1, TLSv1.1"

#: Patterns looked up in the error log, lowercase, matched as substrings.
_UPSTREAM_PATTERNS = (
    "upstream timed out",
    "no live upstreams",
    "upstream prematurely closed",
    "connect() failed",
    "recv() failed",
    "upstream sent invalid",
)
_LIMIT_REQ_PATTERNS = ("limiting requests",)
_LIMIT_CONN_PATTERNS = ("limiting connections",)
_TLS_PATTERNS = (
    "ssl_do_handshake() failed",
    "ssl handshake",
    "no suitable signature algorithm",
    "unknown ca",
    "certificate verify failed",
    "http request sent to https port",
)
_CRASH_PATTERNS = ("exited on signal",)

#: `is forbidden` and `directory index of` sit with the missing files on
#: purpose: all four are what a scanner walking a document root leaves
#: behind, whether the target was absent or merely closed.
_MISSING_SCRIPT_PATTERNS = (
    "primary script unknown",
    "failed (2: no such file or directory)",
    "is forbidden",
    "directory index of",
)

_MONTHS: Mapping[str, int] = {
    "Jan": 1,
    "Feb": 2,
    "Mar": 3,
    "Apr": 4,
    "May": 5,
    "Jun": 6,
    "Jul": 7,
    "Aug": 8,
    "Sep": 9,
    "Oct": 10,
    "Nov": 11,
    "Dec": 12,
}

# The combined format of Debian's nginx.conf. The referer and agent pair is
# optional so that a plain `main` format still parses: everything before it
# is what the counts are built on.
_COMBINED_RE = re_compile(
    r'^(?P<client>\S+) \S+ (?P<user>\S+) \[(?P<stamp>[^\]]+)\] '
    r'"(?P<request>[^"]*)" (?P<status>\d{3}) (?P<sent>\d+|-)'
    r'(?: "(?P<referer>[^"]*)" "(?P<agent>[^"]*)")?'
)
_CLF_STAMP_RE = re_compile(
    r"^(\d{1,2})/([A-Z][a-z]{2})/(\d{4}):(\d{2}):(\d{2}):(\d{2})\s*([+-]\d{4})?$"
)
_ERROR_RE = re_compile(
    r"^(?P<stamp>\d{4}/\d{2}/\d{2} \d{2}:\d{2}:\d{2}) \[(?P<level>[a-z]+)\]"
)
_SERVER_TOKENS_RE = re_compile(r"^\s*server_tokens\s+(?P<value>[a-z]+)\s*;")
_AUTOINDEX_RE = re_compile(r"^\s*autoindex\s+on\s*;")
_ACCESS_LOG_OFF_RE = re_compile(r"^\s*access_log\s+off\s*;")
_SSL_PROTOCOLS_RE = re_compile(r"^\s*ssl_protocols\s+(?P<value>[^;]+);")

#: Error levels that count as a failure. "warn" and below are noise on a
#: busy server and would make the gauge useless.
_ERROR_LEVELS = frozenset({"error", "crit", "alert", "emerg"})

_HELP_INSTALLED = "1 when nginx is present on this host"
_HELP_SERVICE = "1 when the nginx service is active"
_HELP_LOG_MISSING = "Configured log files that resolve to nothing on disk"
_HELP_REQUESTS = "Requests served over the window"
_HELP_CLIENT_ERRORS = "Replies with a 4xx status over the window"
_HELP_SERVER_ERRORS = "Replies with a 5xx status over the window"
_HELP_NOT_FOUND = "Replies with a 404 status over the window"
_HELP_UNAUTHORIZED = "Replies with a 401 or 403 status over the window"
_HELP_SUSPICIOUS_PATHS = "Requests whose path matches a scan or attack pattern"
_HELP_SUSPICIOUS_AGENTS = "Requests whose User-Agent names a scanning tool"
_HELP_SUSPICIOUS_METHODS = "Requests using an HTTP method that should not be served"
_HELP_LARGE = "Replies larger than large_response_bytes over the window"
_HELP_SLOW = "Replies slower than slow_request_seconds over the window"
_HELP_CLIENTS = "Distinct client addresses seen over the window"
_HELP_TOP_CLIENT = "Requests sent by the single busiest client over the window"
_HELP_PARSE_FAILURES = "Log lines the collector could not parse"
_HELP_TRUNCATED = "1 when the window reaches further back than max_read_bytes allowed"
_HELP_ERRORS = "Error log entries at level error or above over the window"
_HELP_UPSTREAM = "Upstream failures reported over the window"
_HELP_LIMIT_REQ = "Requests rejected by limit_req over the window"
_HELP_LIMIT_CONN = "Connections rejected by limit_conn over the window"
_HELP_TLS = "TLS handshake and certificate errors over the window"
_HELP_CRASH = "Worker process deaths reported over the window"
_HELP_MISSING_SCRIPT = "Requests for a file or index nginx refused to serve"
_HELP_CONFIG_FILES = "Configuration files read by this collector"
_HELP_CONFIG_UNREADABLE = "Configuration files that exist but could not be read"
_HELP_SERVER_TOKENS = "1 when the configuration never turns server_tokens off"
_HELP_AUTOINDEX = "autoindex on directives found in the configuration"
_HELP_ACCESS_LOG_OFF = "access_log off directives found in the configuration"
_HELP_WEAK_TLS = "Weak protocols listed in an ssl_protocols directive"


@dataclass(frozen=True, slots=True)
class _Rules:
    """The thresholds and pattern lists one access log is read against."""

    paths: tuple[str, ...]
    agents: tuple[str, ...]
    methods: frozenset[str]
    large_bytes: int
    slow_seconds: float


@dataclass(frozen=True, slots=True)
class _Scan:
    """The window every log of one run is read against."""

    #: The window as configured, used as a label value.
    window: str
    #: Timestamp below which an entry is out of the window.
    oldest: float
    #: Upper bound on the bytes read from the tail of one log.
    read_bytes: int


@dataclass(frozen=True, slots=True)
class _Request:
    """One parsed access log entry, reduced to what is counted."""

    stamp: float | None
    client: str
    method: str
    path: str
    status: int
    sent: int
    agent: str
    duration: float | None


@dataclass(slots=True)
class _AccessCounts:
    """What one access log says about the window."""

    requests: int = 0
    client_errors: int = 0
    server_errors: int = 0
    not_found: int = 0
    unauthorized: int = 0
    suspicious_paths: int = 0
    suspicious_agents: int = 0
    suspicious_methods: int = 0
    large: int = 0
    slow: int = 0
    timed: int = 0
    parse_failures: int = 0
    oldest: float | None = None
    clients: Counter[str] = field(default_factory=Counter)
    flagged: set[str] = field(default_factory=set)


def _parse_clf_stamp(raw: str) -> float | None:
    """Convert a `10/Oct/2026:13:55:36 +0100` stamp into a Unix timestamp."""
    match = _CLF_STAMP_RE.match(raw.strip())
    if match is None:
        return None
    day, month_name, year, hour, minute, second, offset = match.groups()
    month = _MONTHS.get(month_name)
    if month is None:
        return None
    zone = timezone.utc
    if offset:
        sign = -1 if offset[0] == "-" else 1
        zone = timezone(sign * timedelta(hours=int(offset[1:3]), minutes=int(offset[3:5])))
    try:
        moment = datetime(
            int(year), month, int(day), int(hour), int(minute), int(second), tzinfo=zone
        )
    except ValueError:
        return None
    return moment.timestamp()


def _parse_json_stamp(entry: Mapping[str, object]) -> float | None:
    """Read the timestamp of a JSON log entry, whichever variable wrote it."""
    raw = entry.get("time_iso8601") or entry.get("timestamp") or entry.get("time")
    if isinstance(raw, str):
        try:
            return datetime.fromisoformat(raw.replace("Z", "+00:00")).timestamp()
        except ValueError:
            pass
    local = entry.get("time_local")
    if isinstance(local, str):
        return _parse_clf_stamp(local)
    if isinstance(raw, (int, float)):
        return float(raw)
    return None


def _as_int(value: object) -> int:
    """Read an integer out of a log field, zero when it says nothing."""
    if isinstance(value, bool):
        return 0
    if isinstance(value, (int, float)):
        return int(value)
    if isinstance(value, str):
        try:
            return int(value.strip())
        except ValueError:
            return 0
    return 0


def _as_float(value: object) -> float | None:
    """Read a duration out of a log field, None when it says nothing."""
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return float(value)
    if isinstance(value, str):
        try:
            return float(value.strip())
        except ValueError:
            return None
    return None


def _split_request(request: str) -> tuple[str, str]:
    """Split a request line into its method and its path."""
    parts = request.split(" ", 2)
    if len(parts) < 2:
        return ("", request.strip())
    return (parts[0].strip(), parts[1].strip())


def _parse_json_line(line: str) -> _Request | None:
    """Parse one entry of a JSON log_format."""
    try:
        entry = loads(line)
    except (JSONDecodeError, ValueError):
        return None
    if not isinstance(entry, dict):
        return None
    method = str(entry.get("request_method") or "")
    path = str(entry.get("request_uri") or entry.get("uri") or "")
    if not method or not path:
        method, path = _split_request(str(entry.get("request") or ""))
    return _Request(
        stamp=_parse_json_stamp(entry),
        client=str(entry.get("remote_addr") or entry.get("client") or ""),
        method=method,
        path=path,
        status=_as_int(entry.get("status")),
        sent=_as_int(entry.get("body_bytes_sent") or entry.get("bytes_sent")),
        agent=str(entry.get("http_user_agent") or entry.get("agent") or ""),
        duration=_as_float(entry.get("request_time")),
    )


def _parse_combined_line(line: str) -> _Request | None:
    """Parse one entry of the combined format."""
    match = _COMBINED_RE.match(line)
    if match is None:
        return None
    method, path = _split_request(match.group("request"))
    return _Request(
        stamp=_parse_clf_stamp(match.group("stamp")),
        client=match.group("client"),
        method=method,
        path=path,
        status=int(match.group("status")),
        sent=_as_int(match.group("sent")),
        agent=match.group("agent") or "",
        duration=None,
    )


def _parse_access_line(line: str) -> _Request | None:
    """Parse one access log line, whichever of the two formats wrote it."""
    text = line.strip()
    if not text:
        return None
    if text.startswith("{"):
        return _parse_json_line(text)
    return _parse_combined_line(text)


def _count_access(lines: Iterable[str], oldest: float, rules: _Rules) -> _AccessCounts:
    """Reduce the lines of an access log to the counts of one window.

    A line whose timestamp is older than the window is skipped without being
    counted as a parse failure: the tail read goes further back than the
    window on a quiet server, which is normal and not a format problem.
    """
    counts = _AccessCounts()
    for line in lines:
        entry = _parse_access_line(line)
        if entry is None:
            counts.parse_failures += 1
            continue
        if entry.stamp is not None:
            if entry.stamp < oldest:
                continue
            if counts.oldest is None or entry.stamp < counts.oldest:
                counts.oldest = entry.stamp
        _accumulate(counts, entry, rules)
    return counts


def _accumulate(counts: _AccessCounts, entry: _Request, rules: _Rules) -> None:
    """Fold one in-window entry into the counts."""
    counts.requests += 1
    if entry.client:
        counts.clients[entry.client] += 1
    if 400 <= entry.status < 500:
        counts.client_errors += 1
        if entry.status == 404:
            counts.not_found += 1
        elif entry.status in (401, 403):
            counts.unauthorized += 1
    elif entry.status >= 500:
        counts.server_errors += 1
    path = entry.path.lower()
    if any(pattern in path for pattern in rules.paths):
        counts.suspicious_paths += 1
        _flag(counts, entry.path[:120])
    if entry.agent and any(pattern in entry.agent.lower() for pattern in rules.agents):
        counts.suspicious_agents += 1
        _flag(counts, entry.agent[:120])
    if entry.method and entry.method.upper() in rules.methods:
        counts.suspicious_methods += 1
        _flag(counts, f"{entry.method} {entry.path[:80]}")
    if entry.sent >= rules.large_bytes:
        counts.large += 1
    if entry.duration is not None:
        counts.timed += 1
        if entry.duration >= rules.slow_seconds:
            counts.slow += 1


def _flag(counts: _AccessCounts, entry: str) -> None:
    """Keep a bounded sample of what was flagged, for the journal.

    Bounded because a scan can walk ten thousand distinct paths in an hour:
    only the gauge has to carry that number, never a set in memory.
    """
    if len(counts.flagged) < MAX_LOGGED_ENTRIES:
        counts.flagged.add(entry)


def _was_truncated(path: Path, read_bytes: int, counts_oldest: float | None, oldest: float) -> bool:
    """Tell whether the tail read failed to reach the start of the window.

    Two conditions must hold: the file is bigger than what was read, and the
    oldest entry actually parsed starts after the window does. Either alone
    is ordinary; together they mean the counts are a lower bound.
    """
    size = file_size(path)
    if size is None or size <= read_bytes:
        return False
    return counts_oldest is not None and counts_oldest > oldest


def _log_labels(paths: Sequence[Path]) -> dict[Path, str]:
    """Map each log file to the label value identifying it.

    The file name alone, not the full path: /var/log/nginx is the same
    directory on every Debian host, and the vhost name is what an operator
    reads off the dashboard. Two files sharing a name would collapse into
    one duplicated series, which node_exporter rejects for the whole
    scrape, so in that case every label falls back to the full path.
    """
    names = [path.name for path in paths]
    if len(set(names)) != len(names):
        return {path: str(path) for path in paths}
    return {path: path.name for path in paths}


def _missing_entries(entries: Sequence[str]) -> list[str]:
    """Return the configured entries that resolve to no file at all."""
    return [entry for entry in entries if entry and not expand_paths((entry,))]


def _config_lines(paths: Sequence[Path]) -> tuple[list[str], int]:
    """Read the configuration files, dropping comments and blank lines."""
    lines: list[str] = []
    unreadable = 0
    for path in paths:
        content = read_text(path)
        if content is None:
            unreadable += 1
            continue
        for raw in content.splitlines():
            text = raw.split("#", 1)[0].rstrip()
            if text.strip():
                lines.append(text)
    return (lines, unreadable)


@register
class NginxCollector(Collector):
    """Anomalies visible in the nginx logs, and weaknesses in its setup."""

    name = "nginx"
    tier = Tier.SLOW
    description = "nginx access and error log anomalies, and configuration posture"

    defaults: ClassVar[Mapping[str, str]] = {
        "access_logs": _DEFAULT_ACCESS_LOGS,
        "error_logs": _DEFAULT_ERROR_LOGS,
        "config_files": _DEFAULT_CONFIG_FILES,
        "event_window": _DEFAULT_WINDOW,
        "max_read_bytes": str(_DEFAULT_READ_BYTES),
        "suspicious_paths": _DEFAULT_SUSPICIOUS_PATHS,
        "suspicious_agents": _DEFAULT_SUSPICIOUS_AGENTS,
        "suspicious_methods": _DEFAULT_SUSPICIOUS_METHODS,
        "large_response_bytes": str(_DEFAULT_LARGE_RESPONSE),
        "slow_request_seconds": str(_DEFAULT_SLOW_SECONDS),
        "weak_tls_protocols": _DEFAULT_WEAK_TLS,
        "service": _DEFAULT_SERVICE,
    }

    def collect(self, context: Context) -> Iterable[Metric]:
        # Only files that actually exist count towards presence. option_paths
        # keeps a literal path even when it is absent, by design, so that its
        # disappearance stays visible; here that would turn /etc/nginx/nginx.conf
        # into "nginx is installed" on every host in the fleet, and the posture
        # gauges would then report the missing file as three anomalies.
        access_logs = iter_files(context.option_paths("access_logs"))
        error_logs = iter_files(context.option_paths("error_logs"))
        config_files = iter_files(context.option_paths("config_files"))
        # A file named in both options is read as an access log only. Reading
        # it twice would publish window_truncated twice for the same log
        # label, and node_exporter rejects a whole scrape over one duplicated
        # series: a typo in the configuration would take every metric of the
        # host down with it.
        error_logs = [path for path in error_logs if path not in set(access_logs)]
        present = bool(access_logs or error_logs or config_files)
        yield gauge("installed", 1 if present else 0, help_text=_HELP_INSTALLED)
        if not present:
            context.log.debug("no nginx log or configuration found, nothing to inspect")
            return

        window = normalize_window(context.option("event_window"), _DEFAULT_WINDOW)
        scan = _Scan(
            window=window,
            oldest=time() - window_seconds(window),
            read_bytes=max(4096, context.option_int("max_read_bytes", _DEFAULT_READ_BYTES)),
        )

        yield from self._service_state(context)
        yield from self._missing_logs(context)
        rules = self._rules(context)
        # One label map for both lists: an access log and an error log that
        # share a file name must still end up with two distinct labels.
        labels = _log_labels(access_logs + error_logs)
        for path in access_logs:
            yield from self._access_log(context, path, labels[path], scan, rules)
        for path in error_logs:
            yield from self._error_log(context, path, labels[path], scan)
        yield from self._configuration(context, config_files)

    @staticmethod
    def _rules(context: Context) -> _Rules:
        """Build the pattern lists and thresholds once per run."""
        return _Rules(
            paths=tuple(item.lower() for item in context.option_list("suspicious_paths")),
            agents=tuple(item.lower() for item in context.option_list("suspicious_agents")),
            methods=frozenset(
                item.upper() for item in context.option_list("suspicious_methods")
            ),
            large_bytes=context.option_int("large_response_bytes", _DEFAULT_LARGE_RESPONSE),
            slow_seconds=context.option_float("slow_request_seconds", _DEFAULT_SLOW_SECONDS),
        )

    @staticmethod
    def _service_state(context: Context) -> Iterator[Metric]:
        """Report whether the nginx unit is active."""
        unit = context.option("service", _DEFAULT_SERVICE).strip() or _DEFAULT_SERVICE
        result = run_command(["systemctl", "is-active", unit], timeout=_COMMAND_TIMEOUT)
        active = result.executed and result.stdout.strip() == "active"
        yield gauge(
            "service_active", 1 if active else 0, labels={"unit": unit}, help_text=_HELP_SERVICE
        )

    @staticmethod
    def _missing_logs(context: Context) -> Iterator[Metric]:
        """Report configured log files that resolve to nothing.

        A glob matching nothing counts too: `/var/log/nginx/*access.log`
        resolving to an empty list on a host running nginx is exactly the
        blinding this collector is meant to notice.
        """
        missing = _missing_entries(
            context.option_list("access_logs") + context.option_list("error_logs")
        )
        if missing:
            context.log.warning("nginx log files missing: %s", sample(missing))
        yield gauge(
            "log_missing", len(missing), help_text=_HELP_LOG_MISSING, anomaly=True
        )

    @staticmethod
    def _access_log(
        context: Context, path: Path, label: str, scan: _Scan, rules: _Rules
    ) -> Iterator[Metric]:
        """Report what one access log saw over the window."""
        labels = {"log": label, "window": scan.window}
        content = read_tail(path, limit=scan.read_bytes)
        if content is None:
            context.log.warning("nginx access log unreadable: %s", path)
            return
        counts = _count_access(content.splitlines(), scan.oldest, rules)
        if counts.flagged:
            context.log.info(
                "nginx suspicious requests in %s over %s: %s",
                label,
                scan.window,
                sample(counts.flagged),
            )
        yield gauge("requests_recent", counts.requests, labels=labels, help_text=_HELP_REQUESTS)
        yield gauge(
            "client_errors_recent",
            counts.client_errors,
            labels=labels,
            help_text=_HELP_CLIENT_ERRORS,
        )
        yield gauge(
            "server_errors_recent",
            counts.server_errors,
            labels=labels,
            help_text=_HELP_SERVER_ERRORS,
        )
        yield gauge(
            "not_found_recent", counts.not_found, labels=labels, help_text=_HELP_NOT_FOUND
        )
        yield gauge(
            "unauthorized_recent",
            counts.unauthorized,
            labels=labels,
            help_text=_HELP_UNAUTHORIZED,
        )
        yield gauge(
            "suspicious_paths_recent",
            counts.suspicious_paths,
            labels=labels,
            help_text=_HELP_SUSPICIOUS_PATHS,
        )
        yield gauge(
            "suspicious_agents_recent",
            counts.suspicious_agents,
            labels=labels,
            help_text=_HELP_SUSPICIOUS_AGENTS,
        )
        yield gauge(
            "suspicious_methods_recent",
            counts.suspicious_methods,
            labels=labels,
            help_text=_HELP_SUSPICIOUS_METHODS,
        )
        yield gauge("large_responses_recent", counts.large, labels=labels, help_text=_HELP_LARGE)
        if counts.timed:
            yield gauge("slow_requests_recent", counts.slow, labels=labels, help_text=_HELP_SLOW)
        yield gauge(
            "clients_recent", len(counts.clients), labels=labels, help_text=_HELP_CLIENTS
        )
        yield gauge(
            "top_client_requests_recent",
            counts.clients.most_common(1)[0][1] if counts.clients else 0,
            labels=labels,
            help_text=_HELP_TOP_CLIENT,
        )
        yield gauge(
            "parse_failures_recent",
            counts.parse_failures,
            labels=labels,
            help_text=_HELP_PARSE_FAILURES,
        )
        yield gauge(
            "window_truncated",
            1 if _was_truncated(path, scan.read_bytes, counts.oldest, scan.oldest) else 0,
            labels={"log": label},
            help_text=_HELP_TRUNCATED,
        )

    @staticmethod
    def _error_log(
        context: Context, path: Path, label: str, scan: _Scan
    ) -> Iterator[Metric]:
        """Report what one error log said over the window."""
        labels = {"log": label, "window": scan.window}
        content = read_tail(path, limit=scan.read_bytes)
        if content is None:
            context.log.warning("nginx error log unreadable: %s", path)
            return
        recent: list[str] = []
        failures = 0
        earliest: float | None = None
        for line in content.splitlines():
            match = _ERROR_RE.match(line)
            if match is None:
                continue
            stamp = _parse_error_stamp(match.group("stamp"))
            if stamp is not None:
                if stamp < scan.oldest:
                    continue
                if earliest is None or stamp < earliest:
                    earliest = stamp
            recent.append(line.lower())
            if match.group("level") in _ERROR_LEVELS:
                failures += 1
        yield gauge("error_entries_recent", failures, labels=labels, help_text=_HELP_ERRORS)
        yield gauge(
            "upstream_failures_recent",
            count_matches(recent, _UPSTREAM_PATTERNS),
            labels=labels,
            help_text=_HELP_UPSTREAM,
        )
        yield gauge(
            "limit_req_recent",
            count_matches(recent, _LIMIT_REQ_PATTERNS),
            labels=labels,
            help_text=_HELP_LIMIT_REQ,
        )
        yield gauge(
            "limit_conn_recent",
            count_matches(recent, _LIMIT_CONN_PATTERNS),
            labels=labels,
            help_text=_HELP_LIMIT_CONN,
        )
        yield gauge(
            "tls_errors_recent",
            count_matches(recent, _TLS_PATTERNS),
            labels=labels,
            help_text=_HELP_TLS,
        )
        yield gauge(
            "worker_crashes_recent",
            count_matches(recent, _CRASH_PATTERNS),
            labels=labels,
            help_text=_HELP_CRASH,
        )
        yield gauge(
            "missing_script_recent",
            count_matches(recent, _MISSING_SCRIPT_PATTERNS),
            labels=labels,
            help_text=_HELP_MISSING_SCRIPT,
        )
        yield gauge(
            "window_truncated",
            1 if _was_truncated(path, scan.read_bytes, earliest, scan.oldest) else 0,
            labels={"log": label},
            help_text=_HELP_TRUNCATED,
        )

    @staticmethod
    def _configuration(context: Context, paths: Sequence[Path]) -> Iterator[Metric]:
        """Report the posture directives found in the configuration."""
        lines, unreadable = _config_lines(paths)
        yield gauge("config_files", len(paths), help_text=_HELP_CONFIG_FILES)
        yield gauge("config_unreadable", unreadable, help_text=_HELP_CONFIG_UNREADABLE)

        # Only "off" counts as off. nginx accepts a third value, "build",
        # which replaces the version with the build name in the Server header
        # and the error pages: still an announcement, and one that often
        # carries the version anyway on a self-built binary.
        tokens_off = any(
            (match := _SERVER_TOKENS_RE.match(line)) and match.group("value") == "off"
            for line in lines
        )
        if not tokens_off:
            context.log.info("nginx announces its version: no server_tokens off directive")
        yield gauge(
            "server_tokens_on",
            0 if tokens_off else 1,
            help_text=_HELP_SERVER_TOKENS,
            anomaly=True,
        )

        autoindex = sum(1 for line in lines if _AUTOINDEX_RE.match(line))
        yield gauge("autoindex_directives", autoindex, help_text=_HELP_AUTOINDEX, anomaly=True)

        disabled = sum(1 for line in lines if _ACCESS_LOG_OFF_RE.match(line))
        if disabled:
            context.log.warning("nginx access logging disabled by %d directive(s)", disabled)
        yield gauge(
            "access_log_disabled", disabled, help_text=_HELP_ACCESS_LOG_OFF, anomaly=True
        )

        weak = _weak_protocols(lines, context.option_list("weak_tls_protocols"))
        if weak:
            context.log.warning("nginx accepts weak TLS protocols: %s", sample(weak))
        yield gauge("weak_tls_protocols", len(weak), help_text=_HELP_WEAK_TLS, anomaly=True)


def _parse_error_stamp(raw: str) -> float | None:
    """Convert a `2026/12/29 13:55:36` error log stamp into a timestamp.

    nginx writes the local time of the host, without an offset, so the
    value is read as local time: the agent and the server it watches share
    the same clock and the same zone.
    """
    try:
        return datetime.strptime(raw, "%Y/%m/%d %H:%M:%S").timestamp()
    except ValueError:
        return None


def _weak_protocols(lines: Sequence[str], weak: Sequence[str]) -> set[str]:
    """Return the weak protocol names declared by an ssl_protocols directive."""
    wanted = {item.strip().lower() for item in weak if item.strip()}
    found: set[str] = set()
    for line in lines:
        match = _SSL_PROTOCOLS_RE.match(line)
        if match is None:
            continue
        for name in match.group("value").split():
            if name.strip().lower() in wanted:
                found.add(name.strip())
    return found
