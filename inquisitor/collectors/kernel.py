"""Kernel state and hardening collector.

Watches what the kernel is made of right now: the modules it loaded, the
taint flags it accumulated, the security sysctl it enforces, the LSM it
runs, and the few userland hooks that a rootkit has to touch to survive a
reboot. Everything is read from /proc and /sys: no external binary, no
filesystem walk, no hashing of anything large, so the whole run stays well
under a second and is safe to schedule every minute.

The security sysctl listed in `sysctl_expected` belong to this collector
and to it alone, including the net.* ones: the network collector must not
duplicate them.

Options (section [kernel] of the configuration):
  sysctl_expected
      Comma separated entries, written "key=value", "key>=value" or
      "key<=value". Each key is read from /proc/sys/<key with dots turned
      into slashes>; the `sysctl` binary is never invoked. A key whose
      current value does not satisfy its entry feeds `sysctl_unexpected`.

      An operator other than `=` declares the direction in which the host is
      allowed to exceed the expectation, and a value that exceeds it feeds
      `sysctl_stricter` instead, logged at info level. The direction has to
      be declared because strictness cannot be deduced from the number: on
      `rp_filter` 1 is stricter than 2, on `ip_forward` 0 is stricter than
      1, and on `suid_dumpable` 0 is the strict value while 1 is the lax
      one. Only the keys carrying a genuinely stricter value above the
      expectation use `>=` by default; a boolean knob keeps `=`, which says
      exactly what it means.
  expected_lsm
      Comma separated list of LSM that must appear in
      /sys/kernel/security/lsm. A missing one feeds `lsm_missing`.
  bpf_pin_dir
      Mount point of the BPF pseudo-filesystem, walked with a bounded
      breadth-first traversal to count pinned objects.
  bpf_max_entries
      Hard cap on the number of BPF pins counted, so a hostile or huge
      bpffs can never turn this collector into a filesystem walk.
  preload_path
      Path of the dynamic loader preload file, empty by default on a sane
      host and a classic userland rootkit vector when it is not.
  kprobes_path
      Path of the active kprobes list, only readable as root and only when
      debugfs is mounted.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from re import compile as re_compile
from typing import Callable, ClassVar, Iterator, Mapping, Sequence

from ..metrics import Metric, gauge
from ..registry import Collector, Context, Tier, register
from ..util import read_lines, read_text, sha256_text

_PROC_SYS = Path("/proc/sys")
_MODULES_PATH = Path("/proc/modules")
_TAINT_PATH = _PROC_SYS / "kernel/tainted"
_MODULES_DISABLED_PATH = _PROC_SYS / "kernel/modules_disabled"
_BOOT_ID_PATH = _PROC_SYS / "kernel/random/boot_id"
_UPTIME_PATH = Path("/proc/uptime")
_LSM_PATH = Path("/sys/kernel/security/lsm")
_APPARMOR_PROFILES_PATH = Path("/sys/kernel/security/apparmor/profiles")
_SELINUX_ENFORCE_PATH = Path("/sys/fs/selinux/enforce")
_LOCKDOWN_PATH = Path("/sys/kernel/security/lockdown")

#: A sysctl key may only contain these characters, which keeps a hostile
#: configuration file from reaching outside /proc/sys.
_SYSCTL_KEY_RE = re_compile(r"^[a-z0-9][a-z0-9_.-]*$")

#: Operators accepted in `sysctl_expected`, longest first so that the two
#: character ones are recognised before the bare equal sign.
_OPERATORS = (">=", "<=", "=")

#: Depth limit of the bpffs traversal: pins live a couple of levels down.
_BPF_MAX_DEPTH = 4

#: Documented kernel taint bits, as (bit, label value) pairs. The label set
#: is closed by construction, so the `bit` label stays bounded.
_TAINT_BITS: tuple[tuple[int, str], ...] = (
    (0, "proprietary_module"),
    (1, "forced_module"),
    (2, "cpu_out_of_spec"),
    (3, "forced_rmmod"),
    (4, "machine_check"),
    (5, "bad_page"),
    (6, "user"),
    (7, "oops"),
    (8, "acpi_overridden"),
    (9, "warning"),
    (10, "staging_driver"),
    (11, "firmware_workaround"),
    (12, "out_of_tree_module"),
    (13, "unsigned_module"),
    (14, "soft_lockup"),
    (15, "livepatch"),
    (16, "auxiliary"),
    (17, "randstruct"),
    (18, "test"),
)

#: Taint bits that describe code the kernel should never have accepted.
_DANGEROUS_TAINT_BITS = frozenset({1, 12, 13})

#: Lockdown modes exposed by the kernel, in increasing order of strictness.
_LOCKDOWN_MODES = ("none", "integrity", "confidentiality")

_HELP_MODULES_LOADED = "Number of kernel modules currently loaded"
_HELP_MODULES_UNEXPECTED = "Loaded modules absent from the baseline"
_HELP_MODULES_MISSING = "Baseline modules no longer loaded"
_HELP_TAINT = "Raw value of /proc/sys/kernel/tainted"
_HELP_TAINT_BIT = "1 when a documented kernel taint bit is set"
_HELP_TAINT_DANGEROUS = "Taint bits set that indicate forced, out-of-tree or unsigned module code"
_HELP_MODULES_DISABLED = "1 when further module loading is disabled"
_HELP_SYSCTL_VALUE = "Current value of a monitored security sysctl"
_HELP_SYSCTL_UNEXPECTED = "Monitored sysctl whose value differs from the expected one"
_HELP_SYSCTL_STRICTER = "Monitored sysctl whose value is stricter than the expected one"
_HELP_SYSCTL_UNAVAILABLE = "Monitored sysctl that could not be read"
_HELP_LSM_ENABLED = "1 for each Linux Security Module active in the running kernel"
_HELP_LSM_MISSING = "Expected Linux Security Modules absent from the running kernel"
_HELP_LSM_UNAVAILABLE = "1 when the list of active Linux Security Modules cannot be read"
_HELP_APPARMOR_PROFILES = "Number of AppArmor profiles known to the kernel"
_HELP_APPARMOR_ENFORCE = "Number of AppArmor profiles in enforce mode"
_HELP_APPARMOR_UNAVAILABLE = "1 when the AppArmor profile list cannot be read"
_HELP_SELINUX_ENFORCE = "SELinux enforcing flag as reported by selinuxfs"
_HELP_LOCKDOWN_MODE = "1 for the kernel lockdown mode currently active"
_HELP_LOCKDOWN_UNAVAILABLE = "1 when the kernel lockdown state cannot be read"
_HELP_PRELOAD_PRESENT = "1 when the dynamic loader preload file exists"
_HELP_PRELOAD_ENTRIES = "Libraries forced into every process through the loader preload file"
_HELP_BPF_PINNED = "Number of BPF objects pinned in the BPF filesystem"
_HELP_BPF_UNEXPECTED = "Pinned BPF objects absent from the baseline"
_HELP_BPF_MISSING = "Baseline pinned BPF objects that disappeared"
_HELP_BPF_TRUNCATED = "1 when the pinned BPF object count hit its traversal cap"
_HELP_KPROBES_ACTIVE = "Number of kprobes currently installed"
_HELP_KPROBES_UNEXPECTED = "Installed kprobes absent from the baseline"
_HELP_KPROBES_MISSING = "Baseline kprobes no longer installed"
_HELP_KPROBES_UNAVAILABLE = "1 when the kprobes list exists but cannot be read"
_HELP_BOOT_ID_CHANGED = "1 when the boot identifier differs from the baseline one"
_HELP_UPTIME = "Seconds elapsed since the kernel booted"


@dataclass(frozen=True, slots=True)
class _Pins:
    """Outcome of a bounded traversal of the BPF filesystem."""

    names: tuple[str, ...]
    truncated: bool


def _int_pair(first: str, second: str) -> tuple[int, int] | None:
    """Return both values as integers, None when either one is not numeric."""
    try:
        return int(first, 10), int(second, 10)
    except ValueError:
        return None


class _Verdict(Enum):
    """How a current sysctl value stands against its expectation."""

    MATCH = "match"
    STRICTER = "stricter"
    UNEXPECTED = "unexpected"


@dataclass(frozen=True, slots=True)
class _Expectation:
    """One entry of `sysctl_expected`, operator included."""

    key: str
    operator: str
    value: str

    @property
    def expression(self) -> str:
        """The expectation as written in the option, bare for an exact one."""
        return self.value if self.operator == "=" else f"{self.operator}{self.value}"

    def verdict(self, current: str) -> _Verdict:
        """Classify a current value: equal, stricter, or unexpected.

        A value is only ever stricter in the direction the operator declares,
        and never for an exact entry: the option is the single place where
        the meaning of a sysctl lives.
        """
        if current == self.value:
            return _Verdict.MATCH
        if self.operator == "=":
            return _Verdict.UNEXPECTED
        numbers = _int_pair(current, self.value)
        if numbers is None:
            return _Verdict.UNEXPECTED
        observed, expected = numbers
        exceeds = observed > expected if self.operator == ">=" else observed < expected
        return _Verdict.STRICTER if exceeds else _Verdict.UNEXPECTED


def _parse_expectations(entries: Sequence[str]) -> tuple[_Expectation, ...]:
    """Turn "key=value", "key>=value" and "key<=value" entries into expectations."""
    expectations: list[_Expectation] = []
    for entry in entries:
        for operator in _OPERATORS:
            key, separator, value = entry.partition(operator)
            if separator:
                break
        else:
            continue
        clean_key = key.strip().lower()
        if not _SYSCTL_KEY_RE.match(clean_key) or ".." in clean_key:
            continue
        expectations.append(
            _Expectation(key=clean_key, operator=operator, value=value.strip())
        )
    return tuple(expectations)


def _read_int(path: Path) -> int | None:
    """Read a single integer from a pseudo-file, None when unavailable."""
    content = read_text(path)
    if content is None:
        return None
    try:
        return int(content.split()[0], 10)
    except (IndexError, ValueError):
        return None


def _active_lockdown(content: str) -> str | None:
    """Extract the bracketed mode from the lockdown pseudo-file."""
    for token in content.split():
        if token.startswith("[") and token.endswith("]"):
            mode = token[1:-1].lower()
            return mode if mode in _LOCKDOWN_MODES else None
    return None


def _collect_pins(root: Path, limit: int) -> _Pins:
    """List pinned objects under a directory, breadth-first and bounded."""
    names: list[str] = []
    truncated = False
    pending: deque[tuple[Path, int]] = deque([(root, 0)])
    while pending:
        current, depth = pending.popleft()
        try:
            entries = sorted(current.iterdir())
        except OSError:
            continue
        for entry in entries:
            if len(names) >= limit:
                truncated = True
                return _Pins(names=tuple(names), truncated=truncated)
            if entry.is_dir():
                if depth < _BPF_MAX_DEPTH:
                    pending.append((entry, depth + 1))
                continue
            names.append(str(entry))
    return _Pins(names=tuple(names), truncated=truncated)


@register
class KernelCollector(Collector):
    """Kernel modules, taint, security sysctl and LSM state."""

    name = "kernel"
    tier = Tier.FAST
    description = "Kernel modules, taint and security sysctl drift"
    defaults: ClassVar[Mapping[str, str]] = {
        "sysctl_expected": (
            "kernel.yama.ptrace_scope>=1, "
            "kernel.kptr_restrict>=1, "
            "kernel.dmesg_restrict=1, "
            "kernel.unprivileged_bpf_disabled>=1, "
            "kernel.kexec_load_disabled=1, "
            "net.ipv4.ip_forward=0, "
            "net.ipv4.conf.all.rp_filter=1, "
            "net.ipv4.conf.all.accept_redirects=0, "
            "net.ipv4.conf.all.send_redirects=0, "
            "fs.protected_hardlinks=1, "
            "fs.protected_symlinks=1, "
            "fs.suid_dumpable=0"
        ),
        "expected_lsm": "apparmor",
        "bpf_pin_dir": "/sys/fs/bpf",
        "bpf_max_entries": "2000",
        "preload_path": "/etc/ld.so.preload",
        "kprobes_path": "/sys/kernel/debug/kprobes/list",
    }

    def collect(self, context: Context) -> Iterator[Metric]:
        """Yield the current kernel state, never raising."""
        sections: tuple[Callable[[Context], list[Metric]], ...] = (
            self._modules,
            self._taint,
            self._sysctl,
            self._lsm,
            self._lockdown,
            self._preload,
            self._bpf,
            self._kprobes,
            self._boot,
        )
        for section in sections:
            try:
                yield from section(context)
            except Exception as error:  # pylint: disable=broad-exception-caught
                context.log.warning(
                    "kernel section %s failed: %s", section.__name__, error
                )

    def _modules(self, context: Context) -> list[Metric]:
        """Inventory /proc/modules and diff it against the baseline."""
        loaded = sorted(
            {line.split()[0] for line in read_lines(_MODULES_PATH) if line.split()}
        )
        metrics = [
            gauge("modules_loaded", len(loaded), help_text=_HELP_MODULES_LOADED)
        ]
        diff = context.baseline.diff_set("modules", loaded)
        if not diff.known:
            return metrics
        if diff.added:
            context.log.warning(
                "kernel modules absent from the baseline: %s", ", ".join(diff.added)
            )
        if diff.removed:
            context.log.warning(
                "baseline kernel modules no longer loaded: %s", ", ".join(diff.removed)
            )
        metrics.append(
            gauge(
                "modules_unexpected",
                len(diff.added),
                help_text=_HELP_MODULES_UNEXPECTED,
                anomaly=True,
            )
        )
        metrics.append(
            gauge("modules_missing", len(diff.removed), help_text=_HELP_MODULES_MISSING)
        )
        return metrics

    def _taint(self, context: Context) -> list[Metric]:
        """Expose the raw taint value and decode its documented bits."""
        metrics: list[Metric] = []
        disabled = _read_int(_MODULES_DISABLED_PATH)
        if disabled is not None:
            metrics.append(
                gauge(
                    "modules_disabled", disabled, help_text=_HELP_MODULES_DISABLED
                )
            )
        tainted = _read_int(_TAINT_PATH)
        if tainted is None:
            context.log.warning("kernel taint value unreadable at %s", _TAINT_PATH)
            return metrics
        metrics.append(gauge("taint", tainted, help_text=_HELP_TAINT))
        dangerous = 0
        for bit, label in _TAINT_BITS:
            is_set = bool(tainted >> bit & 1)
            metrics.append(
                gauge(
                    "taint_bit",
                    1 if is_set else 0,
                    labels={"bit": label},
                    help_text=_HELP_TAINT_BIT,
                )
            )
            if is_set and bit in _DANGEROUS_TAINT_BITS:
                dangerous += 1
                context.log.warning("dangerous kernel taint bit set: %s", label)
        metrics.append(
            gauge(
                "taint_dangerous",
                dangerous,
                help_text=_HELP_TAINT_DANGEROUS,
                anomaly=True,
            )
        )
        return metrics

    def _sysctl(self, context: Context) -> list[Metric]:
        """Compare every monitored sysctl with its expected value."""
        expectations = _parse_expectations(context.option_list("sysctl_expected"))
        metrics: list[Metric] = []
        unexpected = 0
        stricter = 0
        unavailable = 0
        for expectation in expectations:
            key = expectation.key
            content = read_text(_PROC_SYS / key.replace(".", "/"))
            if content is None:
                unavailable += 1
                context.log.warning("security sysctl unreadable: %s", key)
                continue
            current = " ".join(content.split())
            try:
                metrics.append(
                    gauge(
                        "sysctl_value",
                        int(current, 10),
                        labels={"key": key},
                        help_text=_HELP_SYSCTL_VALUE,
                    )
                )
            except ValueError:
                pass
            verdict = expectation.verdict(current)
            if verdict is _Verdict.STRICTER:
                stricter += 1
                context.log.info(
                    "security sysctl %s is %s, stricter than the expected %s",
                    key,
                    current,
                    expectation.expression,
                )
            elif verdict is _Verdict.UNEXPECTED:
                unexpected += 1
                context.log.warning(
                    "security sysctl %s is %s, expected %s",
                    key,
                    current,
                    expectation.expression,
                )
        metrics.append(
            gauge(
                "sysctl_unexpected",
                unexpected,
                help_text=_HELP_SYSCTL_UNEXPECTED,
                anomaly=True,
            )
        )
        metrics.append(
            gauge("sysctl_stricter", stricter, help_text=_HELP_SYSCTL_STRICTER)
        )
        metrics.append(
            gauge(
                "sysctl_unavailable", unavailable, help_text=_HELP_SYSCTL_UNAVAILABLE
            )
        )
        return metrics

    def _lsm(self, context: Context) -> list[Metric]:
        """Report active security modules, AppArmor profiles and SELinux."""
        metrics: list[Metric] = []
        content = read_text(_LSM_PATH)
        if content is None:
            metrics.append(gauge("lsm_unavailable", 1, help_text=_HELP_LSM_UNAVAILABLE))
        active = {
            item.strip().lower()
            for item in (content or "").replace("\n", ",").split(",")
            if item.strip()
        }
        for module in sorted(active):
            metrics.append(
                gauge(
                    "lsm_enabled", 1, labels={"lsm": module}, help_text=_HELP_LSM_ENABLED
                )
            )
        if content is not None:
            missing = [
                item
                for item in (entry.lower() for entry in context.option_list("expected_lsm"))
                if item not in active
            ]
            if missing:
                context.log.warning(
                    "expected security modules not active: %s", ", ".join(missing)
                )
            metrics.append(
                gauge(
                    "lsm_missing",
                    len(missing),
                    help_text=_HELP_LSM_MISSING,
                    anomaly=True,
                )
            )
        metrics.extend(self._apparmor(context))
        selinux = _read_int(_SELINUX_ENFORCE_PATH)
        if selinux is not None:
            metrics.append(
                gauge("selinux_enforce", selinux, help_text=_HELP_SELINUX_ENFORCE)
            )
        return metrics

    def _apparmor(self, context: Context) -> list[Metric]:
        """Count AppArmor profiles, total and in enforce mode."""
        if not _APPARMOR_PROFILES_PATH.exists():
            return []
        content = read_text(_APPARMOR_PROFILES_PATH)
        if content is None:
            context.log.warning(
                "AppArmor profiles unreadable at %s", _APPARMOR_PROFILES_PATH
            )
            return [
                gauge(
                    "apparmor_unavailable", 1, help_text=_HELP_APPARMOR_UNAVAILABLE
                )
            ]
        lines = [line for line in content.splitlines() if line.strip()]
        enforcing = sum(1 for line in lines if line.rstrip().endswith("(enforce)"))
        return [
            gauge(
                "apparmor_profiles", len(lines), help_text=_HELP_APPARMOR_PROFILES
            ),
            gauge(
                "apparmor_profiles_enforce",
                enforcing,
                help_text=_HELP_APPARMOR_ENFORCE,
            ),
        ]

    def _lockdown(self, context: Context) -> list[Metric]:
        """Expose the active kernel lockdown mode."""
        if not _LOCKDOWN_PATH.exists():
            return []
        content = read_text(_LOCKDOWN_PATH)
        mode = _active_lockdown(content) if content is not None else None
        if mode is None:
            context.log.warning("kernel lockdown state unreadable at %s", _LOCKDOWN_PATH)
            return [
                gauge(
                    "lockdown_unavailable", 1, help_text=_HELP_LOCKDOWN_UNAVAILABLE
                )
            ]
        return [
            gauge(
                "lockdown_mode",
                1 if candidate == mode else 0,
                labels={"mode": candidate},
                help_text=_HELP_LOCKDOWN_MODE,
            )
            for candidate in _LOCKDOWN_MODES
        ]

    def _preload(self, context: Context) -> list[Metric]:
        """Watch the dynamic loader preload file."""
        path = Path(context.option("preload_path"))
        if not path.is_absolute():
            return []
        content = read_text(path)
        if content is None:
            return [gauge("preload_present", 0, help_text=_HELP_PRELOAD_PRESENT)]
        entries = [line.strip() for line in content.splitlines() if line.strip()]
        if entries:
            context.log.warning(
                "%s forces %d libraries into every process: %s",
                path,
                len(entries),
                ", ".join(entries),
            )
        return [
            gauge("preload_present", 1, help_text=_HELP_PRELOAD_PRESENT),
            gauge(
                "preload_entries",
                len(entries),
                help_text=_HELP_PRELOAD_ENTRIES,
                anomaly=True,
            ),
        ]

    def _bpf(self, context: Context) -> list[Metric]:
        """Count pinned BPF objects and diff them against the baseline."""
        root = Path(context.option("bpf_pin_dir"))
        if not root.is_absolute() or not root.is_dir():
            return []
        limit = max(1, context.option_int("bpf_max_entries", 2000))
        pins = _collect_pins(root, limit)
        metrics = [
            gauge("bpf_pinned", len(pins.names), help_text=_HELP_BPF_PINNED),
            gauge(
                "bpf_pinned_truncated",
                1 if pins.truncated else 0,
                help_text=_HELP_BPF_TRUNCATED,
            ),
        ]
        diff = context.baseline.diff_set("bpf_pins", pins.names)
        if not diff.known:
            return metrics
        if diff.added:
            context.log.warning(
                "pinned BPF objects absent from the baseline: %s", ", ".join(diff.added)
            )
        metrics.append(
            gauge(
                "bpf_unexpected",
                len(diff.added),
                help_text=_HELP_BPF_UNEXPECTED,
                anomaly=True,
            )
        )
        metrics.append(
            gauge("bpf_missing", len(diff.removed), help_text=_HELP_BPF_MISSING)
        )
        return metrics

    def _kprobes(self, context: Context) -> list[Metric]:
        """Count installed kprobes and diff them against the baseline."""
        path = Path(context.option("kprobes_path"))
        if not path.is_absolute() or not path.exists():
            return []
        content = read_text(path)
        if content is None:
            context.log.warning("kprobes list unreadable at %s", path)
            return [
                gauge(
                    "kprobes_unavailable", 1, help_text=_HELP_KPROBES_UNAVAILABLE
                )
            ]
        probes = sorted(
            {
                fields[2]
                for fields in (line.split() for line in content.splitlines())
                if len(fields) >= 3
            }
        )
        metrics = [
            gauge("kprobes_active", len(probes), help_text=_HELP_KPROBES_ACTIVE)
        ]
        diff = context.baseline.diff_set("kprobes", probes)
        if not diff.known:
            return metrics
        if diff.added:
            context.log.warning(
                "kprobes absent from the baseline: %s", ", ".join(diff.added)
            )
        metrics.append(
            gauge(
                "kprobes_unexpected",
                len(diff.added),
                help_text=_HELP_KPROBES_UNEXPECTED,
                anomaly=True,
            )
        )
        metrics.append(
            gauge("kprobes_missing", len(diff.removed), help_text=_HELP_KPROBES_MISSING)
        )
        return metrics

    def _boot(self, context: Context) -> list[Metric]:
        """Expose uptime and whether the host booted since the baseline.

        A reboot is not an anomaly by itself: alerting correlates a changed
        boot identifier with a short uptime and with the change window.
        """
        metrics: list[Metric] = []
        boot_id = read_text(_BOOT_ID_PATH)
        if boot_id is not None and boot_id.strip():
            digest = sha256_text(boot_id.strip())
            changed = context.baseline.diff_value("boot_id", digest)
            if changed is not None:
                metrics.append(
                    gauge(
                        "boot_id_changed",
                        1 if changed else 0,
                        help_text=_HELP_BOOT_ID_CHANGED,
                    )
                )
        content = read_text(_UPTIME_PATH)
        if content is not None:
            try:
                metrics.append(
                    gauge(
                        "uptime_seconds",
                        int(float(content.split()[0])),
                        help_text=_HELP_UPTIME,
                    )
                )
            except (IndexError, ValueError):
                context.log.warning("uptime unreadable at %s", _UPTIME_PATH)
        return metrics
