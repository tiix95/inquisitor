"""Integrity of the logging and audit subsystems.

This collector watches the machinery that records evidence, never the
evidence itself: a host whose auth.log shrank, whose journal was vacuumed
or whose auditd was silenced has lost its ability to testify. Log content
belongs to other collectors: authentication failures to `accounts`,
configuration file hashes to `fim`.

Shrinking is deliberately not computed here. A collector keeps no state
between runs (the baseline records what a trusted host looked like, not a
value that moves at every write), so the raw size and inode of each
watched file are exposed and the alerting rule does the detection: a
negative delta on `inquisitor_logs_file_size_bytes` while
`inquisitor_logs_file_inode` is unchanged is a truncation, whereas a size
reset together with a new inode is an ordinary rotation.

Options:
  watch_logs        Log files whose size and inode are followed.
  journal_dir       Directory holding the persistent journal files.
  event_window      Sliding window used by the `_recent` gauges, as a
                    systemd time span such as 1h, 30m or 2d.
  logging_services  Finite list of services expected to be active.
  audit_expected    True when auditd is required on this host, so that a
                    missing auditd counts as an anomaly.
  log_dir           Directory scanned for world-writable log files.
  max_scan_entries  Upper bound on the files visited by that scan.
"""

from __future__ import annotations

from json import JSONDecodeError, loads
from os import walk
from pathlib import Path
from re import compile as re_compile
from stat import S_ISLNK
from typing import ClassVar, Iterable, Iterator, Mapping, Sequence

from ..metrics import Metric, gauge
from ..registry import Collector, Context, Tier, register
from ..util import file_inode, file_size, is_directory, run_command

# Only the login accounting files are watched by default: they exist on every
# Debian host and are the first thing an intruder trims. The rsyslog files
# (auth.log, syslog, kern.log, daemon.log) are NOT in the default list on
# purpose: on a journald-only host they never exist, and file_missing would
# sit at a permanent non-zero value. This collector keeps no baseline, so it
# cannot tell "never existed" from "deleted". Add them through watch_logs on
# hosts that actually run rsyslog.
_DEFAULT_WATCH_LOGS = "/var/log/wtmp, /var/log/btmp"
_DEFAULT_WINDOW = "1h"
_COMMAND_TIMEOUT = 20.0

#: Patterns looked up in the journal, lowercase, matched as substrings.
_VACUUM_PATTERNS = ("journal cleared", "vacuum", "rotated")
_SEGFAULT_PATTERNS = ("segfault", "general protection fault")
_OOM_PATTERNS = ("out of memory", "oom-killer", "oom_reaper", "oom killer")
_OOPS_PATTERNS = ("oops", "kernel panic", "bug:", "call trace")
_DENIAL_PATTERNS = ('apparmor="denied"', "avc: denied", "avc:  denied")

_WINDOW_RE = re_compile(r"^[0-9]+(?:s|m|h|d|w)$")
_SIZE_RE = re_compile(r"([0-9]+(?:[.,][0-9]+)?)\s*([kmgtp]?)i?b?\b")
_SIZE_UNITS: Mapping[str, int] = {
    "": 1,
    "k": 1024,
    "m": 1024**2,
    "g": 1024**3,
    "t": 1024**4,
    "p": 1024**5,
}

_HELP_SIZE = "Size in bytes of a watched log file"
_HELP_INODE = "Inode of a watched log file, which changes on rotation"
_HELP_FILE_MISSING = "Number of watched log files that are gone or unreadable"
_HELP_TOOL = "1 when a tool this collector relies on is not installed"
_HELP_JOURNAL_USAGE = "Disk space used by the systemd journal in bytes"
_HELP_JOURNAL_FILES = "Number of journal files stored on disk"
_HELP_JOURNAL_BOOTS = "Number of boots still recorded in the journal"
_HELP_JOURNAL_OLDEST = "Unix timestamp of the oldest entry kept in the journal"
_HELP_VACUUM = "Journal clear, vacuum or rotation events over the window"
_HELP_AUDIT_ENABLED = "auditd enabled flag reported by auditctl (2 means locked)"
_HELP_AUDIT_RULES = "Number of audit rules currently loaded"
_HELP_AUDIT_LOST = "Audit events lost by the kernel since boot"
_HELP_AUDIT_BACKLOG = "Audit events waiting in the kernel backlog"
_HELP_AUDIT_DISABLED = "1 when auditd is installed but reports itself disabled"
_HELP_AUDIT_MISSING = "1 when auditd is expected on this host but absent"
_HELP_AUDIT_UNREADABLE = "1 when auditctl is installed but refuses the status read"
_HELP_AUDIT_SERVICE = "1 when the auditd service is active"
_HELP_SERVICE_ACTIVE = "1 when an expected logging service is active"
_HELP_SERVICE_INACTIVE = "Number of expected logging services that are not active"
_HELP_SEGFAULTS = "Kernel segfault messages over the window"
_HELP_OOM = "Kernel out-of-memory messages over the window"
_HELP_OOPS = "Kernel oops, BUG and panic messages over the window"
_HELP_DENIALS = "AppArmor or SELinux denials over the window"
_HELP_WORLD_WRITABLE = "Files under the log directory writable by everyone"



def _normalize_window(raw: str, fallback: str) -> str:
    """Return a safe systemd time span, falling back on a bad value.

    The window reaches both a command line and a label value, so anything
    that is not a plain `<digits><unit>` span is refused.
    """
    value = raw.strip().lower()
    return value if _WINDOW_RE.match(value) else fallback


def _parse_size(text: str) -> int | None:
    """Parse the human readable size printed by journalctl --disk-usage."""
    match = _SIZE_RE.search(text.lower())
    if match is None:
        return None
    try:
        return int(float(match.group(1).replace(",", ".")) * _SIZE_UNITS[match.group(2)])
    except (KeyError, ValueError):
        return None


def _count_matches(lines: Iterable[str], patterns: Sequence[str]) -> int:
    """Count the lines containing at least one of the patterns."""
    return sum(1 for line in lines if any(pattern in line for pattern in patterns))



def _count_journal_files(directory: Path) -> int:
    """Count the journal files stored under a directory."""
    try:
        return sum(1 for entry in directory.rglob("*.journal*") if entry.is_file())
    except OSError:
        return 0


def _parse_audit_status(lines: Sequence[str]) -> dict[str, float]:
    """Parse `auditctl -s`, printed either as "key value" or "key=value".

    Both layouts exist across auditd versions, so consecutive token pairs
    are scanned rather than assuming a fixed field position.
    """
    status: dict[str, float] = {}
    for line in lines:
        tokens = line.replace("=", " ").split()
        for key, raw in zip(tokens, tokens[1:]):
            name = key.strip(":").lower()
            if not name.replace("_", "").isalpha():
                continue
            try:
                status.setdefault(name, float(raw))
            except ValueError:
                continue
    return status


def _world_writable_files(root: Path, max_entries: int) -> tuple[int, bool]:
    """Count world-writable files under a directory, visiting a bounded set.

    Returns the count and whether the walk was cut short by the bound.
    """
    writable = 0
    visited = 0
    for current, _directories, names in walk(root):
        base = Path(current)
        for name in names:
            visited += 1
            if visited > max_entries:
                return writable, True
            try:
                info = (base / name).lstat()
            except OSError:
                continue
            if not S_ISLNK(info.st_mode) and info.st_mode & 0o002:
                writable += 1
    return writable, False


@register
class LogsCollector(Collector):
    """Detect log tampering and a degraded audit subsystem."""

    name = "logs"
    tier = Tier.SLOW
    description = "Log tampering and audit subsystem health"
    defaults: ClassVar[Mapping[str, str]] = {
        "watch_logs": _DEFAULT_WATCH_LOGS,
        "journal_dir": "/var/log/journal",
        "event_window": _DEFAULT_WINDOW,
        "logging_services": "systemd-journald, rsyslog",
        "audit_expected": "false",
        "log_dir": "/var/log",
        "max_scan_entries": "20000",
    }

    def collect(self, context: Context) -> Iterator[Metric]:
        """Yield the logging integrity samples, never raising."""
        sections = (
            self._watched_files,
            self._journal_state,
            self._audit_subsystem,
            self._service_states,
            self._permissions,
        )
        for section in sections:
            try:
                yield from section(context)
            except Exception as failure:  # pylint: disable=broad-exception-caught
                context.log.warning("section %s failed: %s", section.__name__, failure)

    def _watched_files(self, context: Context) -> Iterator[Metric]:
        """Expose the size and inode of each watched log file."""
        missing = 0
        for path in context.option_paths("watch_logs"):
            size = file_size(path)
            inode = file_inode(path)
            if size is None or inode is None:
                missing += 1
                context.log.warning("watched log file missing or unreadable: %s", path)
                continue
            labels = {"file": str(path)}
            yield gauge("file_size_bytes", size, labels=labels, help_text=_HELP_SIZE)
            yield gauge("file_inode", inode, labels=labels, help_text=_HELP_INODE)
        yield gauge(
            "file_missing", missing, help_text=_HELP_FILE_MISSING, anomaly=True
        )

    def _journal_state(self, context: Context) -> Iterator[Metric]:
        """Expose journald storage, retention and clearing events."""
        journal_dir = Path(context.option("journal_dir"))
        yield gauge(
            "journal_files",
            _count_journal_files(journal_dir),
            help_text=_HELP_JOURNAL_FILES,
        )
        usage = run_command(
            ["journalctl", "--disk-usage", "--no-pager"], timeout=_COMMAND_TIMEOUT
        )
        if not usage.executed:
            context.log.warning("journalctl is not installed, journal metrics skipped")
            yield gauge(
                "tool_unavailable",
                1,
                labels={"tool": "journalctl"},
                help_text=_HELP_TOOL,
            )
            return
        size = _parse_size(usage.stdout) if usage.ok else None
        if size is None:
            context.log.warning("journalctl --disk-usage returned no readable size")
        else:
            yield gauge("journal_disk_usage_bytes", size, help_text=_HELP_JOURNAL_USAGE)
        yield from self._journal_boots(context)
        yield from self._journal_events(context)

    def _journal_boots(self, context: Context) -> Iterator[Metric]:
        """Expose the number of recorded boots and the oldest entry seen.

        `--list-boots -o json` gives both in a single call; the plain
        output is used as a fallback for systemd versions without it.
        """
        result = run_command(
            ["journalctl", "--list-boots", "--no-pager", "-o", "json"],
            timeout=_COMMAND_TIMEOUT,
        )
        boots: list[object] = []
        if result.ok:
            try:
                parsed = loads(result.stdout or "[]")
            except (JSONDecodeError, ValueError):
                parsed = []
            boots = parsed if isinstance(parsed, list) else []
        if boots:
            yield gauge("journal_boots", len(boots), help_text=_HELP_JOURNAL_BOOTS)
            oldest = _oldest_entry(boots)
            if oldest is not None:
                yield gauge(
                    "journal_oldest_entry_timestamp_seconds",
                    oldest,
                    help_text=_HELP_JOURNAL_OLDEST,
                )
            return
        plain = run_command(
            ["journalctl", "--list-boots", "--no-pager"], timeout=_COMMAND_TIMEOUT
        )
        if plain.ok:
            yield gauge(
                "journal_boots", len(plain.lines()), help_text=_HELP_JOURNAL_BOOTS
            )
        else:
            context.log.warning("journalctl --list-boots is not usable here")

    def _journal_events(self, context: Context) -> Iterator[Metric]:
        """Count clearing and kernel events over the sliding window."""
        window = _normalize_window(context.option("event_window"), _DEFAULT_WINDOW)
        labels = {"window": window}
        system = run_command(
            ["journalctl", f"--since=-{window}", "--no-pager", "-o", "cat"],
            timeout=_COMMAND_TIMEOUT,
        )
        if system.ok:
            lines = [line.lower() for line in system.lines()]
            yield gauge(
                "journal_vacuum_recent",
                _count_matches(lines, _VACUUM_PATTERNS),
                labels=labels,
                help_text=_HELP_VACUUM,
            )
        else:
            context.log.warning("journalctl window query failed, no vacuum count")
        yield from self._kernel_events(context, window, labels)

    def _kernel_events(
        self, context: Context, window: str, labels: Mapping[str, str]
    ) -> Iterator[Metric]:
        """Count kernel ring buffer events, read through journald.

        dmesg is avoided on purpose: kernel.dmesg_restrict hides it from a
        non-root agent, where the journal stays readable to the adm group.
        """
        result = run_command(
            ["journalctl", "-k", f"--since=-{window}", "--no-pager", "-o", "cat"],
            timeout=_COMMAND_TIMEOUT,
        )
        if not result.ok:
            context.log.warning("journalctl -k is not usable, kernel counts skipped")
            return
        lines = [line.lower() for line in result.lines()]
        yield gauge(
            "kernel_segfaults_recent",
            _count_matches(lines, _SEGFAULT_PATTERNS),
            labels=labels,
            help_text=_HELP_SEGFAULTS,
        )
        yield gauge(
            "kernel_oom_recent",
            _count_matches(lines, _OOM_PATTERNS),
            labels=labels,
            help_text=_HELP_OOM,
        )
        yield gauge(
            "kernel_oops_recent",
            _count_matches(lines, _OOPS_PATTERNS),
            labels=labels,
            help_text=_HELP_OOPS,
            anomaly=True,
        )
        yield gauge(
            "kernel_audit_denials_recent",
            _count_matches(lines, _DENIAL_PATTERNS),
            labels=labels,
            help_text=_HELP_DENIALS,
        )

    def _audit_subsystem(self, context: Context) -> Iterator[Metric]:
        """Expose the state of the kernel audit subsystem."""
        expected = context.option_bool("audit_expected", False)
        status = run_command(["auditctl", "-s"], timeout=_COMMAND_TIMEOUT)
        if not status.executed:
            context.log.warning("auditctl is not installed, audit metrics skipped")
            yield gauge(
                "tool_unavailable", 1, labels={"tool": "auditctl"}, help_text=_HELP_TOOL
            )
            if expected:
                yield gauge(
                    "audit_missing", 1, help_text=_HELP_AUDIT_MISSING, anomaly=True
                )
            return
        if not status.ok:
            # auditctl answers "You must be root to run this program" when the
            # process has no CAP_AUDIT_CONTROL, whatever its uid: the kernel
            # guards AUDIT_GET with that capability and offers no read-only
            # path. Nothing was read, so audit_missing stays unpublished here.
            # Reporting 0 would assert a compliant audit subsystem on the sole
            # strength of a refusal.
            context.log.warning(
                "auditctl -s refused, audit state unknown: %s", status.stderr.strip()
            )
            yield gauge("audit_unreadable", 1, help_text=_HELP_AUDIT_UNREADABLE)
            return
        yield gauge("audit_unreadable", 0, help_text=_HELP_AUDIT_UNREADABLE)
        if expected:
            yield gauge("audit_missing", 0, help_text=_HELP_AUDIT_MISSING, anomaly=True)
        fields = _parse_audit_status(status.lines())
        yield from _audit_status_metrics(fields)
        rules = run_command(["auditctl", "-l"], timeout=_COMMAND_TIMEOUT)
        if rules.ok:
            lines = [line for line in rules.lines() if not line.lower().startswith("no rules")]
            yield gauge("audit_rules", len(lines), help_text=_HELP_AUDIT_RULES)
        else:
            context.log.warning("auditctl -l refused, rule count skipped")

    def _service_states(self, context: Context) -> Iterator[Metric]:
        """Expose the state of auditd and of the logging services."""
        audit = run_command(["systemctl", "is-active", "auditd"], timeout=_COMMAND_TIMEOUT)
        if not audit.executed:
            context.log.warning("systemctl is not installed, service states skipped")
            yield gauge(
                "tool_unavailable", 1, labels={"tool": "systemctl"}, help_text=_HELP_TOOL
            )
            return
        yield gauge(
            "audit_service_active",
            1 if audit.stdout.strip() == "active" else 0,
            help_text=_HELP_AUDIT_SERVICE,
        )
        inactive = 0
        for service in context.option_list("logging_services"):
            result = run_command(
                ["systemctl", "is-active", service], timeout=_COMMAND_TIMEOUT
            )
            active = result.executed and result.stdout.strip() == "active"
            if not active:
                inactive += 1
                context.log.warning("expected logging service is not active: %s", service)
            yield gauge(
                "logging_service_active",
                1 if active else 0,
                labels={"service": service},
                help_text=_HELP_SERVICE_ACTIVE,
            )
        yield gauge(
            "logging_services_inactive",
            inactive,
            help_text=_HELP_SERVICE_INACTIVE,
            anomaly=True,
        )

    def _permissions(self, context: Context) -> Iterator[Metric]:
        """Count log files that anyone on the host can rewrite."""
        root = Path(context.option("log_dir"))
        if not is_directory(root):
            context.log.warning("log directory is absent: %s", root)
            return
        limit = context.option_int("max_scan_entries", 20000)
        count, truncated = _world_writable_files(root, limit)
        if truncated:
            context.log.warning("log directory scan stopped after %d files", limit)
        yield gauge(
            "world_writable_logs", count, help_text=_HELP_WORLD_WRITABLE, anomaly=True
        )


def _oldest_entry(boots: Sequence[object]) -> int | None:
    """Return the oldest first_entry timestamp of a --list-boots document."""
    stamps = [
        int(entry["first_entry"])
        for entry in boots
        if isinstance(entry, dict) and str(entry.get("first_entry", "")).isdigit()
    ]
    return min(stamps) // 1_000_000 if stamps else None


def _audit_status_metrics(fields: Mapping[str, float]) -> Iterator[Metric]:
    """Yield the gauges derived from a parsed `auditctl -s` status."""
    enabled = fields.get("enabled")
    if enabled is not None:
        yield gauge("audit_enabled", int(enabled), help_text=_HELP_AUDIT_ENABLED)
        yield gauge(
            "audit_disabled",
            1 if enabled == 0 else 0,
            help_text=_HELP_AUDIT_DISABLED,
            anomaly=True,
        )
    if "lost" in fields:
        yield gauge("audit_lost", int(fields["lost"]), help_text=_HELP_AUDIT_LOST)
    if "backlog" in fields:
        yield gauge(
            "audit_backlog", int(fields["backlog"]), help_text=_HELP_AUDIT_BACKLOG
        )
