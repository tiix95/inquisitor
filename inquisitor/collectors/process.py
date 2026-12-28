"""Running process collector.

Catches suspicious execution while it is still running. Every process in
/proc is read exactly once into a small record, then the records are scored:
a binary that was deleted or never existed on disk, a binary executed from
a temporary directory or from outside the packaged tree, a process wearing
a kernel thread name, a root shell sitting in /tmp, an unexpected tracer.

The kernel marks the exe link of an upgraded daemon as deleted exactly like
the one of a binary that erased itself, so the two are told apart by the
path: a package upgrade puts a new inode back at the same path, while a
self-deleting binary leaves nothing there. Only the second case feeds
`exe_deleted`; the first one is counted in `exe_replaced`, which is a
restart to schedule, not an intrusion.

Only aggregated counters leave this collector: a label per PID would blow
up the time series database on the first fork bomb, so every detail goes to
the log instead.

A process can die between two reads: a missing /proc entry is expected and
silently skipped.

Options (section [process] of the configuration):
  temp_dirs
      Directories considered temporary. Used both for `exe_in_temp`, where
      each entry becomes a bounded `dir` label, and for the root working
      directory check.
  temp_exec_allowed
      Glob patterns, empty by default, matching executable paths inside a
      temporary directory that a tool legitimately produces: a configuration
      management run unpacking a module under /var/tmp, typically. A match
      is counted in `exe_in_temp_allowed` instead of `exe_in_temp`, so it
      stops raising an anomaly without becoming invisible. Keep each pattern
      as narrow as the tool allows, because a pattern is also a place an
      attacker can choose to land in.
  allowed_exe_prefixes
      Path prefixes a legitimate binary is expected to live under. Anything
      else feeds `exe_unexpected_path`.
  home_prefixes
      Path prefixes holding user home directories, suspicious as the working
      directory of a root process.
  exempt_admin_homes
      True by default. The home directory of a member of an administrative
      group stops being suspicious as the working directory of a root
      process, and is counted in `root_cwd_allowed` instead of
      `root_cwd_suspicious`. A root shell in the home of an account that
      can already run sudo gives an attacker holding that account nothing
      new, while the same shell in the home of an account that cannot
      become root is the finding this check exists for. The groups come
      from `sudo_groups` in the [accounts] section, so the two collectors
      never disagree on who an administrator is. A temporary directory is
      judged first, so this exemption can never disarm `temp_dirs`.
  kernel_thread_names
      Comm prefixes used by real kernel threads. A process matching one of
      them while owning a readable exe link, or while not descending from
      PID 2, is an impostor.
  ignore_tracers
      Comm names of debuggers and supervisors allowed to trace a process.
      Anything else tracing a process feeds `traced_processes`.
"""

from __future__ import annotations

from dataclasses import dataclass
from grp import getgrnam
from os import readlink
from pathlib import Path
from pwd import getpwall
from typing import ClassVar, Iterator, Mapping, Sequence

from ..metrics import Metric, gauge
from ..registry import Collector, Context, Tier, register
from ..util import iter_pids, matches_any, proc_file, read_text
from ._common import sample, sudo_groups

#: Suffix the kernel appends to the exe link of a deleted binary.
_DELETED_SUFFIX = " (deleted)"

#: Marker of an anonymous file executed straight from memory.
_MEMFD_MARKER = "memfd:"

#: PIDs that legitimately have no parent inside /proc.
_KERNEL_PARENTS = frozenset({0, 2})

#: Verdicts of the root working directory check. Anything else is fine and
#: is reported as None.
_CWD_SUSPICIOUS = "suspicious"
_CWD_ALLOWED = "allowed"

_HELP_TOTAL = "Number of processes currently running"
_HELP_ROOT = "Number of processes running with an effective UID of 0"
_HELP_ZOMBIE = "Number of processes in the zombie state"
_HELP_THREADS = "Total number of threads across all processes"
_HELP_EXE_DELETED = "Processes whose executable was deleted from disk"
_HELP_EXE_REPLACED = (
    "Processes running an old inode whose executable path still exists on disk"
)
_HELP_MEMFD = "Processes executed from an anonymous memory file descriptor"
_HELP_EXE_IN_TEMP = "Processes whose executable lives in a temporary directory"
_HELP_EXE_IN_TEMP_ALLOWED = (
    "Processes executing from a temporary path matched by temp_exec_allowed"
)
_HELP_EXE_UNEXPECTED = "Processes whose executable lives outside the allowed path prefixes"
_HELP_IMPOSTOR = "Processes impersonating a kernel thread"
_HELP_ROOT_CWD = "Root processes working from a temporary or home directory"
_HELP_ROOT_CWD_ALLOWED = (
    "Root processes working from the home of an administrative group member"
)
_HELP_TRACED = "Processes traced by an unexpected tracer"
_HELP_SETUID = "Processes whose real UID differs from an effective UID of 0"
_HELP_EXE_UNREADABLE = "Processes whose executable link could not be resolved"


@dataclass(frozen=True, slots=True)
class _Link:
    """Resolution of a /proc symlink."""

    target: str | None
    denied: bool


@dataclass(frozen=True, slots=True)
class _ProcessInfo:  # pylint: disable=too-many-instance-attributes
    """Everything read about one process, in a single pass over /proc.

    Wide on purpose: /proc/PID/status is read once and every field a check
    needs is kept here, so no check has to go back to the kernel.
    """

    pid: int
    comm: str
    state: str
    ppid: int
    uid_real: int
    uid_effective: int
    threads: int
    tracer_pid: int
    exe: _Link
    cwd: _Link

    @property
    def exe_unlinked(self) -> bool:
        """True when a binary that lived on disk has been unlinked.

        Says nothing yet about why: an upgrade and a self-deletion both end
        up here, and `_still_on_disk` is what separates them.

        The kernel also marks an anonymous memory file as deleted, which is
        reported by `memfd_exec` instead: keeping the two counters disjoint
        makes each of them readable on its own.
        """
        if self.exe.target is None or not self.exe.target.endswith(_DELETED_SUFFIX):
            return False
        return not self.from_memfd

    @property
    def exe_path(self) -> str:
        """Executable path with the kernel deletion suffix stripped."""
        target = self.exe.target or ""
        if target.endswith(_DELETED_SUFFIX):
            return target[: -len(_DELETED_SUFFIX)]
        return target

    @property
    def from_memfd(self) -> bool:
        """True when the executable is an anonymous in-memory file."""
        return _MEMFD_MARKER in self.exe_path

    @property
    def is_root(self) -> bool:
        """True when the process runs with an effective UID of 0."""
        return self.uid_effective == 0


def _read_link(path: Path) -> _Link:
    """Resolve a /proc symlink without following it onto the filesystem."""
    try:
        return _Link(target=readlink(path), denied=False)
    except PermissionError:
        return _Link(target=None, denied=True)
    except OSError:
        return _Link(target=None, denied=False)


def _still_on_disk(path: str) -> bool:
    """Tell whether the executable path still holds a file.

    Only the path is checked, never its content: a package upgrade puts a
    fresh inode back where the running one was, so the path answers again,
    while a binary that unlinked itself leaves nothing to stat. An attacker
    overwriting his own binary in place lands on the upgrade side, which is
    why `exe_replaced` keeps being counted and logged instead of dropped.

    An unreadable path is not a proof of deletion, so doubt counts as still
    present: a missed restart is cheaper than a fabricated intrusion.
    """
    try:
        Path(path).stat()
    except (FileNotFoundError, NotADirectoryError):
        return False
    except OSError:
        return True
    return True


def _has_prefix(path: str, prefixes: Sequence[str]) -> str | None:
    """Return the first prefix the path belongs to, None when there is none."""
    for prefix in prefixes:
        normalized = prefix.rstrip("/")
        if not normalized:
            continue
        if path == normalized or path.startswith(normalized + "/"):
            return prefix
    return None


def _admin_homes(context: Context) -> frozenset[str]:
    """Return the home directories of the administrative group members.

    Membership is read through NSS, so an account served by LDAP or SSSD
    counts like a local one, and the primary group is honoured too: a user
    whose own group is the administrative one does not appear in the
    member field of /etc/group.

    A home of `/`, or an empty one, is dropped. Kept as a prefix it would
    exempt every directory on the host, which is the opposite of what
    narrowing an exemption means.
    """
    groups = sudo_groups(context)
    if not groups:
        return frozenset()
    members: set[str] = set()
    gids: set[int] = set()
    for name in groups:
        try:
            entry = getgrnam(name)
        except KeyError:
            continue
        gids.add(entry.gr_gid)
        members.update(entry.gr_mem)
    homes: set[str] = set()
    for account in getpwall():
        if account.pw_name not in members and account.pw_gid not in gids:
            continue
        home = account.pw_dir.rstrip("/")
        if home:
            homes.add(home)
    return frozenset(homes)


def _looks_like_kernel_thread(comm: str, names: Sequence[str]) -> bool:
    """Tell whether a comm matches one of the kernel thread name prefixes."""
    return any(comm.startswith(name) for name in names if name)


def _parse_status(pid: int) -> dict[str, str] | None:
    """Read /proc/PID/status once and keep the fields that matter."""
    content = read_text(proc_file(pid, "status"))
    if content is None:
        return None
    fields: dict[str, str] = {}
    for line in content.splitlines():
        key, separator, value = line.partition(":")
        if separator and key in ("Name", "State", "PPid", "Uid", "Threads", "TracerPid"):
            fields[key] = value.strip()
    return fields


def _field_int(fields: Mapping[str, str], key: str, index: int = 0) -> int:
    """Return one whitespace separated integer of a status field, 0 on doubt."""
    try:
        return int(fields.get(key, "").split()[index], 10)
    except (IndexError, ValueError):
        return 0


def _read_process(pid: int, *, want_cwd_for_root: bool) -> _ProcessInfo | None:
    """Build the record of one process, None when it is already gone."""
    fields = _parse_status(pid)
    if fields is None:
        return None
    uid_effective = _field_int(fields, "Uid", 1)
    exe = _read_link(proc_file(pid, "exe"))
    cwd = _Link(target=None, denied=False)
    if want_cwd_for_root and uid_effective == 0:
        cwd = _read_link(proc_file(pid, "cwd"))
    return _ProcessInfo(
        pid=pid,
        comm=fields.get("Name", ""),
        state=fields.get("State", "").split()[0] if fields.get("State") else "",
        ppid=_field_int(fields, "PPid"),
        uid_real=_field_int(fields, "Uid", 0),
        uid_effective=uid_effective,
        threads=_field_int(fields, "Threads"),
        tracer_pid=_field_int(fields, "TracerPid"),
        exe=exe,
        cwd=cwd,
    )


@register
class ProcessCollector(Collector):
    """Suspicious execution among the processes running right now."""

    name = "process"
    tier = Tier.FAST
    description = "Running processes, deleted binaries and impostor threads"
    defaults: ClassVar[Mapping[str, str]] = {
        "temp_dirs": "/tmp, /dev/shm, /var/tmp",
        "temp_exec_allowed": "",
        "allowed_exe_prefixes": "/usr, /bin, /sbin, /opt, /snap, /srv",
        "home_prefixes": "/home",
        "exempt_admin_homes": "true",
        "kernel_thread_names": (
            "kworker, ksoftirqd, kthreadd, migration, rcu_, kdevtmpfs, "
            "kcompactd, khugepaged, kswapd, kauditd, kblockd, irq/"
        ),
        "ignore_tracers": "gdb, strace, ltrace, lldb, perf, systemd-coredump",
    }

    def collect(self, context: Context) -> Iterator[Metric]:
        """Yield the current process picture, never raising."""
        try:
            yield from self._scan(context)
        except Exception as error:  # pylint: disable=broad-exception-caught
            context.log.warning("process scan failed: %s", error)

    def _scan(self, context: Context) -> list[Metric]:
        """Read every process once, then score the records."""
        temp_dirs = context.option_list("temp_dirs")
        temp_allowed = context.option_list("temp_exec_allowed")
        allowed = context.option_list("allowed_exe_prefixes")
        homes = context.option_list("home_prefixes")
        thread_names = context.option_list("kernel_thread_names")
        ignored_tracers = frozenset(context.option_list("ignore_tracers"))
        admin_homes: Sequence[str] = ()
        if homes and context.option_bool("exempt_admin_homes", True):
            admin_homes = sorted(_admin_homes(context))

        processes: list[_ProcessInfo] = []
        for pid in iter_pids():
            info = _read_process(pid, want_cwd_for_root=bool(temp_dirs or homes))
            if info is not None:
                processes.append(info)
        comms = {info.pid: info.comm for info in processes}

        in_temp = {directory: 0 for directory in temp_dirs}
        in_temp_allowed = {directory: 0 for directory in temp_dirs}
        deleted = 0
        replaced = 0
        memfd = 0
        unexpected_path = 0
        impostors = 0
        root_cwd = 0
        root_cwd_allowed = 0
        allowed_cwds: set[str] = set()
        traced = 0
        escalated = 0
        unreadable = 0
        root_total = 0
        zombies = 0
        threads = 0

        for info in processes:
            threads += info.threads
            if info.state == "Z":
                zombies += 1
            if info.is_root:
                root_total += 1
                if info.uid_real != 0:
                    escalated += 1
            if info.exe.denied:
                unreadable += 1
            if info.exe_unlinked:
                if _still_on_disk(info.exe_path):
                    replaced += 1
                    self._note(
                        context,
                        info,
                        "executable was replaced on disk, restart the service "
                        "to drop the old inode",
                    )
                else:
                    deleted += 1
                    self._warn(context, info, "executable was deleted from disk")
            if info.from_memfd:
                memfd += 1
                self._warn(context, info, "executed from an anonymous memory file")
            elif info.exe.target is not None:
                directory = _has_prefix(info.exe_path, temp_dirs)
                if directory is not None:
                    if matches_any(info.exe_path, temp_allowed):
                        in_temp_allowed[directory] += 1
                    else:
                        in_temp[directory] += 1
                        self._warn(
                            context, info, "executable lives in a temporary directory"
                        )
                elif _has_prefix(info.exe_path, allowed) is None:
                    unexpected_path += 1
                    self._warn(context, info, "executable lives outside the allowed prefixes")
            if self._is_impostor(info, thread_names):
                impostors += 1
                self._warn(context, info, "impersonates a kernel thread")
            verdict = self._classify_cwd(info, temp_dirs, homes, admin_homes)
            if verdict == _CWD_SUSPICIOUS:
                root_cwd += 1
                self._warn(context, info, f"root process works from {info.cwd.target}")
            elif verdict == _CWD_ALLOWED:
                root_cwd_allowed += 1
                allowed_cwds.add(info.cwd.target or "")
            if info.tracer_pid and comms.get(info.tracer_pid, "") not in ignored_tracers:
                traced += 1
                self._warn(
                    context,
                    info,
                    f"traced by pid {info.tracer_pid} "
                    f"({comms.get(info.tracer_pid, 'unknown')})",
                )

        if root_cwd_allowed:
            context.log.info(
                "root processes working from an administrator home: %d (%s)",
                root_cwd_allowed,
                sample(allowed_cwds),
            )

        metrics = [
            gauge("exe_deleted", deleted, help_text=_HELP_EXE_DELETED, anomaly=True),
            gauge("exe_replaced", replaced, help_text=_HELP_EXE_REPLACED),
            gauge("memfd_exec", memfd, help_text=_HELP_MEMFD, anomaly=True),
            gauge(
                "exe_unexpected_path",
                unexpected_path,
                help_text=_HELP_EXE_UNEXPECTED,
                anomaly=True,
            ),
            gauge(
                "kernel_thread_impostor",
                impostors,
                help_text=_HELP_IMPOSTOR,
                anomaly=True,
            ),
            gauge(
                "root_cwd_suspicious", root_cwd, help_text=_HELP_ROOT_CWD, anomaly=True
            ),
            gauge(
                "root_cwd_allowed", root_cwd_allowed, help_text=_HELP_ROOT_CWD_ALLOWED
            ),
            gauge("traced_processes", traced, help_text=_HELP_TRACED, anomaly=True),
            gauge("setuid_escalated", escalated, help_text=_HELP_SETUID),
            gauge("exe_unreadable", unreadable, help_text=_HELP_EXE_UNREADABLE),
            gauge("processes_total", len(processes), help_text=_HELP_TOTAL),
            gauge("processes_root", root_total, help_text=_HELP_ROOT),
            gauge("processes_zombie", zombies, help_text=_HELP_ZOMBIE),
            gauge("threads_total", threads, help_text=_HELP_THREADS),
        ]
        metrics.extend(
            gauge(
                "exe_in_temp",
                count,
                labels={"dir": directory},
                help_text=_HELP_EXE_IN_TEMP,
                anomaly=True,
            )
            for directory, count in sorted(in_temp.items())
        )
        metrics.extend(
            gauge(
                "exe_in_temp_allowed",
                count,
                labels={"dir": directory},
                help_text=_HELP_EXE_IN_TEMP_ALLOWED,
            )
            for directory, count in sorted(in_temp_allowed.items())
        )
        return metrics

    @staticmethod
    def _warn(context: Context, info: _ProcessInfo, reason: str) -> None:
        """Log the detail of one finding, which never becomes a label."""
        context.log.warning(
            "pid %d (%s, exe=%s): %s",
            info.pid,
            info.comm,
            info.exe.target or "unresolved",
            reason,
        )

    @staticmethod
    def _note(context: Context, info: _ProcessInfo, reason: str) -> None:
        """Log a finding that is an operations fact, not an anomaly."""
        context.log.info(
            "pid %d (%s, exe=%s): %s",
            info.pid,
            info.comm,
            info.exe.target or "unresolved",
            reason,
        )

    @staticmethod
    def _is_impostor(info: _ProcessInfo, thread_names: Sequence[str]) -> bool:
        """Tell whether a process wears a kernel thread name it should not.

        A real kernel thread has no executable to point at and descends from
        kthreadd, so a readable exe link or a userland parent gives it away.
        """
        if not _looks_like_kernel_thread(info.comm, thread_names):
            return False
        if info.exe.target is not None:
            return True
        return info.pid not in _KERNEL_PARENTS and info.ppid not in _KERNEL_PARENTS

    @staticmethod
    def _classify_cwd(
        info: _ProcessInfo,
        temp_dirs: Sequence[str],
        homes: Sequence[str],
        admin_homes: Sequence[str],
    ) -> str | None:
        """Classify where a root process works from, None when it is fine.

        A temporary directory is judged before a home, so an exemption can
        never disarm the `temp_dirs` branch: an administrator whose home
        sits under /var/tmp does not turn that directory into a blind spot.

        Inside a home, membership of an administrative group is what tells
        a routine session from a finding. A root shell in the home of an
        account that can already run sudo grants an attacker holding that
        account nothing it did not have; the same shell in the home of an
        account that cannot become root means something went wrong.
        """
        if not info.is_root or info.cwd.target is None:
            return None
        path = info.cwd.target
        if _has_prefix(path, temp_dirs) is not None:
            return _CWD_SUSPICIOUS
        if _has_prefix(path, homes) is None:
            return None
        if _has_prefix(path, admin_homes) is not None:
            return _CWD_ALLOWED
        return _CWD_SUSPICIOUS
