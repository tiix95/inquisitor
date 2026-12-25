"""Filesystem, /proc and subprocess helpers shared by every collector.

Collectors run on a host that may be under attack: every helper here is
total, it returns None or an empty result instead of raising, so one
unreadable file never takes a whole collector down.
"""

from __future__ import annotations

from dataclasses import dataclass
from fnmatch import fnmatch
from hashlib import sha256
from io import SEEK_END, SEEK_SET
from os import stat
from pathlib import Path
from stat import S_ISDIR, S_ISREG
from subprocess import PIPE, TimeoutExpired, run
from typing import Iterator, Mapping, Sequence

PROC = Path("/proc")
_READ_CHUNK = 1024 * 1024
_DEFAULT_TIMEOUT = 30.0

#: Multipliers accepted in a `journalctl --since` style window.
_WINDOW_UNITS: Mapping[str, int] = {
    "s": 1,
    "m": 60,
    "h": 3600,
    "d": 86400,
    "w": 604800,
}


def window_seconds(window: str, fallback: int = 3600) -> int:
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


def read_text(path: Path | str, *, limit: int = _READ_CHUNK) -> str | None:
    """Read a text file, returning None when it cannot be read.

    /proc files report a size of zero, so a plain read is used and capped
    at `limit` to stay bounded on pseudo-files that never end.
    """
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as stream:
            return stream.read(limit)
    except OSError:
        return None


def read_lines(path: Path | str) -> list[str]:
    """Read a text file as a list of stripped, non-empty lines."""
    content = read_text(path)
    if content is None:
        return []
    return [line.strip() for line in content.splitlines() if line.strip()]


def sha256_file(path: Path | str) -> str | None:
    """Return the hex SHA-256 of a file, or None when it cannot be read."""
    digest = sha256()
    try:
        with open(path, "rb") as stream:
            while chunk := stream.read(_READ_CHUNK):
                digest.update(chunk)
    except OSError:
        return None
    return digest.hexdigest()


def sha256_text(text: str) -> str:
    """Return the hex SHA-256 of a string."""
    return sha256(text.encode("utf-8", errors="replace")).hexdigest()


def file_exists(path: Path | str) -> bool:
    """Tell whether a path exists, symlinks not followed."""
    try:
        Path(path).lstat()
    except OSError:
        return False
    return True


def is_regular_file(path: Path | str) -> bool:
    """Tell whether a path is a regular file.

    Path.is_file() must not be used on a HIDS: pathlib only swallows ENOENT,
    ENOTDIR, ELOOP and EINVAL, so it raises PermissionError on a path under a
    directory the agent cannot traverse. Watching /root and /home means
    hitting exactly that case.
    """
    try:
        return S_ISREG(stat(path).st_mode)
    except (OSError, ValueError):
        return False


def is_directory(path: Path | str) -> bool:
    """Tell whether a path is a directory, EACCES included, see above."""
    try:
        return S_ISDIR(stat(path).st_mode)
    except (OSError, ValueError):
        return False


def file_inode(path: Path | str) -> int | None:
    """Return the inode of a path, or None when it cannot be stat'ed.

    A log file whose size drops with an unchanged inode was truncated; a new
    inode means it was rotated, which is routine.
    """
    try:
        return Path(path).lstat().st_ino
    except OSError:
        return None


def read_tail(path: Path | str, *, limit: int = _READ_CHUNK) -> str | None:
    """Read the last `limit` bytes of a file, returning None on failure.

    read_text() caps at the head of the file, which is the wrong end of a
    log: recent events are at the tail. A partial first line is dropped so
    the caller never parses half a record.
    """
    try:
        with open(path, "rb") as stream:
            try:
                stream.seek(0, SEEK_END)
                size = stream.tell()
                stream.seek(max(0, size - limit), SEEK_SET)
            except OSError:
                # Pseudo-files are not seekable: fall back to a head read.
                return read_text(path, limit=limit)
            raw = stream.read(limit)
    except OSError:
        return None
    text = raw.decode("utf-8", errors="replace")
    if len(raw) == limit and "\n" in text:
        text = text.split("\n", 1)[1]
    return text


def file_mtime(path: Path | str) -> float | None:
    """Return the mtime of a path, or None when it cannot be stat'ed."""
    try:
        return Path(path).lstat().st_mtime
    except OSError:
        return None


def file_size(path: Path | str) -> int | None:
    """Return the size of a path, or None when it cannot be stat'ed."""
    try:
        return Path(path).lstat().st_size
    except OSError:
        return None


@dataclass(frozen=True, slots=True)
class CommandResult:
    """Outcome of an external command."""

    returncode: int
    stdout: str
    stderr: str
    executed: bool

    @property
    def ok(self) -> bool:
        """True when the command ran and exited successfully."""
        return self.executed and self.returncode == 0

    def lines(self) -> list[str]:
        """Standard output as stripped, non-empty lines."""
        return [line.strip() for line in self.stdout.splitlines() if line.strip()]


def run_command(
    args: Sequence[str], *, timeout: float = _DEFAULT_TIMEOUT
) -> CommandResult:
    """Run a command without a shell and capture its output.

    A missing binary or a timeout yields executed=False rather than an
    exception, which the caller turns into a "collector degraded" metric.
    """
    try:
        completed = run(
            list(args),
            stdout=PIPE,
            stderr=PIPE,
            timeout=timeout,
            check=False,
            text=True,
            encoding="utf-8",
            errors="replace",
            shell=False,
        )
    except (OSError, TimeoutExpired, ValueError) as error:
        return CommandResult(returncode=-1, stdout="", stderr=str(error), executed=False)
    return CommandResult(
        returncode=completed.returncode,
        stdout=completed.stdout or "",
        stderr=completed.stderr or "",
        executed=True,
    )


def iter_pids() -> Iterator[int]:
    """Yield the PIDs currently present in /proc."""
    try:
        entries = list(PROC.iterdir())
    except OSError:
        return
    for entry in entries:
        if entry.name.isdigit():
            yield int(entry.name)


def proc_file(pid: int, *parts: str) -> Path:
    """Build a path inside a process directory in /proc."""
    return PROC.joinpath(str(pid), *parts)


def matches_any(value: str, patterns: Sequence[str]) -> bool:
    """Tell whether a value matches one of the shell style patterns.

    Matching is fnmatch, so `*` also crosses a path separator: the pattern
    /var/tmp/ansible-tmp-*/* matches any depth under the directory, not just
    its immediate children. Patterns are therefore wider than they look,
    which is a reason to keep each one as narrow as the host allows: an
    exemption is also a name an attacker can choose for himself.
    """
    return any(pattern and fnmatch(value, pattern) for pattern in patterns)


def expand_paths(patterns: Sequence[str]) -> list[Path]:
    """Expand a list of literal paths and glob patterns into sorted paths.

    A pattern matching nothing simply contributes nothing; a literal path
    is kept even when absent, so its disappearance stays observable.
    """
    found: set[Path] = set()
    for pattern in patterns:
        if any(char in pattern for char in "*?["):
            root = Path(pattern)
            anchor = Path(root.anchor) if root.is_absolute() else Path(".")
            relative = str(root.relative_to(anchor)) if root.is_absolute() else pattern
            try:
                found.update(anchor.glob(relative))
            except (OSError, ValueError, IndexError):
                continue
        else:
            found.add(Path(pattern))
    return sorted(found)
