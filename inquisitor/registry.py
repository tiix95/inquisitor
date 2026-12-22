"""Collector interface, execution context and registry.

A collector is a small, self-contained probe: it declares a name (used as
both its metric namespace and its .prom file name), the tier it belongs to,
its own option defaults, and it yields metrics. It never writes files,
never touches the baseline on disk and never formats Prometheus text.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from enum import Enum
from logging import Logger
from pathlib import Path
from typing import ClassVar, Iterable, Mapping

from .baseline import BaselineStore
from .config import Config, parse_bool, parse_list
from .metrics import Metric
from .util import expand_paths


class Tier(str, Enum):
    """How often a collector is expected to run."""

    FAST = "fast"
    SLOW = "slow"
    DAILY = "daily"


@dataclass(frozen=True, slots=True)
class Context:
    """Everything a collector is allowed to reach for.

    Options resolve against the [<collector>] configuration section first,
    then the collector's own `defaults` mapping.
    """

    collector: str
    config: Config
    baseline: BaselineStore
    defaults: Mapping[str, str]
    log: Logger

    def option(self, name: str, fallback: str = "") -> str:
        """Return a raw option value."""
        raw = self.config.raw(self.collector, name)
        if raw is None:
            raw = self.defaults.get(name)
        return fallback if raw is None else raw

    def option_list(self, name: str) -> tuple[str, ...]:
        """Return an option as a tuple of entries."""
        return parse_list(self.option(name))

    def option_paths(self, name: str) -> list[Path]:
        """Return an option as expanded paths (literals and globs)."""
        return expand_paths(self.option_list(name))

    def option_int(self, name: str, fallback: int) -> int:
        """Return an option as an integer."""
        try:
            return int(self.option(name).strip())
        except (TypeError, ValueError):
            return fallback

    def option_float(self, name: str, fallback: float) -> float:
        """Return an option as a float."""
        try:
            return float(self.option(name).strip())
        except (TypeError, ValueError):
            return fallback

    def option_bool(self, name: str, fallback: bool = True) -> bool:
        """Return an option as a boolean."""
        return parse_bool(self.option(name), fallback)


class Collector(ABC):
    """Base class for every probe."""

    #: Metric namespace and .prom file stem. Lowercase, no prefix.
    name: ClassVar[str] = ""
    #: Expected execution cadence.
    tier: ClassVar[Tier] = Tier.SLOW
    #: One-line description, surfaced by `inquisitor list`.
    description: ClassVar[str] = ""
    #: Default values for the options this collector reads.
    defaults: ClassVar[Mapping[str, str]] = {}

    @abstractmethod
    def collect(self, context: Context) -> Iterable[Metric]:
        """Yield the samples observed right now."""
        raise NotImplementedError


_REGISTRY: dict[str, type[Collector]] = {}


def register(collector: type[Collector]) -> type[Collector]:
    """Class decorator adding a collector to the registry."""
    if not collector.name:
        raise ValueError(f"{collector.__name__} must declare a name")
    if collector.name in _REGISTRY:
        raise ValueError(f"duplicate collector name: {collector.name}")
    _REGISTRY[collector.name] = collector
    return collector


def all_collectors() -> list[type[Collector]]:
    """Return every registered collector, sorted by name."""
    return [_REGISTRY[name] for name in sorted(_REGISTRY)]


def by_name(name: str) -> type[Collector] | None:
    """Return a collector by name, or None when unknown."""
    return _REGISTRY.get(name)


def by_tier(tier: Tier) -> list[type[Collector]]:
    """Return every collector belonging to a tier, sorted by name."""
    return [item for item in all_collectors() if item.tier is tier]
