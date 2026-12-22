"""Package provenance: what dpkg knows, what it does not, and what is pending.

This collector is the provenance side of the agent. It asks dpkg whether the
files it shipped still match what it recorded, whether a binary sitting in a
PATH directory belongs to any package at all, which packages are installed,
how far behind the host is on updates, and whether the repositories it trusts
have changed.

It never modifies anything. Every apt invocation uses the simulation mode, so
no lock is taken in write mode and no package database is touched.

Boundaries with the other collectors are deliberate: file hashes of critical
configuration files belong to `fim`, execution entry points to `persistence`,
accounts to `accounts`, kernel modules to `kernel`.

Cardinality is bounded by construction: the only label used is `tool`, on the
availability gauge, and its values come from a fixed list. Nothing is labelled
per package, per file or per repository; the details go to the log.

Options, in the `[packages]` section of the configuration:

- `path_dirs`: directories whose binaries must belong to a package.
- `unpackaged_allowed_prefixes`: prefixes exempt from that rule.
  /usr/local is normally outside any package, so it is exempt by default.
  The symlinks created by update-alternatives, which point into
  /etc/alternatives, are always exempt: dpkg owns the target, never the
  symlink, so they are not a provenance gap.
- `include_conffiles`: when false, the configuration files dpkg marks `c` are
  excluded from `dpkg_modified_files` and counted apart. They change
  legitimately on every host, which is why the default is false.
- `include_missing`: when true, the files dpkg reports as missing are counted
  in `dpkg_modified_files`. The default is false: a host built with dpkg
  `path-exclude` rules, which includes every container image and every
  minbase install, legitimately misses thousands of documentation files, and
  an agent that reports ten thousand anomalies on its first run is an agent
  nobody reads on its tenth. The count stays visible either way in
  `dpkg_missing_files`, which carries no anomaly flag: alert on it directly
  on hosts where a missing packaged file is meaningful.
- `sources_files`: repository definition files hashed together, one-line
  format and deb822 `.sources` alike.
- `apt_update_stamp`: file whose mtime dates the last successful index
  refresh, with `apt_lists_dir` as a fallback.
- `apt_lists_dir`: fallback for the index refresh date.
- `unattended_upgrades_dir`: log directory dating the last unattended run.
  Nothing is exposed when it does not exist.
- `verify_timeout`: timeout, in seconds, of `dpkg -V`. The default is
  generous because a full verification reads every packaged file.
- `command_timeout`: timeout, in seconds, of the other commands.
- `query_batch`: number of paths per `dpkg -S` invocation. The lookup is
  batched on purpose: one invocation per file would take minutes.

Installing a package is a legitimate and frequent administration act, so
`packages_unexpected` and `packages_removed` carry no anomaly flag. They are
inventory drift, meant for a dashboard and for correlation, not for a
first-level alert. What does carry an anomaly here is tampering with files
dpkg shipped, a binary belonging to no package, and a repository change.
"""

from __future__ import annotations

from dataclasses import dataclass
from os import readlink, scandir
from os.path import dirname, join, normpath, realpath
from pathlib import Path
from stat import S_ISDIR, S_ISLNK
from time import time
from typing import ClassVar, Iterable, Iterator, Mapping, Sequence

from ..metrics import Metric, gauge
from ..registry import Collector, Context, Tier, register
from ..util import CommandResult, file_mtime, read_text, run_command, sha256_text
from ._common import sample

#: Column layout of the `rpm` verify format used by `dpkg -V`: nine attribute
#: characters, a space, the file type, a space, then the path.
_VERIFY_FLAGS = slice(0, 9)
_VERIFY_KIND = 10
_VERIFY_PATH = 12
_VERIFY_MIN_LENGTH = 13

#: Marker dpkg uses instead of the attribute string for an absent file.
_VERIFY_MISSING = "missing"

#: File type character marking a configuration file.
_VERIFY_CONFFILE = "c"

#: Offending entries logged per check. The rest is only counted.

#: deb822 fields that turn signature checking off for a repository.
_UNTRUSTED_FIELDS = frozenset({"trusted", "allow-insecure"})

#: Where update-alternatives keeps the targets of the PATH symlinks it owns.
_ALTERNATIVES_PREFIX = "/etc/alternatives/"

#: Modified paths resolved back to a package name. Beyond that ceiling the
#: package count is a lower bound: the lookup costs one subprocess per batch.
_MAX_OWNER_LOOKUP = 2000

_DEFAULT_VERIFY_TIMEOUT = 600.0
_DEFAULT_COMMAND_TIMEOUT = 120.0
_DEFAULT_QUERY_BATCH = 200

_HELP_TOOL = "1 when the packaging tool is missing, so the collector is degraded"
_HELP_VERIFY = "1 when dpkg -V could not run or timed out, so no file was verified"
_HELP_MODIFIED_FILES = "Number of packaged files whose content no longer matches dpkg"
_HELP_MODIFIED_PACKAGES = "Number of packages owning at least one modified file"
_HELP_MODIFIED_CONFFILES = "Number of modified configuration files, which change legitimately"
_HELP_MISSING_FILES = "Number of packaged files dpkg reports as absent"
_HELP_UNPACKAGED = "Number of binaries in the PATH directories owned by no package"
_HELP_SCANNED = "Number of binaries checked for package ownership"
_HELP_INSTALLED = "Number of installed packages"
_HELP_UNEXPECTED = "Number of installed packages absent from the baseline"
_HELP_REMOVED = "Number of baseline packages no longer installed"
_HELP_UPDATES = "Number of packages an upgrade would install"
_HELP_SECURITY = "Number of pending updates coming from a security repository"
_HELP_UPDATES_UNAVAILABLE = "1 when the pending updates could not be simulated"
_HELP_SOURCES = "1 when the repository definitions differ from the baseline"
_HELP_UNTRUSTED = "Number of repositories declared trusted or allowed to be insecure"
_HELP_HELD = "Number of packages held back from upgrades"
_HELP_UPDATE_AGE = "Seconds since the package indexes were last refreshed"
_HELP_UNATTENDED_AGE = "Seconds since the last unattended-upgrades run"



def _canonical(path: str) -> str:
    """Resolve the directory part of a path, keeping the file name intact.

    On a usr-merged host /bin is a symlink to /usr/bin and dpkg only knows the
    /usr form, so a query on /bin/ls finds nothing. Resolving the directory
    fixes that without replacing a packaged symlink by its target, which would
    query a different file than the one that was found.
    """
    return join(realpath(dirname(path)), Path(path).name)


def _is_alternative(path: str) -> bool:
    """Tell whether a path is an update-alternatives symlink.

    update-alternatives creates /usr/bin/awk and friends at run time, so dpkg
    owns the /etc/alternatives target but not the PATH symlink pointing at it.
    Counting those as unpackaged would report dozens of false positives on any
    ordinary host.
    """
    try:
        target = readlink(path)
    except OSError:
        return False
    if not target.startswith("/"):
        target = join(dirname(path), target)
    return normpath(target).startswith(_ALTERNATIVES_PREFIX)


def _list_binaries(directories: Iterable[str]) -> set[str]:
    """Return the regular files and symlinks of a set of flat PATH directories."""
    found: set[str] = set()
    for directory in directories:
        try:
            with scandir(directory) as entries:
                for entry in entries:
                    try:
                        mode = entry.stat(follow_symlinks=False).st_mode
                    except OSError:
                        continue
                    if S_ISDIR(mode) or (S_ISLNK(mode) and _is_alternative(entry.path)):
                        continue
                    found.add(_canonical(entry.path))
        except OSError:
            continue
    return found


def _dpkg_search(paths: Sequence[str], batch: int, timeout: float) -> dict[str, tuple[str, ...]]:
    """Map paths to the packages owning them, asking dpkg in batches.

    One invocation per file would take minutes on a PATH directory, so dpkg is
    asked about many paths at once; the paths it does not know about are
    simply absent from its output, which is exactly the answer wanted here.
    """
    owners: dict[str, tuple[str, ...]] = {}
    size = max(1, batch)
    for start in range(0, len(paths), size):
        result = run_command(["dpkg", "-S", *paths[start : start + size]], timeout=timeout)
        if not result.executed:
            break
        for line in result.lines():
            names, separator, path = line.partition(": ")
            if not separator or not path.startswith("/"):
                continue
            candidates = (name.strip() for name in names.split(","))
            owners[path.strip()] = tuple(
                name for name in candidates if name and " " not in name
            )
    return owners


def _repository_digest(paths: Iterable[Path]) -> str:
    """Return one digest covering every repository definition file."""
    parts: list[str] = []
    for path in sorted(paths):
        content = read_text(path)
        if content is None:
            continue
        parts.append(f"{path}:{sha256_text(content)}")
    return sha256_text("\n".join(parts))


def _untrusted_lines(content: str) -> int:
    """Count one-line `deb` declarations that disable signature checking."""
    total = 0
    for raw in content.splitlines():
        line = raw.strip().lower()
        if line.startswith(("deb ", "deb-src ")) and (
            "trusted=yes" in line or "allow-insecure=yes" in line
        ):
            total += 1
    return total


def _untrusted_stanzas(content: str) -> int:
    """Count deb822 stanzas that disable signature checking.

    A stanza is counted once even when it carries both fields: the metric
    counts repositories, not the number of ways one was made insecure.
    """
    total = 0
    for stanza in content.split("\n\n"):
        for raw in stanza.splitlines():
            key, separator, value = raw.strip().lower().partition(":")
            if separator and key in _UNTRUSTED_FIELDS and value.strip() == "yes":
                total += 1
                break
    return total


def _untrusted_count(paths: Iterable[Path]) -> int:
    """Count the repository declarations that disable signature checking.

    Both syntaxes are covered, and both parsers are applied to every file: a
    one-line `.list` file never carries a deb822 field, and a `.sources` file
    never carries a `deb ` line, so neither parser can double count.
    """
    total = 0
    for path in paths:
        content = read_text(path)
        if content is None:
            continue
        total += _untrusted_lines(content) + _untrusted_stanzas(content)
    return total


def _newest_mtime(directory: Path) -> float | None:
    """Return the most recent mtime inside a directory, None when unreachable."""
    newest: float | None = None
    try:
        with scandir(directory) as entries:
            for entry in entries:
                try:
                    stamp = entry.stat(follow_symlinks=False).st_mtime
                except OSError:
                    continue
                if newest is None or stamp > newest:
                    newest = stamp
    except OSError:
        return None
    return newest


def _age_seconds(stamp: float | None) -> float | None:
    """Return the age of a timestamp in seconds, never negative."""
    if stamp is None:
        return None
    return max(0.0, time() - stamp)


def _count_pending(result: CommandResult) -> tuple[int, int]:
    """Count the pending updates and the security ones in an apt simulation."""
    pending = 0
    security = 0
    for line in result.lines():
        if not line.startswith("Inst "):
            continue
        pending += 1
        if "security" in line.lower():
            security += 1
    return pending, security


def _count_upgradable(result: CommandResult) -> tuple[int, int]:
    """Count the pending updates in the output of `apt list --upgradable`."""
    pending = 0
    security = 0
    for line in result.lines():
        if "[upgradable from:" not in line:
            continue
        pending += 1
        if "security" in line.split(" ", 1)[0].lower():
            security += 1
    return pending, security


@dataclass(frozen=True, slots=True)
class _VerifyReport:
    """Breakdown of a `dpkg -V` run, split by what the deviation means."""

    modified: frozenset[str]
    conffiles: int
    missing: int

    @classmethod
    def parse(
        cls, lines: Sequence[str], *, include_conffiles: bool, include_missing: bool
    ) -> _VerifyReport:
        """Aggregate the verification lines into counts, never into labels."""
        modified: set[str] = set()
        conffiles = 0
        missing = 0
        for line in lines:
            if len(line) < _VERIFY_MIN_LENGTH:
                continue
            is_conffile = line[_VERIFY_KIND] == _VERIFY_CONFFILE
            is_missing = line[_VERIFY_FLAGS].strip() == _VERIFY_MISSING
            conffiles += 1 if is_conffile else 0
            missing += 1 if is_missing else 0
            if (is_conffile and not include_conffiles) or (is_missing and not include_missing):
                continue
            modified.add(line[_VERIFY_PATH:].strip())
        return cls(modified=frozenset(modified), conffiles=conffiles, missing=missing)


@register
class PackagesCollector(Collector):
    """Report what dpkg knows about this host and how far behind it is."""

    name = "packages"
    tier = Tier.DAILY
    description = "Package provenance and pending security updates"
    defaults: ClassVar[Mapping[str, str]] = {
        "path_dirs": "/bin,/sbin,/usr/bin,/usr/sbin,/usr/local/bin,/usr/local/sbin",
        "unpackaged_allowed_prefixes": "/usr/local",
        "include_conffiles": "false",
        "include_missing": "false",
        "sources_files": "/etc/apt/sources.list,/etc/apt/sources.list.d/*",
        "apt_update_stamp": "/var/lib/apt/periodic/update-success-stamp",
        "apt_lists_dir": "/var/lib/apt/lists",
        "unattended_upgrades_dir": "/var/log/unattended-upgrades",
        "verify_timeout": str(int(_DEFAULT_VERIFY_TIMEOUT)),
        "command_timeout": str(int(_DEFAULT_COMMAND_TIMEOUT)),
        "query_batch": str(_DEFAULT_QUERY_BATCH),
    }

    def collect(self, context: Context) -> Iterator[Metric]:
        """Yield the package provenance and update samples observed right now."""
        metrics: list[Metric] = []
        try:
            metrics.extend(self._repositories(context))
            if not self._dpkg_available(context):
                metrics.append(gauge("tool_unavailable", 1, labels={"tool": "dpkg"},
                                     help_text=_HELP_TOOL))
                return iter(metrics)
            metrics.append(gauge("tool_unavailable", 0, labels={"tool": "dpkg"},
                                 help_text=_HELP_TOOL))
            metrics.extend(self._verify(context))
            metrics.extend(self._unpackaged(context))
            metrics.extend(self._inventory(context))
            metrics.extend(self._updates(context))
            metrics.extend(self._freshness(context))
        except Exception as error:  # pylint: disable=broad-exception-caught
            context.log.warning("packages: unexpected failure, samples are partial: %s", error)
        return iter(metrics)

    @staticmethod
    def _dpkg_available(context: Context) -> bool:
        """Tell whether dpkg can be run on this host."""
        timeout = context.option_float("command_timeout", _DEFAULT_COMMAND_TIMEOUT)
        if run_command(["dpkg", "--version"], timeout=timeout).executed:
            return True
        context.log.warning("packages: dpkg is not available, provenance checks are skipped")
        return False

    @classmethod
    def _verify(cls, context: Context) -> list[Metric]:
        """Count the packaged files whose content or presence changed."""
        timeout = context.option_float("verify_timeout", _DEFAULT_VERIFY_TIMEOUT)
        result = run_command(["dpkg", "-V"], timeout=timeout)
        if not result.executed:
            context.log.warning("packages: dpkg -V did not run: %s", result.stderr.strip())
            return [gauge("dpkg_verify_unavailable", 1, help_text=_HELP_VERIFY)]
        report = _VerifyReport.parse(
            result.lines(),
            include_conffiles=context.option_bool("include_conffiles", False),
            include_missing=context.option_bool("include_missing", False),
        )
        if report.modified:
            context.log.warning(
                "packages: %d packaged file(s) modified: %s",
                len(report.modified),
                sample(report.modified),
            )
        return [
            gauge("dpkg_verify_unavailable", 0, help_text=_HELP_VERIFY),
            gauge("dpkg_modified_files", len(report.modified), help_text=_HELP_MODIFIED_FILES,
                  anomaly=True),
            gauge("dpkg_modified_packages", cls._owning_packages(context, report),
                  help_text=_HELP_MODIFIED_PACKAGES),
            gauge("dpkg_modified_conffiles", report.conffiles,
                  help_text=_HELP_MODIFIED_CONFFILES),
            gauge("dpkg_missing_files", report.missing, help_text=_HELP_MISSING_FILES),
        ]

    @staticmethod
    def _owning_packages(context: Context, report: _VerifyReport) -> int:
        """Count the distinct packages owning the modified files.

        `dpkg -V` does not name the package, so the paths are resolved in a
        second batched lookup. The number of paths resolved is capped: on a
        host with thousands of deviations the count becomes a lower bound,
        which is said in the log rather than paid for in subprocesses.
        """
        if not report.modified:
            return 0
        paths = sorted(report.modified)
        if len(paths) > _MAX_OWNER_LOOKUP:
            context.log.warning(
                "packages: %d modified files, only the first %d were resolved to a package",
                len(paths),
                _MAX_OWNER_LOOKUP,
            )
            paths = paths[:_MAX_OWNER_LOOKUP]
        owners = _dpkg_search(
            paths,
            context.option_int("query_batch", _DEFAULT_QUERY_BATCH),
            context.option_float("command_timeout", _DEFAULT_COMMAND_TIMEOUT),
        )
        return len({name for names in owners.values() for name in names})

    @staticmethod
    def _unpackaged(context: Context) -> list[Metric]:
        """Count the PATH binaries that belong to no package at all."""
        allowed = tuple(
            realpath(prefix) for prefix in context.option_list("unpackaged_allowed_prefixes")
        )
        binaries = sorted(
            path
            for path in _list_binaries(context.option_list("path_dirs"))
            if not path.startswith(allowed)
        )
        owned = _dpkg_search(
            binaries,
            context.option_int("query_batch", _DEFAULT_QUERY_BATCH),
            context.option_float("command_timeout", _DEFAULT_COMMAND_TIMEOUT),
        )
        orphans = set(binaries) - set(owned)
        if orphans:
            context.log.warning(
                "packages: %d unpackaged binary/binaries: %s", len(orphans), sample(orphans)
            )
        return [
            gauge("binaries_scanned", len(binaries), help_text=_HELP_SCANNED),
            gauge("unpackaged_binaries", len(orphans), help_text=_HELP_UNPACKAGED, anomaly=True),
        ]

    @staticmethod
    def _inventory(context: Context) -> list[Metric]:
        """Compare the installed package set with the baseline.

        Neither drift direction is an anomaly: installing or removing a
        package is ordinary administration. The samples exist to date and
        correlate a change, not to raise an alert on their own.
        """
        timeout = context.option_float("command_timeout", _DEFAULT_COMMAND_TIMEOUT)
        result = run_command(
            ["dpkg-query", "-W", "-f", "${Package}\n"], timeout=timeout
        )
        installed = set(result.lines()) if result.executed else set()
        metrics: list[Metric] = [
            gauge("packages_installed", len(installed), help_text=_HELP_INSTALLED)
        ]
        if installed:
            diff = context.baseline.diff_set("packages", installed)
            metrics.append(gauge("packages_unexpected", len(diff.added) if diff.known else 0,
                                 help_text=_HELP_UNEXPECTED))
            metrics.append(gauge("packages_removed", len(diff.removed) if diff.known else 0,
                                 help_text=_HELP_REMOVED))
        held = run_command(["apt-mark", "showhold"], timeout=timeout)
        if held.executed:
            metrics.append(gauge("packages_held", len(held.lines()), help_text=_HELP_HELD))
        return metrics

    @staticmethod
    def _updates(context: Context) -> list[Metric]:
        """Count the pending updates without ever taking a write lock."""
        timeout = context.option_float("command_timeout", _DEFAULT_COMMAND_TIMEOUT)
        result = run_command(["apt-get", "-s", "-q", "upgrade"], timeout=timeout)
        if result.executed:
            pending, security = _count_pending(result)
        else:
            fallback = run_command(["apt", "list", "--upgradable"], timeout=timeout)
            if not fallback.executed:
                context.log.warning("packages: no apt front-end available for pending updates")
                return [gauge("updates_unavailable", 1, help_text=_HELP_UPDATES_UNAVAILABLE)]
            pending, security = _count_upgradable(fallback)
        return [
            gauge("updates_unavailable", 0, help_text=_HELP_UPDATES_UNAVAILABLE),
            gauge("updates_pending", pending, help_text=_HELP_UPDATES),
            gauge("security_updates_pending", security, help_text=_HELP_SECURITY),
        ]

    @staticmethod
    def _repositories(context: Context) -> list[Metric]:
        """Hash the repository definitions and count the untrusted ones."""
        paths = [path for path in context.option_paths("sources_files") if path.is_file()]
        changed = context.baseline.diff_value("sources", _repository_digest(paths))
        untrusted = _untrusted_count(paths)
        if changed:
            context.log.warning("packages: repository definitions changed")
        if untrusted:
            context.log.warning("packages: %d repository/repositories skip signature checking",
                                untrusted)
        return [
            gauge("sources_changed", 1 if changed else 0, help_text=_HELP_SOURCES, anomaly=True),
            gauge("untrusted_repositories", untrusted, help_text=_HELP_UNTRUSTED, anomaly=True),
        ]

    @staticmethod
    def _freshness(context: Context) -> list[Metric]:
        """Date the last index refresh and the last unattended upgrade run."""
        metrics: list[Metric] = []
        stamp = file_mtime(context.option("apt_update_stamp"))
        if stamp is None:
            stamp = file_mtime(context.option("apt_lists_dir"))
        age = _age_seconds(stamp)
        if age is not None:
            metrics.append(gauge("apt_update_age_seconds", int(age), help_text=_HELP_UPDATE_AGE))
        unattended = Path(context.option("unattended_upgrades_dir"))
        if unattended.is_dir():
            unattended_age = _age_seconds(_newest_mtime(unattended))
            if unattended_age is not None:
                metrics.append(gauge("unattended_upgrades_age_seconds", int(unattended_age),
                                     help_text=_HELP_UNATTENDED_AGE))
        return metrics
