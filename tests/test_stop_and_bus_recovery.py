# =============================================================================
# URTC-GATEWAY - tests/test_stop_and_bus_recovery.py
# Copyright (C) 2026 JuanenRac (Electro Hobby 3D) <electrohobby3d@gmail.com>
# GPL-3.0-or-later - see LICENSE
# =============================================================================
"""A stop and an "off" cross even when the budget is used up, several heads on one bus pass, a bus that fails or an adapter that refuses is said, one
gateway holds its port, a web request never reaches a bus without a key, and the version script moves the package too."""
from __future__ import annotations

import json
import shutil
import socket
import subprocess
import sys
import threading
from pathlib import Path

import pytest

from urtc_gateway import ids, serve
from urtc_gateway.config import config_from_dict
from urtc_gateway.policy import Policy

ROOT = Path(__file__).resolve().parents[1]

TRIP = bytes([0x01, 0x01, 0x00, 0x00, 0x01, 0x00, 0xFE, 0xFE])
RELEASE = bytes([0x02, 0x00, 0x00, 0x00, 0x02, 0x00, 0xFD, 0xFF])


def _policy(**sections):
    return Policy(config_from_dict({"session": {"enabled": False}, **sections}))


@pytest.mark.parametrize(("can_id", "data"), [(0x001, TRIP), (0x001, b""), (0x001, RELEASE), (0x400, b"\x01\x02"), (0x401, b"\x01\x03\x01"),
                                              (0x402, b"\x09"), (0x460, b"\x01\x10"), (0x47F, b"\x01\x10")])
def test_the_stop_and_the_multinode_frames_of_a_host_cross(can_id, data):
    assert _policy().check_inbound(can_id, data, 0.0).code == "ok"


def test_what_the_nodes_and_a_stop_say_goes_to_the_network():
    policy = _policy()
    for can_id in (0x001, 0x420, 0x440, 0x480, 0x49F):
        assert policy.check_outbound(can_id, 0.0).allowed, hex(can_id)


def test_a_node_command_takes_only_the_status_query():
    assert _policy().check_inbound(0x460, b"\x01\x30\x01", 0.0).code == "bad_payload"


def test_the_way_out_of_a_stop_counts_as_an_actuator_command_and_the_stop_does_not():
    policy = _policy(whitelist={"allow_actuators": False})
    assert policy.check_inbound(0x001, RELEASE, 0.0).code == "actuator"
    assert policy.check_inbound(0x001, TRIP, 0.0).code == "ok"


def test_a_stop_and_an_off_order_cross_with_the_budget_used_up():
    policy = _policy(rate={"global_hz": 0.001, "global_burst": 1, "per_id_hz": 0.001, "per_id_burst": 1})
    assert policy.check_inbound(0x130, b"\x00\x64", 0.0).code == "ok"
    assert policy.check_inbound(0x130, b"\x00\x64", 0.0).code == "rate_limited"
    for can_id, data in [*((i, d) for i, d in ids.safe_off_frames() if i != 0x170), (0x170, bytes(2))]:
        assert policy.check_inbound(can_id, data, 0.0).code == "ok", hex(can_id)
    assert policy.check_inbound(0x001, TRIP, 0.0).code == "ok"
    assert policy.check_inbound(0x402, b"\x09", 0.0).code == "ok"
    assert policy.check_inbound(0x001, RELEASE, 0.0).code == "rate_limited"


def test_the_reserve_has_an_end_too():
    policy = _policy(rate={"global_hz": 0.001, "global_burst": 1, "per_id_hz": 0.001, "per_id_burst": 1, "off_hz": 0.001, "off_burst": 2})
    codes = [policy.check_inbound(0x001, TRIP, 0.0).code for _ in range(4)]
    assert codes == ["ok", "ok", "ok", "rate_limited"]


class _Port:
    """A serial port that answers what it is given."""

    def __init__(self, answers):
        self.answers = list(answers)
        self.written: list[bytes] = []

    def write(self, data):
        self.written.append(bytes(data))

    def read(self, _size):
        return self.answers.pop(0) if self.answers else b""


def _bus(answers):
    bus = serve.SerialSlcanBus.__new__(serve.SerialSlcanBus)
    bus._port, bus._buffer, bus._lock = _Port(answers), b"", threading.Lock()
    return bus


def test_the_refusals_of_the_adapter_are_counted_and_the_frames_still_come():
    bus = _bus([b"\a\at13020064\r", b"\a"])
    assert bus.recv(0.5) == (0x130, b"\x00\x64")
    assert bus.take_refusals() == 2
    assert bus.recv(0.05) is None
    assert bus.take_refusals() == 1 and bus.take_refusals() == 0


class _Unplugged(serve.LoopbackBus):
    def recv(self, timeout):
        raise OSError("gone")


def test_a_bus_that_fails_is_told_to_the_peer_and_ends_the_gateway():
    config = config_from_dict({"session": {"enabled": False}, "server": {"port": 0}})
    stop, ready, bound, ended = threading.Event(), threading.Event(), [], []

    def gateway():
        try:
            serve.run(config, None, _Unplugged(), stop, lambda _text: None, ready, bound)
        except serve.BusLost as error:
            ended.append(error)

    thread = threading.Thread(target=gateway, daemon=True)
    thread.start()
    try:
        assert ready.wait(5)
        with socket.create_connection(("127.0.0.1", bound[0]), timeout=5) as conn:
            reader = conn.makefile("rb")
            types = [json.loads(reader.readline())["type"] for _ in range(2)]
        thread.join(5)
        assert types == ["hello", "bus_error"] and ended and not thread.is_alive()
    finally:
        stop.set()


def test_one_gateway_holds_its_port():
    first, second = socket.socket(), socket.socket()
    try:
        serve._listen_alone(first)
        first.bind(("127.0.0.1", 0))
        first.listen(1)
        serve._listen_alone(second)
        with pytest.raises(OSError):
            second.bind(first.getsockname())
            second.listen(1)
    finally:
        first.close()
        second.close()


def test_a_web_request_never_reaches_a_bus_without_a_key():
    config = config_from_dict({"session": {"enabled": False}, "server": {"port": 0}})
    bus, stop, ready, bound = serve.LoopbackBus(), threading.Event(), threading.Event(), []
    thread = threading.Thread(target=serve.run, args=(config, None, bus, stop, lambda _text: None, ready, bound), daemon=True)
    thread.start()
    try:
        assert ready.wait(5)
        with socket.create_connection(("127.0.0.1", bound[0]), timeout=5) as conn:
            conn.sendall(b'POST / HTTP/1.1\r\nHost: localhost\r\n\r\n{"id": 304, "data": "0064"}\n')
            reader = conn.makefile("rb")
            try:
                while reader.readline():
                    pass
            except ConnectionError:
                pass    # closing with unread data resets the connection on some systems
        assert bus.sent == []
    finally:
        stop.set()
        thread.join(5)


def test_the_version_script_moves_the_package_too_and_fails_without_it(tmp_path):
    for name in ("bump_version.py", "pyproject.toml"):
        shutil.copy(ROOT / name, tmp_path / name)
    package = tmp_path / "src" / "urtc_gateway"
    package.mkdir(parents=True)
    shutil.copy(ROOT / "src" / "urtc_gateway" / "__init__.py", package / "__init__.py")
    assert subprocess.run([sys.executable, str(tmp_path / "bump_version.py")], capture_output=True).returncode == 0
    version = next(line for line in (tmp_path / "pyproject.toml").read_text(encoding="utf-8").splitlines() if line.startswith("version"))
    assert f'__version__ = {version.split("=")[1].strip()}' in (package / "__init__.py").read_text(encoding="utf-8")
    (package / "__init__.py").unlink()
    before = (tmp_path / "pyproject.toml").read_bytes()
    assert subprocess.run([sys.executable, str(tmp_path / "bump_version.py")], capture_output=True).returncode == 1
    assert (tmp_path / "pyproject.toml").read_bytes() == before
