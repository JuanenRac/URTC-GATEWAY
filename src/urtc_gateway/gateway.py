# =============================================================================
# URTC-GATEWAY - src/urtc_gateway/gateway.py
# Copyright (C) 2026 JuanenRac (Electro Hobby 3D) <electrohobby3d@gmail.com>
# GPL-3.0-or-later - see LICENSE
# =============================================================================
"""The gateway itself: frames in from the network are authenticated and checked, frames from the bus are filtered on their way out.

No socket and no serial port here: the two ends are callables, and time is passed in, so the whole of it is tested without a bus.
"""
from __future__ import annotations

import collections
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from . import bus_health, health_info
from . import session as sessions
from .config import GatewayConfig
from .policy import Decision, Limits, Policy
from .update_guard import UpdateGuard

MAX_AUDIT = 500
HEALTH_FRAMES_KEPT = 64       # the health frames (0x1B8) of the heads that were heard, the last ones
INFO_FRAMES_KEPT = 8          # the identity frames (0x1BB, one every ten seconds per head) that declare the speed of the bus, the last ones


@dataclass
class Stats:
    forwarded_to_bus: int = 0
    forwarded_to_network: int = 0
    refused: collections.Counter = field(default_factory=collections.Counter)


class Gateway:
    """One gateway. ``to_bus(id, data)`` writes to the bus; ``to_network(message)`` sends a message to the peer."""

    def __init__(self, config: GatewayConfig, keys: dict[str, bytes] | None, to_bus: Callable[[int, bytes], None],
                 to_network: Callable[[dict[str, Any]], None], clock: Callable[[], float], guard: UpdateGuard | None = None, limits: Limits | None = None) -> None:
        """``guard`` follows the firmware updates and ``limits`` holds the rate limits: give the same ones to the gateway of every connection to one bus, as neither the
        board nor the bus starts again with the peer."""
        self.config = config
        self.policy = Policy(config, guard, limits)
        self.keys = keys or {}
        if config.session.enabled and not self.keys:
            raise sessions.KeyError_("session authentication is on but there is no key: give a key file or switch it off")
        self.to_bus = to_bus
        self.to_network = to_network
        self.clock = clock
        self.stats = Stats()
        self.audit: collections.deque[str] = collections.deque(maxlen=MAX_AUDIT)
        self.health_frames: collections.deque[bytes] = collections.deque(maxlen=HEALTH_FRAMES_KEPT)
        self.info_frames: collections.deque[bytes] = collections.deque(maxlen=INFO_FRAMES_KEPT)
        self.session = sessions.Session(self.keys)
        self.authenticated = not config.session.enabled      # without sessions there is nothing to prove

    def hello(self) -> dict[str, Any]:
        """The first message to a peer that connects: the nonce its frames must be authenticated with."""
        self.session = sessions.Session(self.keys)
        self.authenticated = not self.config.session.enabled
        return {"type": "hello", "gateway": "urtc-gateway/1", "session": self.config.session.enabled, "nonce": self.session.nonce.hex()}

    def _refuse(self, decision: Decision, who: str = "") -> Decision:
        self.stats.refused[decision.code] += 1
        self.audit.append(f"refused {decision.code}{' ' + who if who else ''}: {decision.detail}")
        return decision

    def authenticate(self, message: Any) -> Decision:
        """{"type": "auth", "peer", "counter", "mac"}: a peer proves its key without sending a frame, for one that only listens. The counter is the one of the frames."""
        if not self.config.session.enabled:
            return Decision(True, "ok")
        peer, counter, tag = message.get("peer"), message.get("counter"), message.get("mac")
        if not isinstance(peer, str) or not isinstance(tag, str):
            return self._refuse(Decision(False, "auth_missing", "the message carries no peer name or MAC"))
        try:
            tag_bytes = bytes.fromhex(tag)
        except ValueError:
            return self._refuse(Decision(False, "bad_mac", "the MAC is not hexadecimal"), peer)
        problem = self.session.verify(peer, counter, sessions.AUTH_ID, b"", tag_bytes)
        if problem:
            return self._refuse(Decision(False, problem, problem.replace("_", " ")), peer)
        self.authenticated = True
        return Decision(True, "ok")

    def from_network(self, message: Any) -> Decision:
        """Handle one message from the peer: {"id", "data", and, with sessions, "peer", "counter", "mac"}. Returns what was decided."""
        if not isinstance(message, dict):
            return self._refuse(Decision(False, "bad_frame", "a message is a JSON object"))
        try:
            can_id = message["id"]
            data = bytes.fromhex(message.get("data", ""))
        except (KeyError, ValueError, TypeError):
            return self._refuse(Decision(False, "bad_frame", "a message needs an id and the data as hexadecimal text"))
        if isinstance(can_id, bool) or not isinstance(can_id, int):
            return self._refuse(Decision(False, "bad_frame", "the id must be a number"))
        who = ""
        if self.config.session.enabled:
            peer, counter, tag = message.get("peer"), message.get("counter"), message.get("mac")
            if not isinstance(peer, str) or not isinstance(tag, str):
                return self._refuse(Decision(False, "auth_missing", "the message carries no peer name or MAC"))
            try:
                tag_bytes = bytes.fromhex(tag)
            except ValueError:
                return self._refuse(Decision(False, "bad_mac", "the MAC is not hexadecimal"), peer)
            problem = self.session.verify(peer, counter, can_id, data, tag_bytes)
            if problem:
                return self._refuse(Decision(False, problem, f"{problem.replace('_', ' ')}"), peer if isinstance(peer, str) else "")
            who = peer
            self.authenticated = True
        decision = self.policy.check_inbound(can_id, data, self.clock(), who)
        if not decision:
            return self._refuse(decision, who)
        self.to_bus(can_id, data)
        self.stats.forwarded_to_bus += 1
        if decision.code != "ok":   # forwarded, with a note for the operator (an image with no header)
            self.audit.append(f"note {decision.code}{' ' + who if who else ''}: {decision.detail}")
        return decision

    def from_bus(self, can_id: int, data: bytes) -> Decision:
        """Handle one frame read from the bus: filter it and send it to the peer."""
        if can_id == bus_health.CAN_ID_HEALTH_PROFILE:
            self.health_frames.append(bytes(data))          # kept whatever the policy says about forwarding it: the gateway itself judges the bus by them
        elif can_id == bus_health.CAN_ID_HEALTH_INFO:
            self.info_frames.append(bytes(data))            # the speed the heads declare (protocol version 2); kept like the health frames
        if not self.authenticated and not self.config.server.forward_bus_before_auth:
            self.stats.refused["out_unauthenticated"] += 1   # the peer has not proved its key yet: nothing of the bus is shown to it
            return Decision(False, "unauthenticated", "the peer has not proved its key yet")
        decision = self.policy.check_outbound(can_id, self.clock())
        if not decision:
            self.stats.refused["out_" + decision.code] += 1
            return decision
        self.to_network({"type": "frame", "id": can_id, "data": data.hex()})
        self.stats.forwarded_to_network += 1
        return decision

    def bus_warnings(self, heads_on_bus: tuple[str, ...] = (), consume: bool = True) -> list[str]:
        """The warning codes of ``bus_health`` for the health frames heard since the last call that took them (``consume=False`` only looks). A head at another speed cannot be heard, so a bus that
        mixes speeds is recognised by its symptoms: error counters or bus-offs of the heads that are heard, and a head known (``bus_health.legacy_heads``) to be built for 500 kbit/s."""
        options = self.config.bus_health
        limits = bus_health.Thresholds(options.tec_warn, options.rec_warn, options.bus_off_warn, tuple(options.legacy_heads))
        frames = list(self.health_frames)
        if consume:
            self.health_frames.clear()
        return bus_health.warnings(bus_health.profiles_from_frames(frames), False, heads_on_bus, limits, self.declared_rates())

    def declared_rates(self) -> list[int]:
        """The distinct bit rates (bit/s, the highest first) that the heads declare in the identity frames heard lately; empty when none declares one (older firmware).
        Two or more are a mixed bus, and ``bus_warnings`` says so with ``rates_declared_differ``."""
        return sorted(set(health_info.declared_rates(self.info_frames)), reverse=True)

    def summary(self) -> dict[str, Any]:
        return {"to_bus": self.stats.forwarded_to_bus, "to_network": self.stats.forwarded_to_network, "refused": dict(self.stats.refused), "bus_warnings": self.bus_warnings(consume=False), "declared_bus_rates": self.declared_rates()}


def sign_auth(key: bytes, nonce: bytes, peer: str, counter: int) -> dict[str, Any]:
    """The message that proves a key without sending a frame."""
    return {"type": "auth", "peer": peer, "counter": counter, "mac": sessions.mac(key, nonce, counter, sessions.AUTH_ID, b"").hex()}


def sign_message(key: bytes, nonce: bytes, peer: str, counter: int, can_id: int, data: bytes) -> dict[str, Any]:
    """What a peer sends: the frame with its counter and MAC (used by the tests and by anything that talks to the gateway)."""
    return {"id": can_id, "data": data.hex(), "peer": peer, "counter": counter, "mac": sessions.mac(key, nonce, counter, can_id, data).hex()}
