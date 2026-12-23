"""Network exposure collector: listening sockets, links, firewall, routing.

What this collector watches is the host's reachable surface and the path
packets take to leave it. Kernel tunables (ip_forward, rp_filter...) belong
to the `kernel` collector and configuration file hashes to `fim`; the only
state read here that is not a socket or a link is the nftables ruleset,
which lives in the kernel and not in a file.

Options, declared in the [network] configuration section:

- `allowed_listen_ports` (default empty): comma separated list of the
  endpoints this host is expected to listen on, written `proto/port`
  (`tcp/22`), `proto/low-high` (`tcp/5900-5999`, the VNC consoles of a
  hypervisor), or without a protocol to cover every protocol. When set, it
  is what `listen_unexpected` and `listen_missing` are computed against;
  when empty, the committed baseline is used instead. A single port is
  allowed and expected, so it feeds `listen_missing` while it is not
  listening; a range only allows, since nothing says a host should listen
  on every port it covers. An entry that is neither a port nor a range is
  dropped with a warning naming it, rather than becoming an endpoint
  nothing can ever match.
- `command_timeout` (default 5): seconds allowed to `ss` and `nft`. This
  collector runs every minute with a sub-second budget, so it must not
  inherit the generous default timeout of `run_command`.
- `dynamic_interfaces` (default empty): glob patterns matching interface
  names the host creates and destroys on its own, the tap of a virtual
  machine (`vnet*`) or of a container being the usual case. Such a name
  carries no meaning across reboots, so a matching interface stays out of
  the baseline comparison, and its promiscuous flag, which a bridged tap
  always carries, is counted in `promiscuous_dynamic` instead of
  `promiscuous_interfaces`. Nothing is hidden: `interfaces_dynamic` and
  `promiscuous_dynamic` keep the exempted count visible, and the names go
  to the journal at info level. Keep each pattern as narrow as the host
  allows, because an exempted name is also a name an attacker can pick.
"""

from __future__ import annotations

from dataclasses import dataclass
from ipaddress import ip_address
from json import JSONDecodeError, dumps, loads
from pathlib import Path
from typing import Any, ClassVar, Iterable, Iterator, Mapping, Sequence

from ..metrics import Metric, gauge
from ..registry import Collector, Context, Tier, register
from ..util import matches_any, read_lines, run_command, sha256_text
from ._common import diff_metrics

_SYS_NET = Path("/sys/class/net")
_PROC_ROUTE = Path("/proc/net/route")
_PROC_ARP = Path("/proc/net/arp")

#: /proc/net/<proto> files to parse when `ss` is unavailable, with the
#: socket state that means "waiting for traffic". TCP listeners sit in
#: 0A (TCP_LISTEN); an unconnected UDP socket is reported as 07, there
#: being no listen state for datagrams.
_PROC_SOCKETS: tuple[tuple[str, Path, str], ...] = (
    ("tcp", Path("/proc/net/tcp"), "0A"),
    ("tcp", Path("/proc/net/tcp6"), "0A"),
    ("udp", Path("/proc/net/udp"), "07"),
    ("udp", Path("/proc/net/udp6"), "07"),
)

#: TCP files scanned for established connections, with the ESTABLISHED state.
_PROC_ESTABLISHED: tuple[Path, ...] = (
    Path("/proc/net/tcp"),
    Path("/proc/net/tcp6"),
)
_STATE_ESTABLISHED = "01"

#: Protocols reported by the `proto` label, in a fixed order.
_PROTOCOLS: tuple[str, ...] = ("tcp", "udp")

#: Addresses that mean "every local address", as spelled by ss.
_WILDCARD_ADDRESSES = frozenset({"0.0.0.0", "::", "*", "[::]", ""})

#: IFF_PROMISC in /sys/class/net/<iface>/flags.
_IFF_PROMISC = 0x100

#: RTF_GATEWAY in /proc/net/route.
_RTF_GATEWAY = 0x0002

_HELP_TOOL = "1 when an external tool this collector relies on is missing or refused"
_HELP_LISTEN = "Distinct endpoints in a listening state"
_HELP_WILDCARD = "Listening endpoints bound to every local address"
_HELP_LISTEN_UNEXPECTED = "Listening endpoints that are neither allowed nor in the baseline"
_HELP_LISTEN_MISSING = "Expected listening endpoints that are not listening any more"
_HELP_ESTABLISHED = "Established TCP connections"
_HELP_ESTABLISHED_PUBLIC = "Established TCP connections whose peer is a public address"
_HELP_PROMISC = "Network interfaces in promiscuous mode"
_HELP_PROMISC_DYNAMIC = (
    "Interfaces in promiscuous mode whose name matches dynamic_interfaces"
)
_HELP_INTERFACES = "Network interfaces present on the host"
_HELP_INTERFACES_DYNAMIC = "Interfaces whose name matches dynamic_interfaces"
_HELP_INTERFACES_UNEXPECTED = "Network interfaces absent from the baseline"
_HELP_INTERFACES_MISSING = "Baseline network interfaces that have disappeared"
_HELP_FIREWALL_RULES = "Rules in the nftables ruleset"
_HELP_FIREWALL_ACCEPT = "Filter chains hooked on input whose policy is accept"
_HELP_FIREWALL_CHANGED = "1 when the nftables ruleset differs from the baseline"
_HELP_FIREWALL_SET_ELEMENTS = "Entries in nftables sets filled at runtime, fail2ban bans included"
_HELP_ARP = "Entries in the kernel ARP table"
_HELP_GATEWAY_MAC = "1 when the default gateway MAC differs from the baseline"
_HELP_ROUTE_PRESENT = "1 when the host has a default route"
_HELP_ROUTE_CHANGED = "1 when the default route differs from the baseline"


@dataclass(frozen=True, slots=True)
class _Endpoint:
    """A single listening endpoint."""

    proto: str
    address: str
    port: str

    @property
    def key(self) -> str:
        """Baseline identity of the endpoint, protocol and port only."""
        return f"{self.proto}/{self.port}"

    @property
    def wildcard(self) -> bool:
        """True when the endpoint is bound to every local address."""
        return self.address in _WILDCARD_ADDRESSES


def _hex_to_ip(raw: str) -> str | None:
    """Convert a /proc/net address word into a textual IP address.

    /proc stores addresses as 32-bit words in host byte order, so every
    group of four bytes has to be reversed before being read as an address.
    """
    try:
        if len(raw) == 8:
            packed = bytes.fromhex(raw)[::-1]
        elif len(raw) == 32:
            packed = b"".join(
                bytes.fromhex(raw[index : index + 8])[::-1] for index in range(0, 32, 8)
            )
        else:
            return None
        return str(ip_address(packed))
    except ValueError:
        return None


def _is_public(address: str) -> bool:
    """Tell whether an address is routable outside the local site."""
    try:
        parsed = ip_address(address)
    except ValueError:
        return False
    return not (
        parsed.is_private
        or parsed.is_loopback
        or parsed.is_link_local
        or parsed.is_unspecified
        or parsed.is_multicast
        or parsed.is_reserved
    )


@dataclass(frozen=True, slots=True)
class _PortRule:
    """One parsed entry of `allowed_listen_ports`."""

    raw: str
    proto: str | None
    low: int
    high: int

    @property
    def expects(self) -> bool:
        """True when the rule names a single port, which is then expected.

        A rule spanning several ports allows them without expecting any of
        them: nothing says a host running three virtual machines should
        listen on all of 5900-5999, so a range never feeds `listen_missing`.
        """
        return self.low == self.high

    def covers(self, proto: str, port: int) -> bool:
        """Tell whether an observed endpoint falls under this rule."""
        if self.proto is not None and self.proto != proto:
            return False
        return self.low <= port <= self.high


def _parse_port_rule(entry: str) -> _PortRule | None:
    """Parse one allowed endpoint, None when it is not a port or a range.

    Four shapes are accepted: `port`, `proto/port`, `low-high` and
    `proto/low-high`. Without a protocol the rule covers every protocol.
    """
    proto, _, spec = entry.rpartition("/")
    low_text, dash, high_text = spec.partition("-")
    if not dash:
        high_text = low_text
    try:
        low = int(low_text, 10)
        high = int(high_text, 10)
    except ValueError:
        return None
    if not 0 < low <= high <= 65535:
        return None
    return _PortRule(raw=entry, proto=proto or None, low=low, high=high)


def _parse_port_rules(entries: Sequence[str]) -> tuple[list[_PortRule], list[str]]:
    """Split the option into usable rules and entries to complain about.

    An unparsable entry is dropped rather than silently turned into an
    endpoint nothing can ever match. When none of them parses, the caller
    is left with no rule at all and falls back on the baseline: a mistyped
    option must not make every listening socket unexpected.
    """
    rules: list[_PortRule] = []
    invalid: list[str] = []
    for entry in entries:
        rule = _parse_port_rule(entry)
        if rule is None:
            invalid.append(entry)
        else:
            rules.append(rule)
    return rules, invalid


def _confront_allowed(
    keys: Iterable[str], rules: Sequence[_PortRule]
) -> tuple[set[str], set[str]]:
    """Compare observed `proto/port` keys with the allowed endpoints.

    Returns what is listening without being allowed, and what is expected
    without listening.
    """
    observed: list[tuple[str, str, int]] = []
    unexpected: set[str] = set()
    for key in set(keys):
        proto, _, port_text = key.partition("/")
        try:
            port = int(port_text, 10)
        except ValueError:
            unexpected.add(key)
            continue
        observed.append((key, proto, port))

    for key, proto, port in observed:
        if not any(rule.covers(proto, port) for rule in rules):
            unexpected.add(key)
    missing = {
        rule.raw
        for rule in rules
        if rule.expects
        and not any(rule.covers(proto, port) for _, proto, port in observed)
    }
    return unexpected, missing


@register
class NetworkCollector(Collector):
    """Listening sockets, interface inventory, firewall and routing state."""

    name = "network"
    tier = Tier.FAST
    description = "Listening sockets, firewall and link state"
    defaults: ClassVar[Mapping[str, str]] = {
        "allowed_listen_ports": "",
        "command_timeout": "5",
        "dynamic_interfaces": "",
    }

    def collect(self, context: Context) -> Iterator[Metric]:
        """Yield the current network exposure of the host."""
        timeout = float(context.option_int("command_timeout", 5))
        yield from self._listening(context, timeout)
        yield from self._established(context)
        yield from self._interfaces(context)
        yield from self._firewall(context, timeout)
        yield from self._routing(context)

    def _listening(self, context: Context, timeout: float) -> Iterator[Metric]:
        """Report listening endpoints and confront them with expectations."""
        endpoints = self._endpoints_from_ss(timeout)
        missing_tool = endpoints is None
        if endpoints is None:
            endpoints = self._endpoints_from_proc()
        yield gauge(
            "tool_unavailable",
            1 if missing_tool else 0,
            labels={"tool": "ss"},
            help_text=_HELP_TOOL,
        )
        for proto in _PROTOCOLS:
            count = sum(1 for endpoint in endpoints if endpoint.proto == proto)
            yield gauge("listen_sockets", count, labels={"proto": proto}, help_text=_HELP_LISTEN)
        yield gauge(
            "listen_wildcard",
            sum(1 for endpoint in endpoints if endpoint.wildcard),
            help_text=_HELP_WILDCARD,
        )
        keys = {endpoint.key for endpoint in endpoints}
        diff = context.baseline.diff_set("listen", keys)
        rules, invalid = _parse_port_rules(context.option_list("allowed_listen_ports"))
        if invalid:
            context.log.warning(
                "allowed_listen_ports entries ignored, neither a port nor a range: %s",
                invalid,
            )
        if rules:
            unexpected, absent = _confront_allowed(keys, rules)
            if unexpected:
                context.log.warning("unexpected listening endpoints: %s", sorted(unexpected))
            if absent:
                context.log.warning("expected endpoints not listening: %s", sorted(absent))
            yield gauge(
                "listen_unexpected",
                len(unexpected),
                help_text=_HELP_LISTEN_UNEXPECTED,
                anomaly=True,
            )
            yield gauge("listen_missing", len(absent), help_text=_HELP_LISTEN_MISSING)
            return
        if diff.added:
            context.log.warning("listening endpoints not in baseline: %s", list(diff.added))
        if diff.removed:
            context.log.warning("baseline endpoints gone: %s", list(diff.removed))
        yield from diff_metrics(
            diff,
            "listen_unexpected",
            "listen_missing",
            help_unexpected=_HELP_LISTEN_UNEXPECTED,
            help_missing=_HELP_LISTEN_MISSING,
        )

    @staticmethod
    def _endpoints_from_ss(timeout: float) -> set[_Endpoint] | None:
        """Parse `ss -H -lntup`, returning None when ss cannot be used."""
        result = run_command(["ss", "-H", "-lntup"], timeout=timeout)
        if not result.ok:
            return None
        endpoints: set[_Endpoint] = set()
        for line in result.lines():
            fields = line.split()
            if len(fields) < 5:
                continue
            proto = fields[0].lower()
            if proto not in _PROTOCOLS:
                continue
            local = fields[4]
            if ":" not in local:
                continue
            address, _, port = local.rpartition(":")
            address = address.strip("[]")
            if "%" in address:
                address = address.split("%", 1)[0]
            endpoints.add(_Endpoint(proto=proto, address=address, port=port))
        return endpoints

    @staticmethod
    def _endpoints_from_proc() -> set[_Endpoint]:
        """Parse the /proc/net socket tables as a fallback for ss."""
        endpoints: set[_Endpoint] = set()
        for proto, path, state in _PROC_SOCKETS:
            for line in read_lines(path)[1:]:
                fields = line.split()
                if len(fields) < 4 or fields[3].upper() != state:
                    continue
                raw_address, _, raw_port = fields[1].partition(":")
                address = _hex_to_ip(raw_address)
                if address is None:
                    continue
                try:
                    port = str(int(raw_port, 16))
                except ValueError:
                    continue
                endpoints.add(_Endpoint(proto=proto, address=address, port=port))
        return endpoints

    @staticmethod
    def _established(context: Context) -> Iterator[Metric]:
        """Report established TCP connections and how many face the outside."""
        total = 0
        public = 0
        for path in _PROC_ESTABLISHED:
            for line in read_lines(path)[1:]:
                fields = line.split()
                if len(fields) < 4 or fields[3].upper() != _STATE_ESTABLISHED:
                    continue
                total += 1
                peer = _hex_to_ip(fields[2].partition(":")[0])
                if peer is not None and _is_public(peer):
                    public += 1
        if public:
            context.log.info("established connections with a public peer: %d", public)
        yield gauge("established_total", total, help_text=_HELP_ESTABLISHED)
        yield gauge("established_public", public, help_text=_HELP_ESTABLISHED_PUBLIC)

    @staticmethod
    def _interfaces(context: Context) -> Iterator[Metric]:
        """Report the interface inventory and any interface in promiscuous mode."""
        patterns = context.option_list("dynamic_interfaces")
        try:
            entries = sorted(item.name for item in _SYS_NET.iterdir())
        except OSError:
            entries = []
        dynamic = frozenset(name for name in entries if matches_any(name, patterns))
        promiscuous: list[str] = []
        promiscuous_dynamic: list[str] = []
        for name in entries:
            raw = read_lines(_SYS_NET / name / "flags")
            if not raw:
                continue
            try:
                flags = int(raw[0], 16)
            except ValueError:
                continue
            if not flags & _IFF_PROMISC:
                continue
            if name in dynamic:
                promiscuous_dynamic.append(name)
            else:
                promiscuous.append(name)
        if promiscuous:
            context.log.warning("interfaces in promiscuous mode: %s", promiscuous)
        if promiscuous_dynamic:
            context.log.info(
                "dynamic interfaces in promiscuous mode: %s", promiscuous_dynamic
            )
        yield gauge("interfaces_total", len(entries), help_text=_HELP_INTERFACES)
        yield gauge(
            "interfaces_dynamic", len(dynamic), help_text=_HELP_INTERFACES_DYNAMIC
        )
        yield gauge(
            "promiscuous_interfaces", len(promiscuous), help_text=_HELP_PROMISC, anomaly=True
        )
        yield gauge(
            "promiscuous_dynamic",
            len(promiscuous_dynamic),
            help_text=_HELP_PROMISC_DYNAMIC,
        )
        diff = context.baseline.diff_set(
            "interfaces", [name for name in entries if name not in dynamic]
        )
        if diff.added:
            context.log.warning("interfaces not in baseline: %s", list(diff.added))
        if diff.removed:
            context.log.warning("baseline interfaces gone: %s", list(diff.removed))
        yield from diff_metrics(
            diff,
            "interfaces_unexpected",
            "interfaces_missing",
            help_unexpected=_HELP_INTERFACES_UNEXPECTED,
            help_missing=_HELP_INTERFACES_MISSING,
        )

    def _firewall(self, context: Context, timeout: float) -> Iterator[Metric]:
        """Report the nftables ruleset shape and whether it changed."""
        result = run_command(["nft", "-j", "list", "ruleset"], timeout=timeout)
        if not result.ok:
            yield gauge(
                "tool_unavailable", 1, labels={"tool": "nft"}, help_text=_HELP_TOOL
            )
            return
        yield gauge("tool_unavailable", 0, labels={"tool": "nft"}, help_text=_HELP_TOOL)
        objects = self._ruleset_objects(result.stdout)
        rules = sum(1 for item in objects if "rule" in item)
        accept = sum(1 for item in objects if self._is_open_input_chain(item))
        yield gauge("firewall_rules", rules, help_text=_HELP_FIREWALL_RULES)
        yield gauge("firewall_input_policy_accept", accept, help_text=_HELP_FIREWALL_ACCEPT)
        yield gauge(
            "firewall_set_elements",
            self._dynamic_elements(objects),
            help_text=_HELP_FIREWALL_SET_ELEMENTS,
        )
        digest = sha256_text(self._ruleset_fingerprint(objects, result.stdout))
        changed = context.baseline.diff_value("firewall_ruleset", digest)
        if changed is None:
            return
        if changed:
            context.log.warning("nftables ruleset differs from the baseline")
        yield gauge(
            "firewall_ruleset_changed",
            1 if changed else 0,
            help_text=_HELP_FIREWALL_CHANGED,
            anomaly=True,
        )

    @staticmethod
    def _ruleset_objects(payload: str) -> list[dict[str, Any]]:
        """Return the nftables JSON objects, or an empty list on bad output."""
        try:
            document = loads(payload)
        except (JSONDecodeError, ValueError):
            return []
        if not isinstance(document, dict):
            return []
        items = document.get("nftables")
        if not isinstance(items, list):
            return []
        return [item for item in items if isinstance(item, dict)]

    @classmethod
    def _ruleset_fingerprint(cls, objects: Sequence[dict[str, Any]], payload: str) -> str:
        """Build the text whose hash identifies the ruleset.

        The `metainfo` object carries the nft version, which changes when
        the package is upgraded without a single rule moving; tracking it
        here would raise an alert that belongs to the `packages` collector.
        Everything else is normalised by `_normalise` first, so the hash
        answers "did the filtering change" and not "did a packet arrive".
        """
        if not objects:
            return payload
        kept = [cls._normalise(item) for item in objects if "metainfo" not in item]
        try:
            return dumps(kept, sort_keys=True)
        except (TypeError, ValueError):
            return payload

    @classmethod
    def _normalise(cls, value: Any) -> Any:
        """Remove from the nft JSON the values that move on their own.

        Three kinds of noise would otherwise be hashed as if they were
        rules. Counters and quotas advance with traffic. Rule and set
        handles are renumbered by any `nft -f` reload, which replaces an
        identical ruleset with identical rules under new handles. Entries
        of a runtime set are bans and timed allowances, fail2ban's above
        all: one ban after the baseline would pin firewall_ruleset_changed
        to 1 until the next baseline, which is indistinguishable from
        having no check at all. The structure stays hashed, so an added
        rule, a changed policy or a new static set is still caught.
        """
        if isinstance(value, dict):
            normalised: dict[str, Any] = {}
            for key, item in value.items():
                if key == "handle":
                    continue
                normalised[key] = cls._normalise(cls._stabilise(key, item))
            return normalised
        if isinstance(value, list):
            return [cls._normalise(entry) for entry in value]
        return value

    @classmethod
    def _stabilise(cls, key: str, item: Any) -> Any:
        """Blank the volatile members of a counter, a quota or a runtime set."""
        if not isinstance(item, dict):
            return item
        if key == "counter":
            return {name: 0 if name in ("packets", "bytes") else value
                    for name, value in item.items()}
        if key == "quota":
            return {name: 0 if name == "used" else value for name, value in item.items()}
        if key == "set" and cls._is_runtime_set(item):
            return {name: value for name, value in item.items() if name != "elem"}
        return item

    @staticmethod
    def _is_runtime_set(body: Mapping[str, Any]) -> bool:
        """Tell a set filled by a daemon from one written by the administrator.

        A dynamic or timeout flagged set is the shape fail2ban, sshguard and
        nft's own `add element` workflows use. A plain set, an allowlist of
        management addresses for instance, is part of the policy: its
        entries stay in the hash, because removing one is a policy change.
        """
        flags = body.get("flags")
        if isinstance(flags, list) and any(
            flag in ("dynamic", "timeout") for flag in flags
        ):
            return True
        return "timeout" in body

    @classmethod
    def _dynamic_elements(cls, objects: Sequence[dict[str, Any]]) -> int:
        """Count the entries of every runtime set, bans included.

        Exposed without an anomaly flag on purpose: a ban is fail2ban doing
        its job, not an incident. It stays visible so a sudden surge, or a
        count that drops to zero because the daemon was silenced, can be
        alerted on by rate of change rather than by presence.
        """
        total = 0
        for item in objects:
            body = item.get("set")
            if not isinstance(body, dict) or not cls._is_runtime_set(body):
                continue
            elements = body.get("elem")
            if isinstance(elements, list):
                total += len(elements)
        return total

    @staticmethod
    def _is_open_input_chain(item: Mapping[str, Any]) -> bool:
        """Tell whether an nftables object is a filter input chain set to accept."""
        chain = item.get("chain")
        if not isinstance(chain, dict):
            return False
        return (
            chain.get("type") == "filter"
            and chain.get("hook") == "input"
            and chain.get("policy") == "accept"
        )

    def _routing(self, context: Context) -> Iterator[Metric]:
        """Report the ARP table, the default route and the gateway MAC."""
        neighbours = self._arp_table()
        yield gauge("arp_entries", len(neighbours), help_text=_HELP_ARP)
        route = self._default_route()
        yield gauge(
            "default_route_present", 0 if route is None else 1, help_text=_HELP_ROUTE_PRESENT
        )
        if route is None:
            context.log.warning("no default route found in %s", _PROC_ROUTE)
            return
        interface, gateway = route
        changed = context.baseline.diff_value("default_route", f"{interface} via {gateway}")
        if changed is not None:
            if changed:
                context.log.warning("default route is now %s via %s", interface, gateway)
            yield gauge(
                "default_route_changed",
                1 if changed else 0,
                help_text=_HELP_ROUTE_CHANGED,
                anomaly=True,
            )
        mac = neighbours.get(gateway)
        if mac is None:
            return
        moved = context.baseline.diff_value("gateway_mac", mac)
        if moved is None:
            return
        if moved:
            context.log.warning("default gateway %s now answers from MAC %s", gateway, mac)
        yield gauge(
            "gateway_mac_changed", 1 if moved else 0, help_text=_HELP_GATEWAY_MAC, anomaly=True
        )

    @staticmethod
    def _arp_table() -> dict[str, str]:
        """Return the ARP table as an address to MAC mapping."""
        table: dict[str, str] = {}
        for line in read_lines(_PROC_ARP)[1:]:
            fields = line.split()
            if len(fields) < 4:
                continue
            table[fields[0]] = fields[3].lower()
        return table

    @staticmethod
    def _default_route() -> tuple[str, str] | None:
        """Return the interface and gateway of the default route, if any."""
        for line in read_lines(_PROC_ROUTE)[1:]:
            fields = line.split()
            if len(fields) < 4 or fields[1] != "00000000":
                continue
            try:
                flags = int(fields[3], 16)
            except ValueError:
                continue
            if not flags & _RTF_GATEWAY:
                continue
            gateway = _hex_to_ip(fields[2])
            if gateway is None:
                continue
            return fields[0], gateway
        return None
