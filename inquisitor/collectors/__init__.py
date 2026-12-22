"""Built-in collectors.

Importing a collector module registers it. The import is explicit rather
than a directory scan: on a security agent, what gets loaded must be
readable from the source, not from whatever happens to sit in the folder.
"""

from __future__ import annotations

from importlib import import_module

#: Modules loaded by load_collectors(), in no particular order.
COLLECTOR_MODULES: tuple[str, ...] = (
    "accounts",
    "fail2ban",
    "fim",
    "kernel",
    "logs",
    "network",
    "packages",
    "persistence",
    "process",
)

_LOADED = False


def load_collectors() -> None:
    """Import every collector module once, populating the registry."""
    global _LOADED  # pylint: disable=global-statement
    if _LOADED:
        return
    for module in COLLECTOR_MODULES:
        import_module(f"{__name__}.{module}")
    _LOADED = True
