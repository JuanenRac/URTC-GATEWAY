# =============================================================================
# URTC-GATEWAY - tests/test_client_status_and_log.py
# Copyright (C) 2026 JuanenRac (Electro Hobby 3D) <electrohobby3d@gmail.com>
# GPL-3.0-or-later - see LICENSE
# =============================================================================
"""The example client, the state message, the proof of the key without a frame, the line that says where the gateway listens and the limit of its log."""
from __future__ import annotations

import importlib.util
import json
import socket
import sys
import threading
import types
from pathlib import Path

import pytest

from urtc_gateway import serve, session
from urtc_gateway.config import config_from_dict

ROOT = Path(__file__).resolve().parents[1]


class _Running:
    def __init__(self, tmp_path):
        self.key_file = tmp_path / "keys.txt"
        session.write_new_key_file(self.key_file, ["controller"])
        self.log: list[str] = []
        self.bus = serve.LoopbackBus()
        self.stop, ready, bound = threading.Event(), threading.Event(), []
        config = config_from_dict({"server": {"port": 0}})
        self.thread = threading.Thread(target=serve.run, args=(config, session.load_keys(self.key_file), self.bus, self.stop, self.log.append, ready, bound), daemon=True)
        self.thread.start()
        assert ready.wait(5)
        self.port = bound[0]

    def end(self):
        self.stop.set()
        self.thread.join(5)


@pytest.fixture
def running(tmp_path):
    item = _Running(tmp_path)
    yield item
    item.end()


def test_the_gateway_says_where_it_listens(running):
    assert f"listening on 127.0.0.1 port {running.port}" in running.log


def test_the_example_client_ends_well_against_the_loopback_bus(running, capsys):
    spec = importlib.util.spec_from_file_location("example_client", ROOT / "examples" / "client.py")
    client = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(client)
    assert client.main([str(running.key_file), "controller", "--port", str(running.port)]) == 0
    state = json.loads(capsys.readouterr().out)
    assert state["type"] == "status" and state["bus"] == "open" and state["to_bus"] == 1
    assert running.bus.sent == [(0x110, b"")]


def test_the_state_is_not_told_before_the_key_and_the_log_of_an_unproved_peer_has_a_limit(running):
    with socket.create_connection(("127.0.0.1", running.port), timeout=5) as conn:
        stream = conn.makefile("rb")
        assert json.loads(stream.readline())["type"] == "hello"
        conn.sendall(b'{"type":"status"}\n')
        assert json.loads(stream.readline()) == {"type": "refused", "code": "auth_missing"}
        conn.sendall(b'{"id":304,"data":"012C"}\n' * 40)
        for _ in range(40):
            assert json.loads(stream.readline())["type"] == "refused"
    written = [line for line in running.log if line.startswith("refused ")]
    assert len(written) == serve.MAX_UNPROVED_LOGGED
    assert any("counted and not written" in line for line in running.log)


def test_a_wrong_proof_of_the_key_is_refused(running):
    with socket.create_connection(("127.0.0.1", running.port), timeout=5) as conn:
        stream = conn.makefile("rb")
        stream.readline()
        conn.sendall(b'{"type":"auth","peer":"controller","counter":1,"mac":"00000000000000000000000000000000"}\n')
        assert json.loads(stream.readline()) == {"type": "refused", "code": "bad_mac"}


def test_a_write_to_the_serial_port_has_a_limit(monkeypatch):
    seen = {}

    class _Port:
        def __init__(self, port, baudrate, **options):
            seen.update(options)

        def write(self, data):
            pass

        def read(self, size):
            return b"\r"

        def close(self):
            pass

    monkeypatch.setitem(sys.modules, "serial", types.SimpleNamespace(Serial=_Port))
    serve.SerialSlcanBus("COM9")
    assert seen["write_timeout"] == serve.SERIAL_WRITE_TIMEOUT_S
