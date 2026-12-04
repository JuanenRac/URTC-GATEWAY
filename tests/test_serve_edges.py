# =============================================================================
# URTC-GATEWAY - tests/test_serve_edges.py
# Copyright (C) 2026 JuanenRac (Electro Hobby 3D) <electrohobby3d@gmail.com>
# GPL-3.0-or-later - see LICENSE
# =============================================================================
"""Edges of the service: forgetting what an adapter delivered between two peers, and writes that take longer than allowed."""
from __future__ import annotations

import pytest

from urtc_gateway import serve


class Port:
    """A port with no ``reset_input_buffer``: what waits has to be read away."""

    def __init__(self, waiting: bytes = b"", error: bool = False) -> None:
        self.waiting = waiting
        self.error = error

    @property
    def in_waiting(self) -> int:
        if self.error:
            raise OSError("the adapter is gone")
        return len(self.waiting)

    def read(self, size: int) -> bytes:
        data, self.waiting = self.waiting[:size], self.waiting[size:]
        return data


def bus_on(port) -> serve.SerialSlcanBus:
    bus = serve.SerialSlcanBus.__new__(serve.SerialSlcanBus)   # no real port is opened
    bus._port = port
    bus._buffer = b"t1230\r"
    return bus


def test_old_frames_are_read_away_when_the_port_cannot_reset():
    port = Port(b"t1230\rt1240\r")
    bus = bus_on(port)
    bus.discard_pending()
    assert port.waiting == b""
    assert bus._buffer == b""


def test_an_adapter_that_is_gone_is_left_for_the_first_read_to_report():
    bus = bus_on(Port(error=True))
    bus.discard_pending()
    assert bus._buffer == b""


class SlowConn:
    """Takes one byte at a time, and times out before each one."""

    def __init__(self) -> None:
        self.sent = b""
        self.ready = False

    def send(self, view) -> int:
        self.ready = not self.ready
        if self.ready:
            raise TimeoutError
        self.sent += bytes(view[:1])
        return 1


def test_a_slow_peer_gets_the_whole_line_when_there_is_no_limit():
    conn = SlowConn()
    serve._send_all(conn, b"abc\n", 0.0)
    assert conn.sent == b"abc\n"


class StuckConn:
    def send(self, _view) -> int:
        raise TimeoutError


def test_a_peer_that_takes_nothing_is_given_up_after_the_limit():
    with pytest.raises(TimeoutError):
        serve._send_all(StuckConn(), b"abc\n", 0.01)
