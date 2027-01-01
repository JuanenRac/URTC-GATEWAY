# =============================================================================
# URTC-GATEWAY - tests/test_limits_across_connections.py
# Copyright (C) 2026 JuanenRac (Electro Hobby 3D) <electrohobby3d@gmail.com>
# GPL-3.0-or-later - see LICENSE
# =============================================================================
"""The rate limits belong to the bus and not to the connection, and a bus whose adapter is gone does not end the program with a trace."""
from __future__ import annotations

import json
import socket
import threading

from urtc_gateway import cli, serve
from urtc_gateway.config import config_from_dict


def _send_and_read_refusals(port: int, frames: int) -> list[str]:
    """Connect, send the same frame ``frames`` times and one line that is not a message; the codes refused before that last one."""
    line = json.dumps({"id": 0x130, "data": "0064"}).encode() + b"\n"
    codes: list[str] = []
    with socket.create_connection(("127.0.0.1", port), timeout=5) as conn:
        reader = conn.makefile("rb")
        assert json.loads(reader.readline())["type"] == "hello"
        conn.sendall(line * frames + b"end\n")
        while True:
            code = json.loads(reader.readline())["code"]
            if code == "bad_frame":
                return codes
            codes.append(code)


def test_connecting_again_gives_no_new_burst():
    config = config_from_dict({"session": {"enabled": False}, "payload": {"enabled": False}, "whitelist": {"extra_allow": [0x130]},
                               "rate": {"per_id_hz": 0.001, "per_id_burst": 2}, "server": {"port": 0, "safe_off_on_peer_loss": False}})
    bus, stop, ready, bound = serve.LoopbackBus(), threading.Event(), threading.Event(), []
    thread = threading.Thread(target=serve.run, args=(config, None, bus, stop, lambda text: None, ready, bound), daemon=True)
    thread.start()
    try:
        assert ready.wait(5)
        assert _send_and_read_refusals(bound[0], 3) == ["rate_limited"]
        assert _send_and_read_refusals(bound[0], 2) == ["rate_limited", "rate_limited"]
    finally:
        stop.set()
        thread.join(5)
    assert len(bus.sent) == 2


def test_stopping_after_the_adapter_was_unplugged_ends_cleanly(monkeypatch, capsys):
    class GoneBus(serve.LoopbackBus):
        def close(self) -> None:
            raise OSError("the device is not there")

    monkeypatch.setattr(serve, "LoopbackBus", GoneBus)
    monkeypatch.setattr(serve, "run", lambda *args, **kwargs: None)
    assert cli.main(["run", "--no-session"]) == 0
    assert "could not be closed cleanly" in capsys.readouterr().err


def _frames_until_hello_and_one_more(port: int, bus: serve.LoopbackBus) -> list[dict]:
    """Connect, read the greeting, then put one new frame on the bus and read what the peer is sent."""
    with socket.create_connection(("127.0.0.1", port), timeout=5) as conn:
        reader = conn.makefile("rb")
        assert json.loads(reader.readline())["type"] == "hello"
        bus.inject(0x111, bytes([1, 2, 3, 4]))
        return [json.loads(reader.readline())]


def test_frames_that_arrived_while_nobody_was_connected_are_not_given_to_the_next_peer():
    config = config_from_dict({"session": {"enabled": False}, "payload": {"enabled": False}, "server": {"port": 0}})
    bus, stop, ready, bound = serve.LoopbackBus(), threading.Event(), threading.Event(), []
    thread = threading.Thread(target=serve.run, args=(config, None, bus, stop, lambda text: None, ready, bound), daemon=True)
    thread.start()
    try:
        assert ready.wait(5)
        for _ in range(5):
            bus.inject(0x111, bytes([9, 9, 9, 9]))     # the bus talks and nobody listens
        (first,) = _frames_until_hello_and_one_more(bound[0], bus)
    finally:
        stop.set()
        thread.join(5)
    assert first["type"] == "frame" and first["data"] == "01020304"      # the first frame of the peer is the one sent after it connected


def test_the_serial_bus_forgets_what_it_held_for_nobody():
    class Port:
        def __init__(self):
            self.waiting = b"t1110400000000\rt111"
            self.reset_calls = 0

        def reset_input_buffer(self):
            self.reset_calls += 1
            self.waiting = b""

    bus = serve.SerialSlcanBus.__new__(serve.SerialSlcanBus)
    bus._port, bus._buffer = Port(), b"t11104AABBCC"
    bus.discard_pending()
    assert bus._buffer == b"" and bus._port.reset_calls == 1 and bus._port.waiting == b""


def test_a_port_without_reset_is_drained_by_reading():
    class Port:
        def __init__(self):
            self.waiting = b"t1110400000000\r"

        @property
        def in_waiting(self):
            return len(self.waiting)

        def read(self, size):
            out, self.waiting = self.waiting[:size], self.waiting[size:]
            return out

    bus = serve.SerialSlcanBus.__new__(serve.SerialSlcanBus)
    bus._port, bus._buffer = Port(), b"x"
    bus.discard_pending()
    assert bus._port.waiting == b"" and bus._buffer == b""
