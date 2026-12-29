# =============================================================================
# URTC-GATEWAY - tests/test_peer_loss.py
# Copyright (C) 2026 JuanenRac (Electro Hobby 3D) <electrohobby3d@gmail.com>
# GPL-3.0-or-later - see LICENSE
# =============================================================================
"""A peer that is lost: it gives the place to the next one, and what it switched on is switched off."""
from __future__ import annotations

import json
import socket
import threading

import pytest

from urtc_gateway import ids, serve
from urtc_gateway import urtc_protocol as proto
from urtc_gateway.config import GatewayConfig
from urtc_gateway.config import warnings as warnings_of

SOLDER_ON = {"id": 0x130, "data": "00A0"}


class RecordingBus:
    def __init__(self) -> None:
        self.sent: list[tuple[int, bytes]] = []

    def send(self, can_id: int, data: bytes) -> None:
        self.sent.append((can_id, bytes(data)))

    def recv(self, timeout: float):
        threading.Event().wait(timeout)
        return None


def open_config(**server) -> GatewayConfig:
    config = GatewayConfig()
    config.session.enabled = False
    config.server.port = 0
    for name, value in server.items():
        setattr(config.server, name, value)
    return config


class Service:
    def __init__(self, config: GatewayConfig) -> None:
        self.bus, self.stop, ready, bound = RecordingBus(), threading.Event(), threading.Event(), []
        self.thread = threading.Thread(target=serve.run, args=(config, None, self.bus, self.stop, lambda text: None, ready, bound), daemon=True)
        self.thread.start()
        assert ready.wait(5)
        self.port = bound[0]

    def connect(self):
        sock = socket.create_connection(("127.0.0.1", self.port), timeout=8)
        stream = sock.makefile("rb")
        return sock, stream

    def end(self) -> None:
        self.stop.set()
        self.thread.join(5)


def say(sock, message) -> None:
    sock.sendall(json.dumps(message).encode() + b"\n")


def hear(stream):
    return json.loads(stream.readline())


@pytest.fixture
def service():
    started: list[Service] = []

    def start(**server) -> Service:
        started.append(Service(open_config(**server)))
        return started[-1]

    yield start
    for item in started:
        item.end()


def test_a_silent_peer_gives_the_place_to_the_one_that_waits(service):
    gateway = service(idle_timeout_waiting_s=0.3)
    first, first_stream = gateway.connect()
    assert hear(first_stream)["type"] == "hello"
    say(first, SOLDER_ON)
    second, second_stream = gateway.connect()
    assert hear(second_stream)["type"] == "hello"
    assert first_stream.readline() == b""
    assert gateway.bus.sent == [(0x130, b"\x00\xa0"), *ids.safe_off_frames(keep_magnet=True)]
    first.close()
    second.close()


def test_a_ping_is_answered_and_sends_nothing_to_the_bus(service):
    gateway = service()
    sock, stream = gateway.connect()
    hear(stream)
    say(sock, {"type": "ping"})
    assert hear(stream) == {"type": "pong"}
    sock.close()
    gateway.end()
    assert gateway.bus.sent == []


@pytest.mark.parametrize("how", ["peer leaves", "gateway stops"])
def test_what_a_peer_switched_on_is_switched_off(service, how):
    gateway = service()
    sock, stream = gateway.connect()
    hear(stream)
    say(sock, SOLDER_ON)
    say(sock, {"type": "ping"})
    assert hear(stream) == {"type": "pong"}
    if how == "peer leaves":
        sock.close()
        for _ in range(200):
            if len(gateway.bus.sent) > 1:
                break
            threading.Event().wait(0.02)
    gateway.end()
    sock.close()
    assert gateway.bus.sent == [(0x130, b"\x00\xa0"), *ids.safe_off_frames(keep_magnet=True)]


def test_the_switch_off_can_be_turned_off(service):
    gateway = service(safe_off_on_peer_loss=False)
    sock, stream = gateway.connect()
    hear(stream)
    say(sock, SOLDER_ON)
    say(sock, {"type": "ping"})
    hear(stream)
    sock.close()
    gateway.end()
    assert gateway.bus.sent == [(0x130, b"\x00\xa0")]


@pytest.mark.parametrize("keep", [True, False])
def test_the_electromagnet_is_kept_on_when_the_peer_is_lost_unless_told_otherwise(service, keep):
    gateway = service() if keep else service(keep_magnet_on_peer_loss=False)
    sock, stream = gateway.connect()
    hear(stream)
    say(sock, {"id": proto.CAN_ID_ELECTROMAGNET_CMD, "data": "01"})
    say(sock, {"type": "ping"})
    assert hear(stream) == {"type": "pong"}
    sock.close()
    gateway.end()
    after = gateway.bus.sent[1:]
    assert gateway.bus.sent[0] == (proto.CAN_ID_ELECTROMAGNET_CMD, b"\x01")
    assert ((proto.CAN_ID_ELECTROMAGNET_CMD, b"\x00") in after) is (not keep)
    assert (proto.CAN_ID_SOLDER_SETPOINT, bytes(2)) in after and (proto.CAN_ID_LASER_CMD, bytes(2)) in after


def test_the_default_keeps_the_magnet_and_releasing_it_is_reported_by_the_policy():
    assert GatewayConfig().server.keep_magnet_on_peer_loss is True
    assert [f for f in ids.safe_off_frames() if f not in ids.safe_off_frames(keep_magnet=True)] == [(proto.CAN_ID_ELECTROMAGNET_CMD, b"\x00")]
    released = GatewayConfig()
    released.server.keep_magnet_on_peer_loss = False
    assert any("releases the electromagnet" in line for line in warnings_of(released))
    assert not any("releases the electromagnet" in line for line in warnings_of(GatewayConfig()))
