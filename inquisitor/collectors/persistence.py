"""Execution entry points: everything from which code can start again.

An intruder who only edits a file leaves no process behind; an intruder
who wants to survive a reboot has to register somewhere. This collector
inventories those places (systemd units and timers, user units and
linger, cron and at, shell initialisation, udev and loader hooks, boot
images, privileged containers) and compares each family with the trusted
baseline. Plain configuration files are not its business: their hashes
belong to the `fim` collector, accounts and SSH keys to `accounts`.

Every family exposes an inventory count plus, once a baseline exists, the
number of entries that appeared since it was captured. Content is tracked
through a "path:hash" entry, so editing a file shows up as an unexpected
entry; files too large to hash in a slow tier run, such as kernel images
and initramfs, are tracked as "path:size:mtime" instead.

Options:
  unit_dirs              Directories holding system unit files.
  transient_unit_dir     Unit directory whose content is transient.
  allow_transient_units  True when transient units are normal on this host.
  user_unit_dirs         Per-user unit directories, globs allowed.
  linger_dir             Directory holding the lingering user markers.
  cron_paths             Cron files and directories, globs allowed.
  at_dir                 Directory holding the queued at jobs.
  shell_init_paths       Shell initialisation files, globs allowed.
  boot_hook_paths        rc.local, motd, udev and loader hook files.
  boot_config_paths      Small boot configuration files, hashed.
  boot_image_paths       Kernel and initramfs images, tracked by size and
                         mtime because hashing them is too slow here.
  container_runtime      Container runtime binary, empty to disable.
  max_hash_bytes         Largest file this collector is willing to hash.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import ClassVar, Iterable, Iterator, Mapping, Sequence

from ..metrics import Metric, gauge
from ..registry import Collector, Context, Tier, register
from ..util import (
    file_mtime,
    file_size,
    is_regular_file,
    run_command,
    sha256_file,
)

_DEFAULT_UNIT_DIRS = "/etc/systemd/system, /run/systemd/system"
_DEFAULT_CRON_PATHS = (
    "/etc/crontab, /etc/cron.d/*, /etc/cron.hourly/*, /etc/cron.daily/*, "
    "/etc/cron.weekly/*, /etc/cron.monthly/*, /var/spool/cron/crontabs/*"
)
_DEFAULT_SHELL_INIT_PATHS = (
    "/etc/profile, /etc/profile.d/*, /etc/bash.bashrc, /etc/zsh/*, "
    "/root/.bashrc, /root/.bash_profile, /root/.profile, /root/.zshrc, "
    "/home/*/.bashrc, /home/*/.bash_profile, /home/*/.profile, /home/*/.zshrc"
)
_DEFAULT_BOOT_HOOK_PATHS = (
    "/etc/rc.local, /etc/update-motd.d/*, /etc/udev/rules.d/*, /etc/ld.so.conf.d/*"
)
_DEFAULT_MAX_HASH_BYTES = 4 * 1024 * 1024
_COMMAND_TIMEOUT = 20.0
_RUNTIME_TIMEOUT = 10.0

#: Mount sources hinting that a container can drive its own runtime.
_SOCKET_HINTS = ("podman.sock", "docker.sock", "containerd.sock", "crio.sock")
#: Unexpected entries written to the log per family, to keep logs bounded.
_LOG_SAMPLE = 20

_HELP_TOOL = "1 when a tool this collector relies on is unusable"
_HELP_UNITS_ENABLED = "Number of systemd unit files enabled on this host"
_HELP_UNITS_UNEXPECTED = "Enabled units absent from the baseline"
_HELP_UNITS_MISSING = "Units enabled in the baseline that are no longer enabled"
_HELP_UNIT_FILES_TOTAL = "Number of system unit files installed"
_HELP_UNIT_FILES_CHANGED = "System unit files added or modified since the baseline"
_HELP_UNITS_TRANSIENT = "Unit files living in the transient runtime directory"
_HELP_TIMERS = "Number of systemd timers currently loaded"
_HELP_USER_UNITS_TOTAL = "Per-user unit files plus lingering user markers"
_HELP_USER_UNITS_UNEXPECTED = "User units or linger markers added since the baseline"
_HELP_LINGER = "Number of users allowed to keep units running without a session"
_HELP_CRON_TOTAL = "Number of cron entries installed on this host"
_HELP_CRON_UNEXPECTED = "Cron entries added or modified since the baseline"
_HELP_CRON_MISSING = "Cron entries present in the baseline and gone now"
_HELP_AT_JOBS = "Number of jobs queued in the at spool"
_HELP_SHELL_INIT_FILES = "Number of shell initialisation files tracked"
_HELP_SHELL_INIT_CHANGED = "Shell initialisation files added or modified"
_HELP_BOOT_HOOKS_TOTAL = "Number of boot and device hook files tracked"
_HELP_BOOT_HOOKS_CHANGED = "Boot and device hook files added or modified"
_HELP_BOOT_FILES_TOTAL = "Number of boot configuration files and images tracked"
_HELP_BOOT_IMAGE_CHANGED = "Boot configuration or image entries that changed"
_HELP_CONTAINERS_RUNNING = "Number of containers currently running"
_HELP_CONTAINERS_PRIVILEGED = "Running containers started in privileged mode"
_HELP_CONTAINERS_SOCKET = "Running containers mounting a container runtime socket"


@dataclass(frozen=True, slots=True)
class _Family:
    """Baseline key and metric names describing one persistence family."""

    key: str
    total: str
    total_help: str
    changed: str
    changed_help: str
    missing: str = ""
    missing_help: str = ""


_UNITS_ENABLED = _Family(
    key="units_enabled",
    total="units_enabled",
    total_help=_HELP_UNITS_ENABLED,
    changed="units_unexpected",
    changed_help=_HELP_UNITS_UNEXPECTED,
    missing="units_missing",
    missing_help=_HELP_UNITS_MISSING,
)
_UNIT_FILES = _Family(
    key="unit_files",
    total="unit_files_total",
    total_help=_HELP_UNIT_FILES_TOTAL,
    changed="unit_files_changed",
    changed_help=_HELP_UNIT_FILES_CHANGED,
)
_USER_UNITS = _Family(
    key="user_units",
    total="user_units_total",
    total_help=_HELP_USER_UNITS_TOTAL,
    changed="user_units_unexpected",
    changed_help=_HELP_USER_UNITS_UNEXPECTED,
)
_CRON = _Family(
    key="cron_jobs",
    total="cron_jobs_total",
    total_help=_HELP_CRON_TOTAL,
    changed="cron_unexpected",
    changed_help=_HELP_CRON_UNEXPECTED,
    missing="cron_missing",
    missing_help=_HELP_CRON_MISSING,
)
_SHELL_INIT = _Family(
    key="shell_init",
    total="shell_init_files",
    total_help=_HELP_SHELL_INIT_FILES,
    changed="shell_init_changed",
    changed_help=_HELP_SHELL_INIT_CHANGED,
)
_BOOT_HOOKS = _Family(
    key="boot_hooks",
    total="boot_hooks_total",
    total_help=_HELP_BOOT_HOOKS_TOTAL,
    changed="boot_hooks_changed",
    changed_help=_HELP_BOOT_HOOKS_CHANGED,
)
_BOOT_IMAGES = _Family(
    key="boot_images",
    total="boot_files_total",
    total_help=_HELP_BOOT_FILES_TOTAL,
    changed="boot_image_changed",
    changed_help=_HELP_BOOT_IMAGE_CHANGED,
)



def _stat_entry(path: Path) -> str | None:
    """Describe a file by its size and mtime, without reading it."""
    size = file_size(path)
    mtime = file_mtime(path)
    if size is None or mtime is None:
        return None
    return f"{path}:{size}:{int(mtime)}"


def _hash_entry(path: Path, max_bytes: int) -> str | None:
    """Describe a file by its content hash, or by size and mtime if large."""
    size = file_size(path)
    if size is None:
        return None
    if size > max_bytes:
        return _stat_entry(path)
    digest = sha256_file(path)
    return None if digest is None else f"{path}:{digest}"


def _hash_entries(paths: Iterable[Path], max_bytes: int) -> list[str]:
    """Describe every regular file of a path list by its content."""
    entries: list[str] = []
    for path in paths:
        if not is_regular_file(path):
            continue
        entry = _hash_entry(path, max_bytes)
        if entry is not None:
            entries.append(entry)
    return entries


def _iter_files(directory: Path) -> list[Path]:
    """List the regular files found under a directory, recursively."""
    try:
        if not directory.is_dir():
            return []
        entries = sorted(directory.rglob("*"))
    except OSError:
        return []
    return [path for path in entries if is_regular_file(path)]


def _family_metrics(
    context: Context, family: _Family, entries: Sequence[str]
) -> Iterator[Metric]:
    """Yield the inventory and baseline comparison of one family.

    Nothing anomalous is reported while no baseline has been captured: a
    first run must stay silent instead of flagging the whole host.
    """
    yield gauge(family.total, len(entries), help_text=family.total_help)
    diff = context.baseline.diff_set(family.key, entries)
    if not diff.known:
        context.log.info("no baseline for %s yet, comparison skipped", family.key)
        return
    yield gauge(
        family.changed, len(diff.added), help_text=family.changed_help, anomaly=True
    )
    if family.missing:
        yield gauge(family.missing, len(diff.removed), help_text=family.missing_help)
    for entry in diff.added[:_LOG_SAMPLE]:
        context.log.warning("%s: entry absent from the baseline: %s", family.key, entry)


@register
class PersistenceCollector(Collector):
    """Inventory and watch every place from which code is restarted."""

    name = "persistence"
    tier = Tier.SLOW
    description = "Boot and scheduled execution persistence"
    defaults: ClassVar[Mapping[str, str]] = {
        "unit_dirs": _DEFAULT_UNIT_DIRS,
        "transient_unit_dir": "/run/systemd/system",
        "allow_transient_units": "false",
        "user_unit_dirs": "/home/*/.config/systemd/user, /root/.config/systemd/user",
        "linger_dir": "/var/lib/systemd/linger",
        "cron_paths": _DEFAULT_CRON_PATHS,
        "at_dir": "/var/spool/cron/atjobs",
        "shell_init_paths": _DEFAULT_SHELL_INIT_PATHS,
        "boot_hook_paths": _DEFAULT_BOOT_HOOK_PATHS,
        "boot_config_paths": "/etc/default/grub, /boot/grub/grub.cfg",
        "boot_image_paths": "/boot/vmlinuz-*, /boot/initrd.img-*",
        "container_runtime": "podman",
        "max_hash_bytes": str(_DEFAULT_MAX_HASH_BYTES),
    }

    def collect(self, context: Context) -> Iterator[Metric]:
        """Yield the persistence samples, never raising."""
        sections = (
            self._systemd_state,
            self._unit_files,
            self._user_units,
            self._cron_jobs,
            self._shell_init,
            self._boot_hooks,
            self._boot_images,
            self._containers,
        )
        for section in sections:
            try:
                yield from section(context)
            except Exception as failure:  # pylint: disable=broad-exception-caught
                context.log.warning("section %s failed: %s", section.__name__, failure)

    def _max_hash_bytes(self, context: Context) -> int:
        """Return the size above which a file is tracked without hashing."""
        return context.option_int("max_hash_bytes", _DEFAULT_MAX_HASH_BYTES)

    def _systemd_state(self, context: Context) -> Iterator[Metric]:
        """Expose the enabled units and the loaded timers."""
        units = run_command(
            [
                "systemctl",
                "list-unit-files",
                "--state=enabled",
                "--no-legend",
                "--no-pager",
                "--plain",
            ],
            timeout=_COMMAND_TIMEOUT,
        )
        if not units.ok:
            context.log.warning("systemctl is unusable, unit inventory skipped")
            yield gauge(
                "tool_unavailable", 1, labels={"tool": "systemctl"}, help_text=_HELP_TOOL
            )
            return
        names = [line.split()[0] for line in units.lines() if line.split()]
        yield from _family_metrics(context, _UNITS_ENABLED, names)
        timers = run_command(
            ["systemctl", "list-timers", "--no-legend", "--no-pager", "--all"],
            timeout=_COMMAND_TIMEOUT,
        )
        if timers.ok:
            loaded = [line for line in timers.lines() if not line.endswith("listed.")]
            yield gauge("timers_active", len(loaded), help_text=_HELP_TIMERS)
        else:
            context.log.warning("systemctl list-timers refused, timer count skipped")

    def _unit_files(self, context: Context) -> Iterator[Metric]:
        """Hash the system unit files and count the transient ones."""
        max_bytes = self._max_hash_bytes(context)
        transient_dir = Path(context.option("transient_unit_dir"))
        entries: list[str] = []
        transient = 0
        for directory in context.option_paths("unit_dirs"):
            files = _iter_files(directory)
            entries.extend(_hash_entries(files, max_bytes))
            if directory == transient_dir:
                transient = len(files)
        yield from _family_metrics(context, _UNIT_FILES, entries)
        allowed = context.option_bool("allow_transient_units", False)
        if transient and not allowed:
            context.log.warning("%d transient unit files in %s", transient, transient_dir)
        yield gauge(
            "units_transient",
            transient,
            help_text=_HELP_UNITS_TRANSIENT,
            anomaly=not allowed,
        )

    def _user_units(self, context: Context) -> Iterator[Metric]:
        """Expose the per-user units and the users allowed to linger."""
        max_bytes = self._max_hash_bytes(context)
        entries: list[str] = []
        for directory in context.option_paths("user_unit_dirs"):
            entries.extend(_hash_entries(_iter_files(directory), max_bytes))
        linger = _iter_files(Path(context.option("linger_dir")))
        entries.extend(f"linger:{path.name}" for path in linger)
        yield from _family_metrics(context, _USER_UNITS, entries)
        yield gauge("linger_users", len(linger), help_text=_HELP_LINGER)

    def _cron_jobs(self, context: Context) -> Iterator[Metric]:
        """Expose the cron entries and the queued at jobs."""
        max_bytes = self._max_hash_bytes(context)
        entries = _hash_entries(context.option_paths("cron_paths"), max_bytes)
        yield from _family_metrics(context, _CRON, entries)
        jobs = _iter_files(Path(context.option("at_dir")))
        yield gauge("at_jobs", len(jobs), help_text=_HELP_AT_JOBS)

    def _shell_init(self, context: Context) -> Iterator[Metric]:
        """Expose the shell initialisation files, system wide and per user."""
        entries = _hash_entries(
            context.option_paths("shell_init_paths"), self._max_hash_bytes(context)
        )
        yield from _family_metrics(context, _SHELL_INIT, entries)

    def _boot_hooks(self, context: Context) -> Iterator[Metric]:
        """Expose rc.local, motd, udev and loader hook files."""
        entries = _hash_entries(
            context.option_paths("boot_hook_paths"), self._max_hash_bytes(context)
        )
        yield from _family_metrics(context, _BOOT_HOOKS, entries)

    def _boot_images(self, context: Context) -> Iterator[Metric]:
        """Expose the boot configuration and the kernel images.

        Kernel and initramfs images are tens of megabytes: they are
        followed by size and mtime, which a rebuild changes anyway, so the
        slow tier never pays for hashing them.
        """
        entries = _hash_entries(
            context.option_paths("boot_config_paths"), self._max_hash_bytes(context)
        )
        for path in context.option_paths("boot_image_paths"):
            if not is_regular_file(path):
                continue
            entry = _stat_entry(path)
            if entry is not None:
                entries.append(entry)
        yield from _family_metrics(context, _BOOT_IMAGES, entries)

    def _containers(self, context: Context) -> Iterator[Metric]:
        """Expose the running containers able to escape their isolation."""
        runtime = context.option("container_runtime").strip()
        if not runtime:
            return
        listing = run_command(
            [runtime, "ps", "--format", "{{.ID}}"], timeout=_RUNTIME_TIMEOUT
        )
        if not listing.executed:
            context.log.info("%s is not installed, container metrics skipped", runtime)
            return
        if not listing.ok:
            context.log.warning("%s ps refused: %s", runtime, listing.stderr.strip())
            yield gauge(
                "tool_unavailable", 1, labels={"tool": runtime}, help_text=_HELP_TOOL
            )
            return
        identifiers = listing.lines()
        yield gauge(
            "containers_running", len(identifiers), help_text=_HELP_CONTAINERS_RUNNING
        )
        if not identifiers:
            yield gauge(
                "containers_privileged",
                0,
                help_text=_HELP_CONTAINERS_PRIVILEGED,
                anomaly=True,
            )
            yield gauge(
                "containers_runtime_socket_mounted",
                0,
                help_text=_HELP_CONTAINERS_SOCKET,
                anomaly=True,
            )
            return
        yield from _container_risks(context, runtime, identifiers)


def _container_risks(
    context: Context, runtime: str, identifiers: Sequence[str]
) -> Iterator[Metric]:
    """Count privileged containers and runtime sockets mounted inside them.

    Two single-field inspections are used rather than one combined
    template: a scalar template is guaranteed to print exactly one line
    per container, which keeps the mapping unambiguous.
    """
    privileged = run_command(
        [runtime, "inspect", "--format", "{{.HostConfig.Privileged}}", *identifiers],
        timeout=_RUNTIME_TIMEOUT,
    )
    if privileged.ok:
        count = sum(1 for line in privileged.lines() if line.lower() == "true")
        if count:
            context.log.warning("%d privileged containers are running", count)
        yield gauge(
            "containers_privileged",
            count,
            help_text=_HELP_CONTAINERS_PRIVILEGED,
            anomaly=True,
        )
    else:
        context.log.warning("%s inspect refused, privileged count skipped", runtime)
    mounts = run_command(
        [
            runtime,
            "inspect",
            "--format",
            "{{range .Mounts}}{{.Source}}:{{.Destination}},{{end}}",
            *identifiers,
        ],
        timeout=_RUNTIME_TIMEOUT,
    )
    if not mounts.ok:
        context.log.warning("%s inspect refused, socket mount count skipped", runtime)
        return
    exposed = sum(
        1
        for line in mounts.lines()
        if any(hint in line for hint in _SOCKET_HINTS)
    )
    if exposed:
        context.log.warning("%d containers mount a runtime socket", exposed)
    yield gauge(
        "containers_runtime_socket_mounted",
        exposed,
        help_text=_HELP_CONTAINERS_SOCKET,
        anomaly=True,
    )
