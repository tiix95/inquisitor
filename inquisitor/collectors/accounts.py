"""Account collector: who exists, who can log in and who recently tried.

The surface watched here is identity: the account database, the keys and
the sudo rules that turn an account into a way in, plus a sliding window
of the SSH authentication results. Account and group databases are read
through `getent` so that LDAP and SSSD accounts are seen too, with a
direct read of /etc/passwd and /etc/group as a fallback.

File hashes for /etc/sudoers or /etc/ssh/sshd_config belong to the `fim`
collector: only the content this collector interprets is read here.

Options, declared in the [accounts] configuration section:

- `system_uid_max` (default 1000): first UID considered a human account.
  Accounts below it are system accounts and are not expected to own a
  login shell.
- `allowed_system_shell_accounts` (default `root, sync`): system accounts
  that legitimately own a login shell.
- `watch_users` (default empty): accounts whose SSH authorized keys are
  read. Empty means root plus every account with a UID at or above
  `system_uid_max` that owns an existing home directory.
- `per_user_key_counts` (default false): also expose the key count per
  account, as `ssh_authorized_keys{user=...}`. Off by default because the
  label is unbounded on a host with many accounts.
- `sudo_groups` (default `sudo, admin`): groups whose membership grants
  administrative rights on this host.
- `sudoers_files` (default `/etc/sudoers, /etc/sudoers.d/*`): files parsed
  looking for NOPASSWD rules.
- `auth_window` (default 1h): width of the authentication window, passed
  verbatim to `journalctl --since`. Also used as the `window` label.
- `auth_log` (default /var/log/auth.log): file read when journalctl is
  unavailable.
- `command_timeout` (default 20): seconds allowed to each external command.
"""

from __future__ import annotations

from calendar import timegm
from dataclasses import dataclass
from pathlib import Path
from re import compile as re_compile
from time import localtime, mktime, time
from typing import ClassVar, Iterable, Iterator, Mapping, Sequence

from ..metrics import Metric, gauge
from ..registry import Collector, Context, Tier, register
from ..util import read_lines, read_tail, read_text, run_command, sha256_text
from ._common import diff_metrics

_PASSWD = Path("/etc/passwd")
_GROUP = Path("/etc/group")
_SHADOW = Path("/etc/shadow")

#: Shells that deny an interactive session. Anything else is a login shell.
_NOLOGIN_SHELLS = frozenset(
    {
        "",
        "/bin/false",
        "/usr/bin/false",
        "/bin/nologin",
        "/sbin/nologin",
        "/usr/sbin/nologin",
        "/usr/bin/nologin",
        "/dev/null",
    }
)

#: Password field prefixes that mean the account cannot authenticate.
_LOCKED_PREFIXES = ("!", "*")

#: Files holding authorized SSH keys inside an account's ~/.ssh directory.
_AUTHORIZED_KEYS_FILES = ("authorized_keys", "authorized_keys2")

#: Bytes read from the tail of the authentication log fallback.
_LOG_TAIL_BYTES = 2 * 1024 * 1024

#: Substrings classifying a line of the SSH authentication log.
_AUTH_FAILURE_MARKERS = ("failed password", "failed publickey", "authentication failure")
_AUTH_ACCEPTED_MARKERS = ("accepted password", "accepted publickey", "accepted keyboard")
_AUTH_INVALID_MARKERS = ("invalid user", "illegal user")

#: Multipliers accepted in `auth_window`, used by the log fallback only.
_WINDOW_UNITS: Mapping[str, int] = {
    "s": 1,
    "m": 60,
    "h": 3600,
    "d": 86400,
    "w": 604800,
}

_SYSLOG_TRADITIONAL = re_compile(r"^([A-Z][a-z]{2})\s+(\d{1,2})\s+(\d{2}):(\d{2}):(\d{2})\b")
_SYSLOG_RFC3339 = re_compile(r"^(\d{4})-(\d{2})-(\d{2})[T ](\d{2}):(\d{2}):(\d{2})")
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

_HELP_TOOL = "1 when an external tool this collector relies on is missing or refused"
_HELP_TOTAL = "Accounts present in the account database"
_HELP_UID0 = "Accounts whose UID is 0"
_HELP_UID0_EXTRA = "Accounts with UID 0 beyond root itself"
_HELP_LOGIN_SHELL = "Accounts owning an interactive login shell"
_HELP_DUPLICATE_UID = "Account entries sharing a UID with another entry"
_HELP_UNEXPECTED = "Accounts absent from the baseline, or whose UID or shell changed"
_HELP_MISSING = "Baseline accounts that have disappeared"
_HELP_SYSTEM_SHELL = "System accounts owning a login shell without being allowed to"
_HELP_SHADOW = "1 when /etc/shadow cannot be read, so password state is unknown"
_HELP_EMPTY_PASSWORD = "Accounts whose password field is empty"
_HELP_LOCKED = "Accounts whose password is locked"
_HELP_KEYS_TOTAL = "Authorized SSH keys across the watched accounts"
_HELP_KEYS_USER = "Authorized SSH keys owned by the account"
_HELP_KEYS_UNEXPECTED = "Authorized SSH keys absent from the baseline"
_HELP_KEYS_MISSING = "Baseline authorized SSH keys that have disappeared"
_HELP_NOPASSWD = "Sudo rules granting a command without a password"
_HELP_NOPASSWD_CHANGED = "1 when the set of NOPASSWD rules differs from the baseline"
_HELP_SUDOERS_UNREADABLE = "1 when no sudoers file could be read, so sudo rules are unknown"
_HELP_SUDOERS_TOTAL = "Accounts member of an administrative group"
_HELP_SUDOERS_UNEXPECTED = "Administrative group members absent from the baseline"
_HELP_SUDOERS_MISSING = "Baseline administrative group members that have disappeared"
_HELP_AUTH_FAILURES = "SSH authentication failures observed over the window"
_HELP_AUTH_ACCEPTED = "SSH authentications accepted over the window"
_HELP_AUTH_INVALID = "SSH attempts against a non-existent account over the window"
_HELP_SESSIONS = "Interactive sessions currently open"
_HELP_SESSIONS_ROOT = "Interactive sessions currently open as root"


@dataclass(frozen=True, slots=True)
class _Account:
    """One entry of the account database."""

    user: str
    uid: int
    gid: int
    home: str
    shell: str

    @property
    def key(self) -> str:
        """Baseline identity of the account: name, UID and shell."""
        return f"{self.user}:{self.uid}:{self.shell}"

    @property
    def login_shell(self) -> bool:
        """True when the shell lets the account open a session."""
        return self.shell not in _NOLOGIN_SHELLS


@dataclass(frozen=True, slots=True)
class _AuthCounts:
    """SSH authentication outcomes seen over the window."""

    failures: int
    accepted: int
    invalid_user: int


def _read_tail(path: Path, limit: int = _LOG_TAIL_BYTES) -> list[str]:
    """Read the tail of a log file as stripped, non-empty lines."""
    text = read_tail(path, limit=limit)
    if text is None:
        return []
    return [line.strip() for line in text.splitlines() if line.strip()]


def _window_seconds(window: str, fallback: int = 3600) -> int:
    """Convert a `journalctl --since` style window into seconds."""
    value = window.strip().lstrip("-").lower()
    if not value:
        return fallback
    unit = value[-1]
    if unit.isdigit():
        try:
            return max(1, int(value))
        except ValueError:
            return fallback
    multiplier = _WINDOW_UNITS.get(unit)
    if multiplier is None:
        return fallback
    try:
        return max(1, int(float(value[:-1]) * multiplier))
    except ValueError:
        return fallback


def _syslog_timestamp(line: str, now: float) -> float | None:
    """Return the epoch time of a syslog line, or None when unparsable.

    Both the traditional "Dec 22 10:11:12" prefix, which carries no year,
    and the RFC 3339 prefix written by a modern rsyslog are accepted.
    """
    rfc = _SYSLOG_RFC3339.match(line)
    if rfc is not None:
        year, month, day, hour, minute, second = (int(item) for item in rfc.groups())
        return float(timegm((year, month, day, hour, minute, second, 0, 1, 0)))
    traditional = _SYSLOG_TRADITIONAL.match(line)
    if traditional is None:
        return None
    numbered_month = _MONTHS.get(traditional.group(1))
    if numbered_month is None:
        return None
    month = numbered_month
    day, hour, minute, second = (int(traditional.group(index)) for index in (2, 3, 4, 5))
    year = localtime(now).tm_year
    stamp = mktime((year, month, day, hour, minute, second, 0, 1, -1))
    if stamp > now + 86400:
        # A December line read in January belongs to the previous year.
        stamp = mktime((year - 1, month, day, hour, minute, second, 0, 1, -1))
    return stamp


def _classify_auth(lines: Iterable[str]) -> _AuthCounts:
    """Count authentication outcomes in log lines."""
    failures = 0
    accepted = 0
    invalid = 0
    for line in lines:
        lowered = line.lower()
        if any(marker in lowered for marker in _AUTH_INVALID_MARKERS):
            invalid += 1
        if any(marker in lowered for marker in _AUTH_FAILURE_MARKERS):
            failures += 1
        elif any(marker in lowered for marker in _AUTH_ACCEPTED_MARKERS):
            accepted += 1
    return _AuthCounts(failures=failures, accepted=accepted, invalid_user=invalid)


@register
class AccountsCollector(Collector):
    """Account database, SSH keys, sudo rights and authentication activity."""

    name = "accounts"
    tier = Tier.SLOW
    description = "Accounts, SSH keys and authentication"
    defaults: ClassVar[Mapping[str, str]] = {
        "system_uid_max": "1000",
        "allowed_system_shell_accounts": "root, sync",
        "watch_users": "",
        "per_user_key_counts": "false",
        "sudo_groups": "sudo, admin",
        "sudoers_files": "/etc/sudoers, /etc/sudoers.d/*",
        "auth_window": "1h",
        "auth_log": "/var/log/auth.log",
        "command_timeout": "20",
    }

    def collect(self, context: Context) -> Iterator[Metric]:
        """Yield the current identity surface of the host."""
        timeout = float(context.option_int("command_timeout", 20))
        accounts = self._accounts(context, timeout)
        yield gauge(
            "tool_unavailable",
            0 if accounts else 1,
            labels={"tool": "getent"},
            help_text=_HELP_TOOL,
        )
        yield from self._inventory(context, accounts)
        yield from self._shadow(context)
        yield from self._ssh_keys(context, accounts)
        yield from self._sudo(context, timeout, accounts)
        yield from self._authentication(context, timeout)
        yield from self._sessions(context, timeout)

    @staticmethod
    def _accounts(context: Context, timeout: float) -> list[_Account]:
        """Read the account database through getent, falling back on the file."""
        result = run_command(["getent", "passwd"], timeout=timeout)
        if result.ok and result.lines():
            lines = result.lines()
        else:
            context.log.info("getent passwd unavailable, reading %s", _PASSWD)
            lines = read_lines(_PASSWD)
        accounts: list[_Account] = []
        for line in lines:
            fields = line.split(":")
            if len(fields) < 7:
                continue
            try:
                uid = int(fields[2])
                gid = int(fields[3])
            except ValueError:
                continue
            accounts.append(
                _Account(
                    user=fields[0],
                    uid=uid,
                    gid=gid,
                    home=fields[5],
                    shell=fields[6].strip(),
                )
            )
        return accounts

    def _inventory(self, context: Context, accounts: Sequence[_Account]) -> Iterator[Metric]:
        """Report the account inventory and its suspicious shapes."""
        uid_max = context.option_int("system_uid_max", 1000)
        allowed = frozenset(context.option_list("allowed_system_shell_accounts"))
        root_like = [item for item in accounts if item.uid == 0]
        duplicates = len(accounts) - len({item.uid for item in accounts})
        system_shells = [
            item
            for item in accounts
            if item.uid < uid_max and item.login_shell and item.user not in allowed
        ]
        if len(root_like) > 1:
            context.log.warning(
                "several accounts share UID 0: %s", [item.user for item in root_like]
            )
        if system_shells:
            context.log.warning(
                "system accounts with a login shell: %s", [item.user for item in system_shells]
            )
        yield gauge("total", len(accounts), help_text=_HELP_TOTAL)
        yield gauge("uid0", len(root_like), help_text=_HELP_UID0)
        yield gauge(
            "uid0_extra",
            max(0, len(root_like) - 1),
            help_text=_HELP_UID0_EXTRA,
            anomaly=True,
        )
        yield gauge(
            "with_login_shell",
            sum(1 for item in accounts if item.login_shell),
            help_text=_HELP_LOGIN_SHELL,
        )
        yield gauge(
            "duplicate_uid", max(0, duplicates), help_text=_HELP_DUPLICATE_UID, anomaly=True
        )
        yield gauge(
            "system_accounts_with_shell",
            len(system_shells),
            help_text=_HELP_SYSTEM_SHELL,
            anomaly=True,
        )
        diff = context.baseline.diff_set("accounts", (item.key for item in accounts))
        if diff.added:
            context.log.warning("accounts not in baseline: %s", list(diff.added))
        if diff.removed:
            context.log.warning("baseline accounts gone: %s", list(diff.removed))
        yield from diff_metrics(
            diff,
            "unexpected",
            "missing",
            help_unexpected=_HELP_UNEXPECTED,
            help_missing=_HELP_MISSING,
        )

    @staticmethod
    def _shadow(context: Context) -> Iterator[Metric]:
        """Report password state, when the agent is allowed to read it."""
        content = read_text(_SHADOW)
        if content is None:
            context.log.info("%s is not readable, password state unknown", _SHADOW)
            yield gauge("shadow_unreadable", 1, help_text=_HELP_SHADOW)
            return
        yield gauge("shadow_unreadable", 0, help_text=_HELP_SHADOW)
        empty: list[str] = []
        locked = 0
        for line in content.splitlines():
            fields = line.split(":")
            if len(fields) < 2:
                continue
            secret = fields[1]
            if not secret:
                empty.append(fields[0])
            elif secret.startswith(_LOCKED_PREFIXES):
                locked += 1
        if empty:
            context.log.warning("accounts with an empty password: %s", empty)
        yield gauge(
            "empty_password_accounts", len(empty), help_text=_HELP_EMPTY_PASSWORD, anomaly=True
        )
        yield gauge("locked_accounts", locked, help_text=_HELP_LOCKED)

    def _ssh_keys(self, context: Context, accounts: Sequence[_Account]) -> Iterator[Metric]:
        """Report the authorized SSH keys of the watched accounts."""
        watched = self._watched_accounts(context, accounts)
        per_user = context.option_bool("per_user_key_counts", False)
        entries: set[str] = set()
        total = 0
        for account in watched:
            digests = self._account_key_digests(account)
            total += len(digests)
            entries.update(f"{account.user}:{digest}" for digest in digests)
            if per_user:
                yield gauge(
                    "ssh_authorized_keys",
                    len(digests),
                    labels={"user": account.user},
                    help_text=_HELP_KEYS_USER,
                )
        yield gauge("ssh_authorized_keys_total", total, help_text=_HELP_KEYS_TOTAL)
        diff = context.baseline.diff_set("ssh_authorized_keys", entries)
        if diff.added:
            context.log.warning(
                "authorized keys not in baseline for: %s",
                sorted({item.split(":", 1)[0] for item in diff.added}),
            )
        if diff.removed:
            context.log.warning(
                "baseline authorized keys gone for: %s",
                sorted({item.split(":", 1)[0] for item in diff.removed}),
            )
        yield from diff_metrics(
            diff,
            "ssh_authorized_keys_unexpected",
            "ssh_authorized_keys_missing",
            help_unexpected=_HELP_KEYS_UNEXPECTED,
            help_missing=_HELP_KEYS_MISSING,
        )

    @staticmethod
    def _watched_accounts(context: Context, accounts: Sequence[_Account]) -> list[_Account]:
        """Return the accounts whose authorized keys must be read."""
        wanted = frozenset(context.option_list("watch_users"))
        if wanted:
            return [item for item in accounts if item.user in wanted]
        uid_max = context.option_int("system_uid_max", 1000)
        selected: list[_Account] = []
        for account in accounts:
            if account.uid != 0 and account.uid < uid_max:
                continue
            if not account.home:
                continue
            if account.uid != 0 and not Path(account.home).is_dir():
                continue
            selected.append(account)
        return selected

    @staticmethod
    def _account_key_digests(account: _Account) -> list[str]:
        """Return a hash per authorized key of an account.

        Only the base64 blob is hashed: the key itself never reaches a
        metric, a label or the baseline file.
        """
        digests: list[str] = []
        if not account.home:
            return digests
        for filename in _AUTHORIZED_KEYS_FILES:
            for line in read_lines(Path(account.home) / ".ssh" / filename):
                if line.startswith("#"):
                    continue
                blob = next((field for field in line.split() if field.startswith("AAAA")), "")
                if blob:
                    digests.append(sha256_text(blob))
        return digests

    def _sudo(
        self, context: Context, timeout: float, accounts: Sequence[_Account]
    ) -> Iterator[Metric]:
        """Report NOPASSWD rules and administrative group membership."""
        rules: list[str] = []
        readable = False
        for path in context.option_paths("sudoers_files"):
            content = read_text(path)
            if content is None:
                continue
            readable = True
            for line in content.splitlines():
                stripped = line.strip()
                if stripped and not stripped.startswith("#") and "NOPASSWD" in stripped.upper():
                    rules.append(stripped)
        yield gauge("sudoers_unreadable", 0 if readable else 1, help_text=_HELP_SUDOERS_UNREADABLE)
        yield gauge("sudo_nopasswd_rules", len(rules), help_text=_HELP_NOPASSWD)
        if readable:
            digest = sha256_text("\n".join(sorted(rules)))
            changed = context.baseline.diff_value("sudo_nopasswd", digest)
            if changed is not None:
                if changed:
                    context.log.warning("the set of sudo NOPASSWD rules changed")
                yield gauge(
                    "sudo_nopasswd_rules_changed",
                    1 if changed else 0,
                    help_text=_HELP_NOPASSWD_CHANGED,
                    anomaly=True,
                )
        members = self._administrators(context, timeout, accounts)
        yield gauge("sudoers_total", len(members), help_text=_HELP_SUDOERS_TOTAL)
        diff = context.baseline.diff_set("sudoers", members)
        if diff.added:
            context.log.warning("administrators not in baseline: %s", list(diff.added))
        if diff.removed:
            context.log.warning("baseline administrators gone: %s", list(diff.removed))
        yield from diff_metrics(
            diff,
            "sudoers_unexpected",
            "sudoers_missing",
            help_unexpected=_HELP_SUDOERS_UNEXPECTED,
            help_missing=_HELP_SUDOERS_MISSING,
        )

    @staticmethod
    def _administrators(
        context: Context, timeout: float, accounts: Sequence[_Account]
    ) -> set[str]:
        """Return the accounts member of an administrative group."""
        wanted = frozenset(context.option_list("sudo_groups"))
        result = run_command(["getent", "group"], timeout=timeout)
        lines = result.lines() if result.ok and result.lines() else read_lines(_GROUP)
        members: set[str] = set()
        gids: set[int] = set()
        for line in lines:
            fields = line.split(":")
            if len(fields) < 4 or fields[0] not in wanted:
                continue
            try:
                gids.add(int(fields[2]))
            except ValueError:
                continue
            members.update(entry.strip() for entry in fields[3].split(",") if entry.strip())
        # An account whose primary group is administrative is not listed in
        # the member field of the group, so the account database is needed.
        members.update(item.user for item in accounts if item.gid in gids)
        return members

    def _authentication(self, context: Context, timeout: float) -> Iterator[Metric]:
        """Report SSH authentication outcomes over the configured window."""
        window = context.option("auth_window", "1h").strip() or "1h"
        labels = {"window": window}
        result = run_command(
            [
                "journalctl",
                "-u",
                "ssh",
                "-u",
                "sshd",
                "--since",
                f"-{window.lstrip('-')}",
                "--no-pager",
                "-o",
                "cat",
            ],
            timeout=timeout,
        )
        if result.ok:
            yield gauge(
                "tool_unavailable", 0, labels={"tool": "journalctl"}, help_text=_HELP_TOOL
            )
            counts = _classify_auth(result.lines())
        else:
            yield gauge(
                "tool_unavailable", 1, labels={"tool": "journalctl"}, help_text=_HELP_TOOL
            )
            counts = self._authentication_from_log(context, window)
        if counts.failures:
            context.log.info("ssh authentication failures over %s: %d", window, counts.failures)
        yield gauge(
            "auth_failures_recent", counts.failures, labels=labels, help_text=_HELP_AUTH_FAILURES
        )
        yield gauge(
            "auth_accepted_recent", counts.accepted, labels=labels, help_text=_HELP_AUTH_ACCEPTED
        )
        yield gauge(
            "auth_invalid_user_recent",
            counts.invalid_user,
            labels=labels,
            help_text=_HELP_AUTH_INVALID,
        )

    @staticmethod
    def _authentication_from_log(context: Context, window: str) -> _AuthCounts:
        """Count authentication outcomes from the authentication log file."""
        path = Path(context.option("auth_log", "/var/log/auth.log").strip())
        lines = _read_tail(path)
        if not lines:
            context.log.info("no authentication source available, tried %s", path)
            return _AuthCounts(failures=0, accepted=0, invalid_user=0)
        now = time()
        oldest = now - _window_seconds(window)
        recent = [
            line
            for line in lines
            if (stamp := _syslog_timestamp(line, now)) is not None and stamp >= oldest
        ]
        return _classify_auth(recent)

    @staticmethod
    def _sessions(context: Context, timeout: float) -> Iterator[Metric]:
        """Report the interactive sessions currently open."""
        result = run_command(["who"], timeout=timeout)
        if not result.ok:
            yield gauge("tool_unavailable", 1, labels={"tool": "who"}, help_text=_HELP_TOOL)
            return
        yield gauge("tool_unavailable", 0, labels={"tool": "who"}, help_text=_HELP_TOOL)
        sessions = [line.split() for line in result.lines()]
        root_sessions = sum(1 for fields in sessions if fields and fields[0] == "root")
        if root_sessions:
            context.log.info("root sessions currently open: %d", root_sessions)
        yield gauge("sessions_active", len(sessions), help_text=_HELP_SESSIONS)
        yield gauge("sessions_root", root_sessions, help_text=_HELP_SESSIONS_ROOT)
