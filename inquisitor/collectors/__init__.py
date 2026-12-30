"""Built-in collectors.

Importing a collector module registers it. The import is explicit rather
than a directory scan: on a security agent, what gets loaded must be
readable from the source, not from whatever happens to sit in the folder.

Two lists, because not every collector ships in the same package. The ones
in COLLECTOR_MODULES are part of the agent itself and their absence is a
broken installation. The ones in OPTIONAL_COLLECTOR_MODULES watch a service
that is not on every host and ship separately, so a missing file is the
normal state of a host that does not run that service. They are still
named here rather than discovered: the list of what may be loaded stays
readable from the source, only the presence of the file is in doubt.
"""

from __future__ import annotations

from importlib import import_module
from logging import getLogger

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

#: Modules shipped by a separate package, loaded when installed.
#: nginx: inquisitor-nginx.
OPTIONAL_COLLECTOR_MODULES: tuple[str, ...] = ("nginx",)

_LOADED = False


def load_collectors() -> None:
    """Import every collector module once, populating the registry."""
    global _LOADED  # pylint: disable=global-statement
    if _LOADED:
        return
    for module in COLLECTOR_MODULES:
        import_module(f"{__name__}.{module}")
    for module in OPTIONAL_COLLECTOR_MODULES:
        try:
            import_module(f"{__name__}.{module}")
        except ModuleNotFoundError as error:
            # Only the absence of the collector file itself is tolerated. A
            # module missing from inside it is a broken dependency and must
            # still raise, otherwise a typo in an import would silently turn
            # into "this host does not run that service".
            if error.name != f"{__name__}.{module}":
                raise
            # Debug level on purpose: a host that does not serve HTTP is the
            # expected state, not a degradation, and a warning here would be
            # noise on every run.
            getLogger("inquisitor").debug("optional collector not installed: %s", module)
    _LOADED = True
