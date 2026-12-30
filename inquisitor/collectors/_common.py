"""Helpers shared by several collectors.

Not a collector: nothing here is registered, and load_collectors() never
imports this module directly. It holds the patterns that showed up in more
than one probe, so the rule they encode is written down once.
"""

from __future__ import annotations

from pathlib import Path
from re import compile as re_compile
from typing import Iterable, Sequence

from ..baseline import SetDiff
from ..config import parse_list
from ..metrics import Metric, gauge
from ..registry import Context
from ..util import file_mtime, file_size, is_regular_file, sha256_file

#: Above this size a file is tracked by size and mtime instead of by hash,
#: so a collector never reads a kernel image to the last byte.
DEFAULT_MAX_HASH_BYTES = 4 * 1024 * 1024

#: A sliding window, as a plain `<digits><unit>` systemd time span.
WINDOW_RE = re_compile(r"^[0-9]+(?:s|m|h|d|w)$")

#: How many offending entries a collector names in the journal per finding.
MAX_LOGGED_ENTRIES = 20

#: Groups whose membership grants administrative rights, and the section
#: the option lives in. Two probes ask the same question of it: `accounts`
#: reports who belongs to them, `process` exempts the home directories of
#: those members. One declaration, so the two can never disagree on who an
#: administrator is.
DEFAULT_SUDO_GROUPS = "sudo, admin"
ACCOUNTS_SECTION = "accounts"


def sudo_groups(context: Context) -> tuple[str, ...]:
    """Return the administrative groups, as the accounts collector sees them.

    The option is read from the [accounts] section whatever the collector
    asking, because that is where an administrator looking for "who can
    become root" expects to set it. A collector outside that section reads
    it from there rather than keeping a copy of the list, so one edit moves
    every probe that depends on it.
    """
    raw = context.config.raw(ACCOUNTS_SECTION, "sudo_groups")
    return parse_list(DEFAULT_SUDO_GROUPS if raw is None else raw)


def normalize_window(raw: str, fallback: str) -> str:
    """Return a safe systemd time span, falling back on a bad value.

    The window reaches both a command line and a label value, so anything
    that is not a plain `<digits><unit>` span is refused.
    """
    value = raw.strip().lower()
    return value if WINDOW_RE.match(value) else fallback


def count_matches(lines: Iterable[str], patterns: Sequence[str]) -> int:
    """Count the lines containing at least one of the patterns.

    Matching is a plain substring test, with no case folding: the caller
    owns the case of both sides, which keeps a pattern list readable as the
    administrator typed it.
    """
    return sum(1 for line in lines if any(pattern in line for pattern in patterns))


def diff_metrics(
    diff: SetDiff,
    unexpected_name: str,
    missing_name: str,
    *,
    help_unexpected: str = "",
    help_missing: str = "",
) -> list[Metric]:
    """Turn a baseline difference into its two standard metrics.

    Returns nothing at all while no baseline has been captured: on a first
    run every entry would look new, and an agent that cries wolf on day one
    is an agent nobody reads on day thirty.
    """
    if not diff.known:
        return []
    return [
        gauge(
            unexpected_name,
            len(diff.added),
            help_text=help_unexpected,
            anomaly=True,
        ),
        gauge(missing_name, len(diff.removed), help_text=help_missing),
    ]


def stat_entry(path: Path) -> str:
    """Describe a file by path, size and mtime, without reading it."""
    return f"{path}:{file_size(path)}:{int(file_mtime(path) or 0)}"


def hash_entry(path: Path, *, max_bytes: int = DEFAULT_MAX_HASH_BYTES) -> str:
    """Describe a file by path and content hash, size and mtime when large.

    Hashing is what catches an edit that preserves size and timestamps, but
    a boot image is tens of megabytes: above max_bytes the cheaper
    description is used rather than no description at all.
    """
    size = file_size(path)
    if size is None:
        return f"{path}:absent"
    if size > max_bytes:
        return stat_entry(path)
    digest = sha256_file(path)
    return f"{path}:{digest}" if digest else f"{path}:unreadable"


def sample(entries: Iterable[str], *, limit: int = MAX_LOGGED_ENTRIES) -> str:
    """Return a bounded, printable sample of a set of entries.

    Findings are logged, never labelled, and the journal is not the place to
    dump ten thousand paths either: the first few name the problem and the
    aggregated gauge carries the count.
    """
    return ", ".join(sorted(entries)[:limit])


def iter_files(paths: Iterable[Path]) -> list[Path]:
    """Keep the regular files of a path list, sorted and deduplicated."""
    return sorted({path for path in paths if is_regular_file(path)})
