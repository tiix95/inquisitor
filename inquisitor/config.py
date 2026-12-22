"""Configuration loading.

Inquisitor runs with no configuration file at all: every option has a
default, declared next to the collector that uses it. The file only exists
to override them, per host.
"""

from __future__ import annotations

from configparser import ConfigParser, Error as ConfigParserError
from dataclasses import dataclass
from pathlib import Path
from typing import Sequence

MAIN_SECTION = "main"
DEFAULT_CONFIG_FILE = Path("/etc/inquisitor/inquisitor.conf")
DEFAULT_CONFIG_DIR = Path("/etc/inquisitor/conf.d")
DEFAULT_TEXTFILE_DIR = Path("/var/lib/prometheus/node-exporter")
DEFAULT_BASELINE_DIR = Path("/var/lib/inquisitor/baseline")

_TRUE_VALUES = frozenset({"1", "yes", "true", "on", "enabled"})
_FALSE_VALUES = frozenset({"0", "no", "false", "off", "disabled"})


def parse_list(raw: str) -> tuple[str, ...]:
    """Split a comma or newline separated option into clean entries."""
    entries = (item.strip() for line in raw.splitlines() for item in line.split(","))
    return tuple(entry for entry in entries if entry)


def parse_bool(raw: str, fallback: bool) -> bool:
    """Parse a boolean option, falling back on anything unrecognised."""
    value = raw.strip().lower()
    if value in _TRUE_VALUES:
        return True
    if value in _FALSE_VALUES:
        return False
    return fallback


@dataclass(frozen=True, slots=True)
class Config:
    """Resolved configuration, backed by an INI parser."""

    parser: ConfigParser
    sources: tuple[Path, ...]

    @classmethod
    def load(cls, paths: Sequence[Path] | None = None) -> Config:
        """Load the main file then every conf.d fragment, in that order."""
        candidates = list(paths) if paths is not None else cls.default_paths()
        parser = ConfigParser(interpolation=None)
        loaded: list[Path] = []
        for candidate in candidates:
            if not candidate.is_file():
                continue
            try:
                parser.read(candidate, encoding="utf-8")
            except (OSError, ConfigParserError):
                continue
            loaded.append(candidate)
        return cls(parser=parser, sources=tuple(loaded))

    @staticmethod
    def default_paths() -> list[Path]:
        """Return the configuration files looked up by default."""
        paths = [DEFAULT_CONFIG_FILE]
        if DEFAULT_CONFIG_DIR.is_dir():
            paths.extend(sorted(DEFAULT_CONFIG_DIR.glob("*.conf")))
        return paths

    def raw(self, section: str, option: str) -> str | None:
        """Return an option as written in the configuration, if present."""
        if not self.parser.has_option(section, option):
            return None
        return self.parser.get(section, option)

    @property
    def textfile_dir(self) -> Path:
        """Directory where node_exporter reads .prom files."""
        raw = self.raw(MAIN_SECTION, "textfile_dir")
        return Path(raw.strip()) if raw and raw.strip() else DEFAULT_TEXTFILE_DIR

    @property
    def baseline_dir(self) -> Path:
        """Directory holding the per-collector baselines."""
        raw = self.raw(MAIN_SECTION, "baseline_dir")
        return Path(raw.strip()) if raw and raw.strip() else DEFAULT_BASELINE_DIR

    @property
    def disabled_collectors(self) -> frozenset[str]:
        """Collectors switched off on this host."""
        raw = self.raw(MAIN_SECTION, "disabled_collectors") or ""
        return frozenset(parse_list(raw))

    def is_enabled(self, collector: str) -> bool:
        """Tell whether a collector should run on this host."""
        if collector in self.disabled_collectors:
            return False
        raw = self.raw(collector, "enabled")
        return parse_bool(raw, True) if raw is not None else True
