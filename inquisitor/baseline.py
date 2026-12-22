"""Baseline storage: what this host looked like when it was trusted.

A baseline is never refreshed by a normal run. If it were, an attacker's
change would silently become the new normal at the next scrape, and every
"unexpected" gauge would fall back to zero on its own. Collectors stage
their current observations during collect(); only `inquisitor baseline`
commits them to disk.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from json import JSONDecodeError, dumps, loads
from os import chmod, replace
from pathlib import Path
from tempfile import mkstemp
from time import time
from typing import Any, Iterable

_SCHEMA_VERSION = 1


@dataclass(frozen=True, slots=True)
class SetDiff:
    """Difference between a recorded set and the current one."""

    added: tuple[str, ...]
    removed: tuple[str, ...]
    known: bool

    @property
    def changed(self) -> int:
        """Number of entries that appeared or disappeared."""
        return len(self.added) + len(self.removed)


@dataclass
class BaselineStore:
    """Per-collector baseline, read on demand and written only on commit."""

    directory: Path
    collector: str
    _recorded: dict[str, Any] | None = field(default=None, init=False, repr=False)
    _staged: dict[str, Any] = field(default_factory=dict, init=False, repr=False)

    @property
    def path(self) -> Path:
        """Path of the baseline file backing this collector."""
        return self.directory / f"{self.collector}.json"

    def _load(self) -> dict[str, Any]:
        recorded = self._recorded
        if recorded is None:
            recorded = self._read_file()
            self._recorded = recorded
        return recorded

    def _read_file(self) -> dict[str, Any]:
        try:
            raw = self.path.read_text(encoding="utf-8")
        except OSError:
            return {}
        try:
            document = loads(raw)
        except (JSONDecodeError, ValueError):
            return {}
        if not isinstance(document, dict):
            return {}
        data = document.get("data")
        return data if isinstance(data, dict) else {}

    @property
    def exists(self) -> bool:
        """True when a baseline file has been committed for this collector."""
        return self.path.is_file()

    @property
    def has_staged(self) -> bool:
        """True when the collector staged observations during this run."""
        return bool(self._staged)

    def age_seconds(self) -> float | None:
        """Seconds since the baseline was last committed, None when absent."""
        try:
            return max(0.0, time() - self.path.stat().st_mtime)
        except OSError:
            return None

    def value(self, key: str) -> Any | None:
        """Return a recorded value, or None when it was never recorded."""
        return self._load().get(key)

    def stage(self, key: str, value: Any) -> None:
        """Remember a current observation for a later commit."""
        self._staged[key] = value

    def diff_set(self, key: str, current: Iterable[str]) -> SetDiff:
        """Compare a current set of entries with the recorded one.

        The current set is staged as a side effect, so a baseline update is
        just a normal collection run followed by a commit.
        """
        current_set = {str(entry) for entry in current}
        self.stage(key, sorted(current_set))
        recorded = self.value(key)
        if not isinstance(recorded, list):
            return SetDiff(added=(), removed=(), known=False)
        recorded_set = {str(entry) for entry in recorded}
        return SetDiff(
            added=tuple(sorted(current_set - recorded_set)),
            removed=tuple(sorted(recorded_set - current_set)),
            known=True,
        )

    def diff_value(self, key: str, current: Any) -> bool | None:
        """Tell whether a scalar changed; None when never recorded."""
        self.stage(key, current)
        recorded = self.value(key)
        if recorded is None:
            return None
        return bool(recorded != current)

    def commit(self) -> Path:
        """Write the staged observations as the new baseline, atomically."""
        self.directory.mkdir(parents=True, exist_ok=True)
        document = {
            "schema": _SCHEMA_VERSION,
            "collector": self.collector,
            "captured_at": int(time()),
            "data": self._staged,
        }
        handle, temporary = mkstemp(
            dir=self.directory, prefix=f".{self.collector}.", suffix=".tmp"
        )
        temporary_path = Path(temporary)
        try:
            with open(handle, "w", encoding="utf-8") as stream:
                stream.write(dumps(document, indent=2, sort_keys=True))
                stream.write("\n")
            chmod(temporary_path, 0o600)
            replace(temporary_path, self.path)
        except Exception:
            temporary_path.unlink(missing_ok=True)
            raise
        self._recorded = dict(self._staged)
        return self.path
