# =============================================================================
# URTC-GATEWAY - tests/test_stream_properties.py
# Copyright (C) 2026 JuanenRac (Electro Hobby 3D) <electrohobby3d@gmail.com>
# GPL-3.0-or-later - see LICENSE
# =============================================================================
"""Properties with a fixed seed: however the two byte streams are cut into pieces, the same lines and frames come out; the line limit holds wherever the
end of the line arrives; and nothing a peer without a key sends reaches the bus."""
from __future__ import annotations

import json
import random
import threading

import pytest

from urtc_gateway import serve
from urtc_gateway.config import config_from_dict
from urtc_gateway.gateway import Gateway, sign_message

SEED = 20260101
KEY = bytes(range(32))


class Pieces:
    """A connection that hands out ``payload`` in the given piece sizes and then closes."""

    def __init__(self, payload, sizes):
        self.pieces = []
        for size in sizes:
            if not payload:
                break
            self.pieces.append(payload[:size])
            payload = payload[size:]
        assert not payload, "the sizes must cover the payload"

    def settimeout(self, seconds):
        pass

    def recv(self, limit):
        return self.pieces.pop(0) if self.pieces else b""


def cut(rng, length, largest):
    sizes = []
    while sum(sizes) < length:
        sizes.append(rng.randint(1, largest))
    return sizes


def lines_of(payload, sizes):
    return list(serve._lines(Pieces(payload, sizes), threading.Event()))


def test_the_same_lines_come_out_however_the_stream_is_cut():
    rng = random.Random(SEED)
    for _ in range(200):
        lines = [bytes(rng.choice(b'{}":,0123456789abc \r') for _ in range(rng.randint(0, 60))) for _ in range(rng.randint(1, 12))]
        payload = b"".join(line + b"\n" for line in lines)
        assert lines_of(payload, cut(rng, len(payload), 40)) == lines


def test_a_line_that_never_ended_is_not_handed_out():
    assert lines_of(b'{"a":1}\n{"b":', [1024]) == [b'{"a":1}']


@pytest.mark.parametrize("head", [1, 1024, serve.MAX_LINE - 1, serve.MAX_LINE], ids=["early", "one-read", "one-before", "at-the-limit"])
def test_the_line_limit_holds_wherever_the_end_of_the_line_arrives(head):
    longest, too_long = b"x" * serve.MAX_LINE, b"x" * (serve.MAX_LINE + 1)
    for line, expected in ((longest, [longest, b"next"]), (too_long, [])):
        payload = line + b"\nnext\n"
        sizes = [head] if head < 1024 else []
        left = head if head >= 1024 else 0
        while left:
            sizes.append(min(1024, left))
            left -= sizes[-1]
        sizes += [1024] * (len(payload) // 1024 + 1)
        assert lines_of(payload, sizes) == expected


def test_nothing_past_a_line_that_is_too_long_is_handed_out():
    payload = b"first\n" + b"x" * (serve.MAX_LINE + 500) + b"\nafter\n"
    rng = random.Random(SEED)
    for _ in range(50):
        assert lines_of(payload, cut(rng, len(payload), 1024)) == [b"first"]


class Port:
    def __init__(self, pieces):
        self.pieces = list(pieces)

    def read(self, limit):
        return self.pieces.pop(0) if self.pieces else b""


def serial_bus(pieces):
    bus = serve.SerialSlcanBus.__new__(serve.SerialSlcanBus)      # without opening a port
    bus._port, bus._buffer, bus._lock = Port(pieces), b"", threading.Lock()
    return bus


def received(bus):
    frames = []
    while bus._port.pieces or b"\r" in bus._buffer:
        frame = bus.recv(0.0 if b"\r" in bus._buffer else 0.001)
        if frame is not None:
            frames.append(frame)
    return frames


def test_the_same_frames_come_out_of_the_serial_stream_however_it_is_cut():
    rng = random.Random(SEED)
    for _ in range(100):
        frames = [(rng.randint(0, 0x7FF), rng.randbytes(rng.randint(0, 8))) for _ in range(rng.randint(1, 8))]
        stream = b"".join(f"t{can_id:03X}{len(data)}{data.hex().upper()}\r".encode() for can_id, data in frames)
        pieces = []
        while stream:
            size = rng.randint(1, 20)
            pieces.append(stream[:size])
            stream = stream[size:]
        assert received(serial_bus(pieces)) == frames


def test_a_frame_cut_short_anywhere_is_not_forwarded_as_a_shorter_one():
    whole = b"t1308DEADBEEF01020304"
    for end in range(len(whole)):
        assert received(serial_bus([whole[:end] + b"\r"])) == []
    assert received(serial_bus([whole + b"\r"])) == [(0x130, bytes.fromhex("DEADBEEF01020304"))]


def junk(rng, depth=0):
    kind = rng.randrange(8 if depth < 2 else 6)
    if kind == 0:
        return None
    if kind == 1:
        return rng.choice((True, False))
    if kind == 2:
        return rng.choice((-1, 0, 0x130, 0x800, 2**70))
    if kind == 3:
        return rng.choice((1.5, -0.0, float("inf"), float("nan")))
    if kind in (4, 5):
        return rng.choice(("", "00", "0", "zz", "012C", "00" * 9, "ana", "ana\n"))
    if kind == 6:
        return [junk(rng, depth + 1) for _ in range(rng.randint(0, 3))]
    return {rng.choice(("id", "data", "peer", "counter", "mac")): junk(rng, depth + 1) for _ in range(rng.randint(0, 5))}


def gateway_with_sessions():
    sent = []
    gateway = Gateway(config_from_dict({}), {"ana": KEY}, lambda can_id, data: sent.append((can_id, data)), lambda message: None, lambda: 0.0)
    gateway.hello()
    return gateway, sent


def test_whatever_a_peer_without_the_key_sends_is_refused_and_counted_never_raised():
    rng = random.Random(SEED)
    gateway, sent = gateway_with_sessions()
    for number in range(1, 3001):
        message = junk(rng) if rng.random() < 0.3 else {key: junk(rng) for key in ("id", "data", "peer", "counter", "mac") if rng.random() < 0.8}
        decision = gateway.from_network(message)
        assert not decision, message
        assert sum(gateway.stats.refused.values()) == number
    assert sent == [] and not gateway.authenticated


@pytest.mark.parametrize("field", ["id", "data", "peer", "counter", "mac"])
def test_a_signed_frame_with_one_field_changed_is_not_forwarded(field):
    gateway, sent = gateway_with_sessions()
    message = sign_message(KEY, gateway.session.nonce, "ana", 4, 0x130, b"\x01\x2C")
    changed = {"id": 0x131, "data": "012d", "peer": "eva", "counter": 5, "mac": ("1" if message["mac"][0] == "0" else "0") + message["mac"][1:]}
    assert not gateway.from_network({**message, field: changed[field]})
    assert sent == []
    assert gateway.from_network(json.loads(json.dumps(message))), "the refusal did not use up the counter"
    assert sent == [(0x130, b"\x01\x2C")]
