# =============================================================================
# URTC-GATEWAY - tests/test_serve_branch_gaps.py
# Copyright (C) 2026 JuanenRac (Electro Hobby 3D) <electrohobby3d@gmail.com>
# GPL-3.0-or-later - see LICENSE
# =============================================================================
"""Branches of the service that the other tests do not reach: the answer of an adapter, a connection that cannot be polled, a writer or a bus reader that fails."""
from __future__ import annotations

import threading
import time
from types import SimpleNamespace

from urtc_gateway import policy, serve


class ScriptedPort:
    """Gives the bytes it was handed one read at a time, and an empty read when there are none."""

    def __init__(self, data: bytes) -> None:
        self.data = data

    def read(self, size: int) -> bytes:
        chunk, self.data = self.data[:size], self.data[size:]
        return chunk


def adapter(data: bytes) -> serve.SerialSlcanBus:
    bus = serve.SerialSlcanBus.__new__(serve.SerialSlcanBus)   # no real port is opened
    bus._port = ScriptedPort(data)
    return bus


def test_the_answer_of_an_adapter_ends_at_the_first_carriage_return_or_bell():
    assert adapter(b"\r\a")._answer() == b"\r"
    assert adapter(b"xy\a")._answer() == b"\a"


def test_an_adapter_that_says_nothing_is_waited_for_only_until_the_deadline(monkeypatch):
    monkeypatch.setattr(serve, "SLCAN_ANSWER_S", 0.05)
    started = time.monotonic()
    assert adapter(b"")._answer() == b""
    assert time.monotonic() - started < 2.0


def test_a_server_that_cannot_be_polled_has_nobody_waiting():
    class Closed:
        def fileno(self) -> int:
            raise ValueError("closed")

    assert serve._connection_waiting(Closed()) is False      # type: ignore[arg-type]


class QuietConn:
    """A peer that sends nothing and takes everything, until a failure is switched on."""

    def __init__(self) -> None:
        self.fail_after = 10 ** 6
        self.sent: list[bytes] = []
        self.closed = threading.Event()

    def settimeout(self, _value) -> None:
        pass

    def recv(self, _size: int) -> bytes:
        if self.closed.wait(0.02):
            return b""
        raise TimeoutError

    def sendall(self, data: bytes) -> None:
        if len(self.sent) >= self.fail_after:
            self.closed.set()
            raise BrokenPipeError("peer gone")
        self.sent.append(data)


class ChattyGateway:
    """Hands the frames of the bus on through ``to_network`` the way the real gateway does."""

    authenticated = True
    to_network = None

    def __init__(self, config, fail_on_frame: bool = False) -> None:
        self.config = config
        self.fail_on_frame = fail_on_frame
        self.stats = SimpleNamespace(refused={"out_slow_peer": 0})

    def hello(self):
        return {"type": "hello"}

    def bus_warnings(self, consume: bool = True):
        return []

    def from_bus(self, can_id, data):
        if self.fail_on_frame:
            raise BrokenPipeError("peer gone")
        self.to_network({"type": "frame", "id": can_id, "data": data.hex()})

    def from_network(self, _message):
        return policy.Decision(True, "", "")


def config(queue_size: int, report_every: float = 0.0):
    return SimpleNamespace(
        server=SimpleNamespace(send_timeout_s=0.0, auth_timeout_s=0.0, auth_timeout_waiting_s=0.0, idle_timeout_s=0.0, send_queue=queue_size),
        session=SimpleNamespace(enabled=False),
        bus_health=SimpleNamespace(report_every_s=report_every, report_to_peer=False),
    )


def test_a_writer_that_cannot_write_ends_the_connection_and_says_so():
    conn = QuietConn()
    conn.fail_after = 1                     # the hello goes, the first queued frame fails
    bus = serve.LoopbackBus()
    bus.inject(0x123, b"\x01")
    messages: list[str] = []
    serve.serve_connection(conn, ChattyGateway(config(4)), bus, threading.Event(), messages.append)
    assert any(m.startswith("peer lost while writing") for m in messages)


def test_a_bus_that_fails_ends_the_connection_and_says_so():
    class DeadBus(serve.LoopbackBus):
        def recv(self, timeout: float):
            raise OSError("adapter unplugged")

    messages: list[str] = []
    serve.serve_connection(QuietConn(), ChattyGateway(config(0)), DeadBus(), threading.Event(), messages.append)
    assert any(m.startswith("the bus failed: OSError") for m in messages)


def test_a_frame_that_cannot_be_handed_to_the_peer_ends_the_connection():
    bus = serve.LoopbackBus()
    bus.inject(0x123, b"\x01")
    messages: list[str] = []
    serve.serve_connection(QuietConn(), ChattyGateway(config(0), fail_on_frame=True), bus, threading.Event(), messages.append)
    assert any(m.startswith("peer lost while writing") for m in messages)


def test_a_report_of_the_bus_that_cannot_be_written_ends_the_connection():
    conn = QuietConn()
    conn.fail_after = 1
    gateway = ChattyGateway(config(0, report_every=0.01))
    gateway.config.bus_health.report_to_peer = True
    gateway.bus_warnings = lambda consume=True: ["bus_off"]
    messages: list[str] = []
    serve.serve_connection(conn, gateway, serve.LoopbackBus(), threading.Event(), messages.append)
    assert any("bus warnings: bus_off" in m for m in messages)
    assert any(m.startswith("peer lost while writing") for m in messages)



class StuckConn(QuietConn):
    """Takes the hello and then holds every write until released, like a peer that stopped reading."""

    def __init__(self) -> None:
        super().__init__()
        self.release = threading.Event()

    def sendall(self, data: bytes) -> None:
        if self.sent:
            self.release.wait(5.0)
        self.sent.append(data)


def run_for(conn, gateway, bus, seconds: float) -> None:
    stop = threading.Event()
    worker = threading.Thread(target=serve.serve_connection, args=(conn, gateway, bus, stop, lambda text: None), daemon=True)
    worker.start()
    time.sleep(seconds)
    getattr(conn, "release", threading.Event()).set()
    stop.set()
    worker.join(timeout=5.0)
    assert not worker.is_alive()


def test_a_writer_with_nothing_to_write_waits_and_goes_on():
    conn = QuietConn()
    run_for(conn, ChattyGateway(config(2)), serve.LoopbackBus(), 0.35)
    assert len(conn.sent) == 1              # only the greeting


def test_a_peer_that_stops_reading_costs_frames_and_they_are_counted():
    conn = StuckConn()
    gateway = ChattyGateway(config(1))
    bus = serve.LoopbackBus()
    for index in range(8):
        bus.inject(0x100 + index, b"\x00")
    run_for(conn, gateway, bus, 0.6)
    assert gateway.stats.refused["out_slow_peer"] >= 1


def test_dropping_a_frame_without_statistics_is_harmless():
    conn = StuckConn()
    gateway = ChattyGateway(config(1))
    gateway.stats = None
    bus = serve.LoopbackBus()
    for index in range(8):
        bus.inject(0x100 + index, b"\x00")
    run_for(conn, gateway, bus, 0.6)
    assert conn.sent
