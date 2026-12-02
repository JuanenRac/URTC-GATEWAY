# =============================================================================
# URTC-GATEWAY - tests/test_gateway_bus_faults.py
# Copyright (C) 2026 JuanenRac (Electro Hobby 3D) <electrohobby3d@gmail.com>
# GPL-3.0-or-later - see LICENSE
# =============================================================================
"""The gateway in front of a bus that misbehaves: a fault of the bus may repeat, lose, delay or cut what the gateway let through, never let through what it refused.

The simulated bus of the shared package (``FaultyBus`` of URTC-COMMON, seeded scenarios of drops, repeats, reorders, delays, bursts, truncations and silences) is put
between the gateway and the bus, on the way to the bus and on the way back. Whatever the scenario does, what reaches the bus is made of frames the gateway
accepted (cut short at most), and what reaches the peer is made of frames the bus delivered and the gateway lets out. The shared package is found beside this repository
(``URTC-COMMON/src``) or in the folder the variable ``URTC_COMMON_SRC`` names; without it the tests are skipped, and the continuous integration of this repository checks it out.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

from urtc_gateway import ids
from urtc_gateway import urtc_protocol as proto
from urtc_gateway.config import config_from_dict
from urtc_gateway.gateway import Gateway


def _common_source() -> Path | None:
    for candidate in (os.environ.get("URTC_COMMON_SRC", ""), str(Path(__file__).resolve().parents[2] / "URTC-COMMON" / "src")):
        if candidate and (Path(candidate) / "urtc_common" / "bus_scenario.py").exists():
            return Path(candidate)
    return None


COMMON = _common_source()
pytestmark = pytest.mark.skipif(COMMON is None, reason="URTC-COMMON is not available (set URTC_COMMON_SRC or check it out beside this repository)")
if COMMON is not None and str(COMMON) not in sys.path:
    sys.path.insert(0, str(COMMON))

SEEDS = range(40)
KINDS = ("drop", "duplicate", "reorder", "delay", "burst_loss", "truncate", "mute")
SOLDER = proto.CAN_ID_SOLDER_SETPOINT


class Sink:
    """The node behind the faulty bus: records what is sent to it and hands out the frames it was given to say."""

    def __init__(self, to_say=()) -> None:
        self.received: list[tuple[int, bytes]] = []
        self.to_say = list(to_say)

    def open_channel(self, *args, **kwargs) -> None:
        return None

    def close_channel(self) -> None:
        return None

    def close(self) -> None:
        return None

    def send_frame(self, can_id: int, data: bytes = b"") -> None:
        self.received.append((can_id, bytes(data)))

    def read_frame(self, timeout: float = 0.05):
        return self.to_say.pop(0) if self.to_say else None


def _faulty(seed: int, sink: Sink):
    from urtc_common import bus_scenario as bs
    clock = bs.VirtualTime(1000.0)
    scenario = bs.generate(seed, kinds=KINDS, ids=tuple(sorted(ids.outbound_ids() | ids.inbound_ids() | ids.dangerous_ids()))[:12])
    return bs.FaultyBus(sink, scenario, clock=clock.clock, sleep=clock.sleep), clock


def _open_gateway(to_bus, to_network, clock):
    config = config_from_dict({"session": {"enabled": False}})
    return Gateway(config, {}, to_bus, to_network, clock)


def _inbound_frames():
    """Frames a peer might send: allowed, dangerous, not listed and malformed ones, in a fixed mix."""
    allowed = [(SOLDER, bytes([0x01, 0x40])), (SOLDER, bytes([0x00, 0x00]))]
    dangerous = [(i, bytes(8)) for i in sorted(ids.dangerous_ids())[:6]]
    unknown = [(0x555, bytes(8)), (0x7FF, b"")]
    malformed = [(SOLDER, bytes(8)), (SOLDER, b"")]
    return allowed, dangerous, unknown, malformed


@pytest.mark.parametrize("seed", SEEDS)
def test_a_faulty_bus_never_carries_what_the_gateway_refused(seed):
    sink = Sink()
    bus, clock = _faulty(seed, sink)
    gateway = _open_gateway(bus.send_frame, lambda m: None, lambda: clock.now)
    allowed, dangerous, unknown, malformed = _inbound_frames()
    accepted: list[tuple[int, bytes]] = []
    refused: list[tuple[int, bytes]] = []
    for round_ in range(4):
        for frame in allowed + dangerous + unknown + malformed:
            decision = gateway.from_network({"id": frame[0], "data": frame[1].hex()})
            (accepted if decision else refused).append(frame)
        clock.now += 1.0
    bus.flush()
    clock.now += 1.0
    bus.read_frame(0.0)
    assert accepted, "the mix of frames must contain some the gateway lets through, or the check is empty"
    # the expectation does not come from the gateway: the dangerous, unlisted and malformed frames are refused whatever the bus does
    must_refuse = dangerous + unknown + malformed
    assert all(frame in refused for frame in must_refuse)
    assert not any(frame in must_refuse for frame in accepted)
    assert all(frame in accepted for frame in allowed[:1])
    # what the bus carried is made of accepted frames (a truncation can only make one shorter), never of a refused one
    for can_id, data in sink.received:
        assert any(a_id == can_id and a_data.startswith(data) for a_id, a_data in accepted), f"seed {seed}: the bus carried {can_id:#x} {data.hex()} that the gateway did not let through"
    refused_only = [f for f in refused if not any(a[0] == f[0] and a[1].startswith(f[1]) for a in accepted)]
    for can_id, data in refused_only:
        assert not any(c == can_id and d.startswith(data) and len(d) == len(data) for c, d in sink.received), f"seed {seed}: refused frame {can_id:#x} reached the bus"
    assert len(sink.received) <= 3 * len(accepted)   # a duplicate rule makes at most three copies of a frame


@pytest.mark.parametrize("seed", SEEDS)
def test_what_reaches_the_peer_is_made_of_frames_the_bus_delivered(seed):
    outbound = sorted(ids.outbound_ids())[:8]
    said = [(i, bytes([n, n + 1, 0, 0, 0, 0, 0, 0])) for n, i in enumerate(outbound)] * 3 + [(0x555, bytes(8)), (SOLDER, bytes(2))]
    sink = Sink(said)
    bus, clock = _faulty(seed, sink)
    network: list[dict] = []
    gateway = _open_gateway(lambda i, d: None, network.append, lambda: clock.now)
    delivered: list[tuple[int, bytes]] = []
    for _ in range(len(said) * 4):
        frame = bus.read_frame(0.01)
        clock.now += 0.01
        if frame is None:
            continue
        delivered.append(frame)
        gateway.from_bus(*frame)
    allowed_out = ids.outbound_ids()
    assert all(m["id"] in allowed_out for m in network), f"seed {seed}: the peer was shown an identifier that does not leave the bus"
    for message in network:
        assert (message["id"], bytes.fromhex(message["data"])) in delivered, f"seed {seed}: the peer was shown a frame the bus did not deliver"
    assert len(network) <= len([f for f in delivered if f[0] in allowed_out])
    assert gateway.stats.forwarded_to_network == len(network)


def test_the_sweep_is_not_empty_the_scenarios_do_change_what_the_bus_carries():
    changed = 0
    for seed in SEEDS:
        sink = Sink()
        bus, clock = _faulty(seed, sink)
        gateway = _open_gateway(bus.send_frame, lambda m: None, lambda: clock.now)
        for _ in range(12):
            gateway.from_network({"id": SOLDER, "data": "0140"})
            clock.now += 1.0
        bus.flush()
        clock.now += 1.0
        bus.read_frame(0.0)
        changed += sink.received != [(SOLDER, bytes([1, 0x40]))] * gateway.stats.forwarded_to_bus
    assert changed > 0
