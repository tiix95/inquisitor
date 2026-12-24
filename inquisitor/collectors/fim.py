"""File integrity: hashes of critical configuration files and dangerous permissions.

This collector answers two questions once a day. Did one of the critical
configuration files change since the host was declared trusted, and does the
filesystem carry a permission that should not be there: setuid, setgid,
world-writable, an owner that no longer exists, an executable dropped in a
temporary directory.

Boundaries with the other collectors are deliberate. Execution entry points
(systemd units, cron, rc.local, udev, grub, profile.d) belong to
`persistence`, accounts and SSH keys to `accounts`, kernel modules and sysctl
to `kernel`: none of them is hashed here.

Cardinality is bounded by construction. The only per-path label is `path`, and
only for the literal entries of `watch_paths`, which is a short configured
list. Everything observed by the filesystem walk is aggregated into counters;
the offending paths go to the log, never to a label.

Options, in the `[fim]` section of the configuration:

- `watch_paths`: literal paths and globs hashed on every run. Globs are
  expanded; a literal path is kept even when absent, so its disappearance
  stays observable. Only literal entries get a `path` label.
- `expected_modes`: `path=octal` entries. A file whose permission bits are
  wider than the expected ones is counted in `file_mode_unexpected`.
- `suid_search_paths`: roots walked looking for setuid and setgid files.
- `suid_chroot_paths`: chroot roots, empty by default, whose setuid and setgid
  files are copies of host binaries. The chroot prefix is stripped and the
  remaining path looked up on the host: the copy is only exempted when the
  original exists, is a regular file and carries the same special bits. A
  setuid file that exists nowhere else stays reported, so an attacker gains
  nothing by dropping one inside a declared chroot. Exempted files are counted
  in `suid_chroot_exempt` and kept out of the baseline inventory.
- `world_writable_paths`: roots walked looking for world-writable entries.
  The sticky bit excludes an entry, so a shared directory is not reported.
- `temp_dirs`: temporary directories where any executable is suspicious.
- `exclude_paths`: directories never descended into, compared as exact paths
  so that a root such as `/dev/shm` stays reachable while `/dev` is skipped.
- `max_walk_entries`: ceiling on the number of entries visited by the single
  filesystem walk. Reaching it sets `walk_truncated` to 1.
- `max_orphan_files`: ceiling on the orphan counter, so a host whose user
  database is served by something else than /etc/passwd cannot produce an
  unbounded count.
- `check_orphans`: set it to false on a host whose accounts come from LDAP,
  SSSD or any other directory service. The check compares file owners with
  /etc/passwd and /etc/group only, so on such a host every file owned by a
  directory account looks orphaned. The counter then stays at 0 rather than
  reporting a permanent false positive.
- `command_timeout`: timeout, in seconds, of the optional `lsattr` calls.

The walk is bounded three ways: it never follows a symlink, it never crosses a
mount point, and it stops at `max_walk_entries`. The setuid, world-writable
and orphan checks share that single walk: overlapping roots are collapsed, so
/usr is never traversed more than once.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from logging import Logger
from os import DirEntry, scandir
from os.path import isdir, realpath
from pathlib import Path
from stat import S_ISDIR, S_ISGID, S_ISLNK, S_ISREG, S_ISUID, S_ISVTX, S_IWOTH
from typing import ClassVar, Iterable, Iterator, Mapping, Sequence

from ..metrics import Metric, gauge
from ..registry import Collector, Context, Tier, register
from ..util import file_exists, read_lines, run_command, sha256_file
from ._common import MAX_LOGGED_ENTRIES, sample

_PASSWD = Path("/etc/passwd")
_GROUP = Path("/etc/group")

#: Marker used in the baseline when a watched file exists but cannot be read,
#: which keeps the entry stable instead of making the file look missing.
_UNREADABLE = "unreadable"

#: Permission bits that make a regular file executable by somebody.
_EXECUTABLE_BITS = 0o111

#: All permission and special bits, the part of st_mode compared to a mode.
_MODE_BITS = 0o7777

#: The two bits that make a binary run with another identity.
_SPECIAL_BITS = S_ISUID | S_ISGID

#: Paths passed to lsattr per invocation, to stay well under ARG_MAX.
_LSATTR_BATCH = 100

#: Offending paths logged per check. The rest is only counted.

_DEFAULT_WALK_LIMIT = 400000
_DEFAULT_ORPHAN_LIMIT = 10000
_DEFAULT_COMMAND_TIMEOUT = 120.0

_HELP_WATCHED = "Number of watched critical files currently present"
_HELP_UNREADABLE = "Number of watched files that exist but could not be hashed"
_HELP_MISMATCH = "1 when the watched file no longer matches the baseline hash"
_HELP_MISMATCH_TOTAL = "Number of watched files whose content differs from the baseline"
_HELP_MISSING = "Number of watched files recorded in the baseline that disappeared"
_HELP_MODE = "Number of watched files whose permissions are wider than expected"
_HELP_SUID_TOTAL = "Number of setuid files found in the searched roots"
_HELP_SGID_TOTAL = "Number of setgid files found in the searched roots"
_HELP_SUID_UNEXPECTED = "Number of setuid or setgid files absent from the baseline"
_HELP_SUID_CHROOT = "Number of setuid or setgid files exempted as copies inside a declared chroot"
_HELP_SUID_MISSING = "Number of baseline setuid or setgid files no longer present"
_HELP_WORLD_WRITABLE = "Number of world-writable entries without the sticky bit"
_HELP_ORPHAN = "Number of files owned by a user or a group that no longer exists"
_HELP_TEMP_EXEC = "Number of executable files found in the temporary directories"
_HELP_IMMUTABLE = "Number of watched paths whose immutable attribute changed"
_HELP_LSATTR = "1 when lsattr is not available, so immutable attributes are not checked"
_HELP_WALK_ENTRIES = "Number of filesystem entries visited by the last walk"
_HELP_WALK_TRUNCATED = "1 when the filesystem walk stopped on max_walk_entries"


def _is_glob(pattern: str) -> bool:
    """Tell whether a watch pattern has to be expanded."""
    return any(character in pattern for character in "*?[")


def _as_prefix(path: str) -> str:
    """Return a path as a prefix matching everything below it."""
    return path if path.endswith("/") else f"{path}/"


def _under(path: str, prefixes: Sequence[str]) -> bool:
    """Tell whether a path sits below one of the prefixes."""
    return any(path.startswith(prefix) for prefix in prefixes)


def _longest_prefix(path: str, prefixes: Sequence[str]) -> str | None:
    """Return the longest prefix the path sits below, None when there is none.

    The longest one wins so that nested chroot roots behave: a file below
    /srv/dnsmasq is stripped of /srv/dnsmasq/, not of a shorter /srv/.
    """
    matches = [prefix for prefix in prefixes if path.startswith(prefix)]
    return max(matches, key=len) if matches else None


def _copied_from_host(path: str, prefix: str, special: int) -> bool:
    """Tell whether a chroot path mirrors a host file carrying the same bits.

    The chroot prefix is stripped and the remaining path looked up on the
    host. The copy is accepted only when the original exists, is a regular
    file and already carries the same setuid or setgid bits, so a setuid
    binary that exists nowhere else than inside the chroot stays reported.
    """
    original = path[len(prefix) - 1 :]
    try:
        info = Path(original).lstat()
    except OSError:
        return False
    return S_ISREG(info.st_mode) and info.st_mode & special == special


def _role_prefixes(paths: Iterable[str]) -> tuple[str, ...]:
    """Return the match prefixes of a role, symlinked roots resolved.

    Resolving matters on a usr-merged host: /bin is a symlink to /usr/bin, so
    a walk started on /usr reports paths under /usr/bin only.
    """
    return tuple(sorted({_as_prefix(realpath(path)) for path in paths if path}))


def _chroot_prefixes(paths: Iterable[str]) -> tuple[str, ...]:
    """Return the chroot match prefixes, the root directory refused.

    A chroot declared as / would strip nothing, making every setuid file on
    the host its own original and disabling the check altogether.
    """
    return tuple(prefix for prefix in _role_prefixes(paths) if prefix != "/")


def _normalize_roots(paths: Iterable[str]) -> tuple[Path, ...]:
    """Return the directories to walk, resolved, deduplicated and collapsed.

    A root contained in another one is dropped, which is what keeps the walk
    from traversing /usr once per role.
    """
    resolved = sorted({realpath(path) for path in paths if path and isdir(realpath(path))})
    kept: list[str] = []
    for candidate in resolved:
        if any(candidate.startswith(_as_prefix(root)) for root in kept):
            continue
        kept.append(candidate)
    return tuple(Path(item) for item in kept)


def _parse_modes(entries: Iterable[str]) -> dict[str, int]:
    """Parse `path=octal` entries into a mapping of expected permission bits."""
    modes: dict[str, int] = {}
    for entry in entries:
        name, separator, value = entry.partition("=")
        if not separator:
            continue
        try:
            modes[str(Path(name.strip()))] = int(value.strip(), 8)
        except ValueError:
            continue
    return modes


def _paths_of(entries: Iterable[str]) -> set[str]:
    """Return the path part of `path:hash` baseline entries."""
    return {entry.rsplit(":", 1)[0] for entry in entries}


def _file_mode(path: Path) -> int | None:
    """Return the permission and special bits of a path, symlinks not followed."""
    try:
        return path.lstat().st_mode & _MODE_BITS
    except OSError:
        return None


def _device_of(path: Path) -> int | None:
    """Return the device a directory lives on, or None when unreachable."""
    try:
        return path.stat().st_dev
    except OSError:
        return None


def _ids(path: Path, column: int) -> frozenset[int]:
    """Read the numeric ids of a colon separated user or group database."""
    values: set[int] = set()
    for line in read_lines(path):
        fields = line.split(":")
        if len(fields) <= column:
            continue
        try:
            values.add(int(fields[column]))
        except ValueError:
            continue
    return frozenset(values)



def _immutable_paths(paths: Sequence[str], timeout: float) -> set[str] | None:
    """Return the paths carrying the immutable attribute, None without lsattr."""
    if not paths:
        return set()
    found: set[str] = set()
    for start in range(0, len(paths), _LSATTR_BATCH):
        batch = paths[start : start + _LSATTR_BATCH]
        result = run_command(["lsattr", "-d", *batch], timeout=timeout)
        if not result.executed:
            return None
        for line in result.lines():
            attributes, _, name = line.partition(" ")
            if "i" in attributes and name.strip():
                found.add(name.strip())
    return found


@dataclass(frozen=True, slots=True)
class _KnownOwners:
    """Numeric user and group ids declared on the host."""

    uids: frozenset[int]
    gids: frozenset[int]

    @property
    def usable(self) -> bool:
        """True when both databases could be read and are not empty."""
        return bool(self.uids) and bool(self.gids)

    def orphaned(self, uid: int, gid: int) -> bool:
        """Tell whether an owner pair references an id that no longer exists."""
        return uid not in self.uids or gid not in self.gids


@dataclass(frozen=True, slots=True)
class _WalkPlan:
    """Where the single filesystem walk goes and what each prefix is used for."""

    roots: tuple[Path, ...]
    suid: tuple[str, ...]
    writable: tuple[str, ...]
    temporary: tuple[str, ...]
    chroots: tuple[str, ...]
    excluded: frozenset[str]
    max_entries: int
    max_orphans: int


@dataclass(slots=True)
class _WalkReport:
    """What the walk observed, aggregated so that no label is ever unbounded."""

    suid: set[str] = field(default_factory=set)
    sgid: set[str] = field(default_factory=set)
    chroot_exempt: int = 0
    world_writable: int = 0
    orphans: int = 0
    executables_in_temp: int = 0
    visited: int = 0
    truncated: bool = False


@dataclass(slots=True)
class _FilesystemScan:
    """One bounded walk feeding the setuid, permission and owner checks."""

    plan: _WalkPlan
    owners: _KnownOwners
    log: Logger
    report: _WalkReport = field(default_factory=_WalkReport)
    _logged: int = 0

    def run(self) -> _WalkReport:
        """Walk every root depth first and return the aggregated report."""
        stack: list[tuple[str, int]] = []
        for root in self.plan.roots:
            device = _device_of(root)
            if device is not None:
                stack.append((str(root), device))
        while stack:
            if self.report.visited >= self.plan.max_entries:
                self.report.truncated = True
                break
            directory, device = stack.pop()
            stack.extend(self._scan_directory(directory, device))
        if self.report.truncated:
            self.log.warning(
                "fim: filesystem walk stopped after %d entries, coverage is partial",
                self.report.visited,
            )
        return self.report

    def _scan_directory(self, directory: str, device: int) -> list[tuple[str, int]]:
        """Inspect one directory and return the child directories to visit."""
        children: list[tuple[str, int]] = []
        try:
            with scandir(directory) as entries:
                for entry in entries:
                    self.report.visited += 1
                    if self.report.visited >= self.plan.max_entries:
                        self.report.truncated = True
                        break
                    child = self._inspect(entry, device)
                    if child is not None:
                        children.append(child)
        except OSError as error:
            self.log.debug("fim: cannot read directory %s: %s", directory, error)
        return children

    def _inspect(self, entry: DirEntry[str], device: int) -> tuple[str, int] | None:
        """Classify one entry and return it when it is a directory to descend."""
        try:
            info = entry.stat(follow_symlinks=False)
        except OSError:
            return None
        path = entry.path
        mode = info.st_mode
        self._check_owner(path, info.st_uid, info.st_gid)
        if S_ISLNK(mode):
            return None
        is_directory = S_ISDIR(mode)
        self._check_permissions(path, mode, is_directory)
        if not is_directory:
            return None
        if info.st_dev != device or path in self.plan.excluded:
            return None
        return (path, device)

    def _check_owner(self, path: str, uid: int, gid: int) -> None:
        """Count an entry whose owner or group is absent from the databases."""
        if not self.owners.usable or self.report.orphans >= self.plan.max_orphans:
            return
        if self.owners.orphaned(uid, gid):
            self.report.orphans += 1
            self._warn("fim: orphan owner %d:%d on %s", uid, gid, path)

    def _check_permissions(self, path: str, mode: int, is_directory: bool) -> None:
        """Count the dangerous permission bits carried by one entry."""
        if _under(path, self.plan.writable) and mode & S_IWOTH and not mode & S_ISVTX:
            self.report.world_writable += 1
            self._warn("fim: world-writable entry %s", path)
        if is_directory or not S_ISREG(mode):
            return
        if _under(path, self.plan.suid):
            self._check_special_bits(path, mode)
        if _under(path, self.plan.temporary) and mode & _EXECUTABLE_BITS:
            self.report.executables_in_temp += 1
            self._warn("fim: executable in temporary directory: %s", path)

    def _check_special_bits(self, path: str, mode: int) -> None:
        """Inventory a setuid or setgid file, unless it is a known chroot copy."""
        special = mode & _SPECIAL_BITS
        if not special:
            return
        prefix = _longest_prefix(path, self.plan.chroots)
        if prefix is not None and _copied_from_host(path, prefix, special):
            self.report.chroot_exempt += 1
            return
        if mode & S_ISUID:
            self.report.suid.add(path)
        if mode & S_ISGID:
            self.report.sgid.add(path)

    def _warn(self, message: str, *args: object) -> None:
        """Log an offending path, capped so one bad host cannot flood the log."""
        if self._logged >= MAX_LOGGED_ENTRIES:
            return
        self._logged += 1
        self.log.warning(message, *args)


@register
class FimCollector(Collector):
    """Hash critical configuration files and inventory dangerous permissions."""

    name = "fim"
    tier = Tier.DAILY
    description = "File integrity, setuid inventory and permissions"
    defaults: ClassVar[Mapping[str, str]] = {
        "watch_paths": (
            "/etc/passwd,/etc/group,/etc/shadow,/etc/gshadow,"
            "/etc/sudoers,/etc/sudoers.d/*,"
            "/etc/ssh/sshd_config,/etc/ssh/sshd_config.d/*,"
            "/etc/pam.d/*,/etc/nsswitch.conf,/etc/hosts,"
            "/etc/hosts.allow,/etc/hosts.deny,/etc/resolv.conf,"
            "/etc/fstab,/etc/login.defs,/etc/ld.so.preload,"
            "/etc/ld.so.conf,/etc/securetty,/etc/machine-id"
        ),
        "expected_modes": (
            "/etc/shadow=0640,/etc/gshadow=0640,"
            "/etc/sudoers=0440,/etc/passwd=0644,/etc/group=0644,"
            "/etc/ssh/sshd_config=0600,/etc/ld.so.preload=0644"
        ),
        "suid_search_paths": "/usr,/bin,/sbin,/lib,/opt,/srv,/home,/var",
        "suid_chroot_paths": "",
        "world_writable_paths": (
            "/etc,/usr/bin,/usr/sbin,/usr/local/bin,/usr/local/sbin,/usr/lib,/lib"
        ),
        "temp_dirs": "/tmp,/dev/shm,/var/tmp",
        "exclude_paths": "/proc,/sys,/dev,/run",
        "max_walk_entries": str(_DEFAULT_WALK_LIMIT),
        "max_orphan_files": str(_DEFAULT_ORPHAN_LIMIT),
        "check_orphans": "true",
        "command_timeout": str(int(_DEFAULT_COMMAND_TIMEOUT)),
    }

    def collect(self, context: Context) -> Iterator[Metric]:
        """Yield the file integrity and permission samples observed right now."""
        metrics: list[Metric] = []
        try:
            metrics.extend(self._watched_files(context))
            metrics.extend(self._watched_modes(context))
            metrics.extend(self._filesystem_scan(context))
            metrics.extend(self._immutable_attributes(context))
        except Exception as error:  # pylint: disable=broad-exception-caught
            context.log.warning("fim: unexpected failure, samples are partial: %s", error)
        return iter(metrics)

    def _watched_files(self, context: Context) -> list[Metric]:
        """Hash every watched file and compare the result with the baseline."""
        entries: set[str] = set()
        present = 0
        unreadable = 0
        for path in context.option_paths("watch_paths"):
            if path.is_dir() or not file_exists(path):
                continue
            present += 1
            digest = sha256_file(path)
            if digest is None:
                unreadable += 1
                context.log.warning("fim: cannot hash watched file %s", path)
            entries.add(f"{path}:{digest or _UNREADABLE}")
        diff = context.baseline.diff_set("watched_files", entries)
        mismatch = _paths_of(diff.added) if diff.known else set()
        missing = (_paths_of(diff.removed) - mismatch) if diff.known else set()
        if mismatch:
            context.log.warning("fim: watched files changed: %s", sample(mismatch))
        if missing:
            context.log.warning("fim: watched files disappeared: %s", sample(missing))
        metrics = [
            gauge("files_watched", present, help_text=_HELP_WATCHED),
            gauge("files_unreadable", unreadable, help_text=_HELP_UNREADABLE),
            gauge("files_mismatch_total", len(mismatch), help_text=_HELP_MISMATCH_TOTAL,
                  anomaly=True),
            gauge("files_missing", len(missing), help_text=_HELP_MISSING, anomaly=True),
        ]
        metrics.extend(self._per_path_mismatch(context, mismatch))
        return metrics

    @staticmethod
    def _per_path_mismatch(context: Context, mismatch: set[str]) -> list[Metric]:
        """Expose one bounded sample per literal watch path.

        Globs are excluded on purpose: they are the only part of the option
        whose expansion an attacker controls, so labelling them would make the
        metric cardinality unbounded.
        """
        literals = {
            str(Path(pattern))
            for pattern in context.option_list("watch_paths")
            if not _is_glob(pattern)
        }
        return [
            gauge(
                "file_mismatch",
                1 if literal in mismatch else 0,
                labels={"path": literal},
                help_text=_HELP_MISMATCH,
                anomaly=True,
            )
            for literal in sorted(literals)
        ]

    @staticmethod
    def _watched_modes(context: Context) -> list[Metric]:
        """Count the watched files whose permissions are wider than expected."""
        unexpected = 0
        for name, expected in sorted(_parse_modes(context.option_list("expected_modes")).items()):
            mode = _file_mode(Path(name))
            if mode is None:
                continue
            if mode & ~expected & _MODE_BITS:
                unexpected += 1
                context.log.warning(
                    "fim: %s has mode %04o, wider than the expected %04o", name, mode, expected
                )
        return [gauge("file_mode_unexpected", unexpected, help_text=_HELP_MODE, anomaly=True)]

    @staticmethod
    def _filesystem_scan(context: Context) -> list[Metric]:
        """Run the single bounded walk and turn its report into samples."""
        suid_paths = context.option_list("suid_search_paths")
        writable_paths = context.option_list("world_writable_paths")
        temp_paths = context.option_list("temp_dirs")
        plan = _WalkPlan(
            roots=_normalize_roots(suid_paths + writable_paths + temp_paths),
            suid=_role_prefixes(suid_paths),
            writable=_role_prefixes(writable_paths),
            temporary=_role_prefixes(temp_paths),
            chroots=_chroot_prefixes(context.option_list("suid_chroot_paths")),
            excluded=frozenset(realpath(path) for path in context.option_list("exclude_paths")),
            max_entries=context.option_int("max_walk_entries", _DEFAULT_WALK_LIMIT),
            max_orphans=context.option_int("max_orphan_files", _DEFAULT_ORPHAN_LIMIT),
        )
        if context.option_bool("check_orphans", True):
            owners = _KnownOwners(uids=_ids(_PASSWD, 2), gids=_ids(_GROUP, 2))
            if not owners.usable:
                context.log.warning("fim: user database unreadable, orphan files not checked")
        else:
            # An empty database is not usable, which disables the check
            # without a second code path inside the walk.
            owners = _KnownOwners(uids=frozenset(), gids=frozenset())
        report = _FilesystemScan(plan=plan, owners=owners, log=context.log).run()
        diff = context.baseline.diff_set("suid_sgid", report.suid | report.sgid)
        if diff.known and diff.added:
            context.log.warning("fim: new setuid or setgid files: %s", sample(diff.added))
        return [
            gauge("suid_total", len(report.suid), help_text=_HELP_SUID_TOTAL),
            gauge("sgid_total", len(report.sgid), help_text=_HELP_SGID_TOTAL),
            gauge("suid_unexpected", len(diff.added) if diff.known else 0,
                  help_text=_HELP_SUID_UNEXPECTED, anomaly=True),
            gauge("suid_missing", len(diff.removed) if diff.known else 0,
                  help_text=_HELP_SUID_MISSING),
            gauge("suid_chroot_exempt", report.chroot_exempt, help_text=_HELP_SUID_CHROOT),
            gauge("world_writable", report.world_writable, help_text=_HELP_WORLD_WRITABLE,
                  anomaly=True),
            gauge("orphan_files", report.orphans, help_text=_HELP_ORPHAN, anomaly=True),
            gauge("executable_in_tmp", report.executables_in_temp, help_text=_HELP_TEMP_EXEC,
                  anomaly=True),
            gauge("walk_entries", report.visited, help_text=_HELP_WALK_ENTRIES),
            gauge("walk_truncated", 1 if report.truncated else 0, help_text=_HELP_WALK_TRUNCATED),
        ]

    @staticmethod
    def _immutable_attributes(context: Context) -> list[Metric]:
        """Compare the immutable attributes of the watched paths, when lsattr exists."""
        paths = [str(path) for path in context.option_paths("watch_paths") if file_exists(path)]
        timeout = context.option_float("command_timeout", _DEFAULT_COMMAND_TIMEOUT)
        found = _immutable_paths(paths, timeout)
        if found is None:
            return [gauge("lsattr_unavailable", 1, help_text=_HELP_LSATTR)]
        diff = context.baseline.diff_set("immutable", found)
        if diff.known and diff.changed:
            context.log.warning(
                "fim: immutable attribute changed on: %s",
                sample(set(diff.added) | set(diff.removed)),
            )
        return [
            gauge("lsattr_unavailable", 0, help_text=_HELP_LSATTR),
            gauge("immutable_changed", diff.changed if diff.known else 0,
                  help_text=_HELP_IMMUTABLE, anomaly=True),
        ]
