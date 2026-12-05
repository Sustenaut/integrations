"""net.exit: an egress for a checker's requests, through the exit node a project
has attached, so that a request leaves from that node's address and not the
runner's. A link that a host refuses to a datacenter's address is tried as a
reader at home would try it.

    from integrations.clients.exit import Exits, ExitUnavailable
    from integrations.clients.links import Links

    try:
        egress = Exits(caller).egress("home-node")
    except ExitUnavailable as e:
        ...  # say the links were not checked, and why: e.reason
    links = Links(caller, egress=egress)

The node is whatever the project has attached: which one is the project's own
(private) configuration, never this code's. The tailnet is joined, and tailscaled
started in userspace networking with its outbound HTTP proxy, where the egress is
used (a CI job's step); `egress()` only asks the local tailscaled (`tailscale
status --json`, a local operation, never recorded) whether that node is online,
offers an exit and is the one in use, and says where its proxy listens. A request
made with the egress (`Request.proxy`) goes through that proxy, and so through the
node.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from ..calls import Caller, Check, Unavailable

PLUGIN = "net.exit"
# Where tailscaled's --outbound-http-proxy-listen listens, unless told otherwise.
PROXY = "http://127.0.0.1:1055"


@dataclass(frozen=True)
class Egress:
    """Where a request leaves from: `node`, through the HTTP proxy at `proxy`."""

    node: str
    proxy: str


class ExitUnavailable(Exception):
    """The node can't be used now: `reason` says why, for a result that says what
    was not checked."""

    def __init__(self, node: str, reason: str):
        super().__init__(f"exit {node}: {reason}")
        self.node, self.reason = node, reason


def _names(peer: dict) -> set[str]:
    dns = _dns(peer)
    return {n for n in (peer.get("HostName"), dns, dns.split(".")[0]) if n}


def _dns(peer: dict) -> str:
    return (peer.get("DNSName") or "").rstrip(".")


def _peer(node: str, peers: list[dict]) -> dict:
    """The one peer `node` names. Its tailnet name (MagicDNS, unique in the tailnet)
    is taken over a HostName, which two devices may share; a name that is still more
    than one peer's is refused, naming them, rather than one of them guessed."""
    named = [p for p in peers if node in _names(p)]
    if len(named) > 1:
        named = [p for p in named if node in (_dns(p), _dns(p).split(".")[0])] or named
    if not named:
        raise ExitUnavailable(node, "not on the tailnet")
    if len(named) > 1:
        which = ", ".join(sorted(_dns(p) or p.get("HostName") or "?" for p in named))
        raise ExitUnavailable(node, f"names {len(named)} devices ({which}): name it by its tailnet name")
    return named[0]


class Exits:
    def __init__(self, caller: Caller, *, proxy: str = PROXY):
        self.caller, self.proxy = caller, proxy

    def _status(self, node: str) -> dict:
        try:
            result = self.caller.run(PLUGIN, "status", ["tailscale", "status", "--json"])
        except Unavailable as e:
            raise ExitUnavailable(node, f"tailscale: {e.detail}") from None
        if not result.ok:
            said = result.error_text().strip().splitlines()
            raise ExitUnavailable(node, f"tailscale status: exit {result.exit}" + (f": {said[0]}" if said else ""))
        try:
            status = result.json() or {}
        except ValueError:
            raise ExitUnavailable(node, "tailscale status: not JSON") from None
        if status.get("BackendState") != "Running":
            raise ExitUnavailable(node, f"this machine is not on the tailnet ({status.get('BackendState') or 'no state'})")
        return status

    def egress(self, node: str) -> Egress:
        """The egress through `node`. Raises `ExitUnavailable` when tailscale is not
        here or not running, or the node is not on the tailnet, is offline, offers no
        exit, or is not the exit this machine uses."""
        peer = _peer(node, list((self._status(node).get("Peer") or {}).values()))
        if not peer.get("Online"):
            raise ExitUnavailable(node, "offline")
        if not peer.get("ExitNodeOption"):
            raise ExitUnavailable(node, "offers no exit node")
        if not peer.get("ExitNode"):
            raise ExitUnavailable(node, "not the exit node this machine uses")
        return Egress(node, self.proxy)

    def check(self) -> Check:
        """Whether tailscale is here and on the tailnet; which node is a project's to say."""
        try:
            self._status("")
        except ExitUnavailable as e:
            return Check(PLUGIN, False, e.reason)
        return Check(PLUGIN, True)


@dataclass
class FakeExit:
    """A stand-in for a program's tests: `nodes` maps a node to None when it can be
    used, or to the reason it can't; a node not in it is not on the tailnet."""

    nodes: dict[str, str | None] = field(default_factory=dict)
    proxy: str = PROXY
    asked: list[str] = field(default_factory=list)

    def egress(self, node: str) -> Egress:
        self.asked.append(node)
        reason = self.nodes.get(node, "not on the tailnet")
        if reason is not None:
            raise ExitUnavailable(node, reason)
        return Egress(node, self.proxy)

    def check(self) -> Check:
        return Check(PLUGIN, True)
