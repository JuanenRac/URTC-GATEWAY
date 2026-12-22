# =============================================================================
# URTC-GATEWAY - tests/test_waiting_peers_and_adapter_answers.py
# Copyright (C) 2026 JuanenRac (Electro Hobby 3D) <electrohobby3d@gmail.com>
# GPL-3.0-or-later - see LICENSE
# =============================================================================
"""A peer that never proves its key cannot keep the place while others wait; a refused frame spends no token; the warnings of the bus are said during the
connection; an adapter that refuses a setup command is noticed; and who can read the key file is checked on Windows too. No hardware: loopback and fake ports."""
from __future__ import annotations

import os
import socket
import sys
import threading
import time
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from urtc_gateway import bus_health, serve, session  # noqa: E402
from urtc_gateway.config import config_from_dict, warnings  # noqa: E402
from urtc_gateway.gateway import Gateway  # noqa: E402
from urtc_gateway.ratelimit import RateLimiter  # noqa: E402

KEY = b"k" * 32


def running(config, bus):
    stop, ready, bound, lines = threading.Event(), threading.Event(), [], []
    thread = threading.Thread(target=serve.run, args=(config, {"op": KEY}, bus, stop), kwargs={"log": lines.append, "ready": ready, "bound": bound}, daemon=True)
    thread.start()
    assert ready.wait(5)
    return bound[0], stop, thread, lines


def greeted(port, timeout=8.0):
    conn = socket.create_connection(("127.0.0.1", port))
    conn.settimeout(timeout)
    assert b'"hello"' in conn.recv(4096)
    return conn


def test_a_peer_without_a_key_gives_the_place_up_when_another_one_waits():
    config = config_from_dict({"server": {"port": 0, "auth_timeout_s": 60, "auth_timeout_waiting_s": 0.4}})
    port, stop, thread, lines = running(config, serve.LoopbackBus())
    try:
        squatter = greeted(port)
        started = time.monotonic()
        legitimate = greeted(port)
        assert time.monotonic() - started < 5
        assert squatter.recv(4096) == b""
        assert any("another connection is waiting" in line for line in lines)
        legitimate.close()
        squatter.close()
    finally:
        stop.set()
        thread.join(3)


def test_alone_a_peer_keeps_the_whole_authentication_deadline():
    config = config_from_dict({"server": {"port": 0, "auth_timeout_s": 60, "auth_timeout_waiting_s": 0.2}})
    port, stop, thread, lines = running(config, serve.LoopbackBus())
    try:
        alone = greeted(port)
        alone.settimeout(1.0)
        with pytest.raises(TimeoutError):
            alone.recv(4096)
        assert not any("disconnected" in line for line in lines)
        alone.close()
    finally:
        stop.set()
        thread.join(3)


def test_the_shorter_deadline_is_on_by_default_and_switching_it_off_is_said():
    assert config_from_dict({}).server.auth_timeout_waiting_s == 3.0
    assert any("shorter authentication deadline is OFF" in w for w in warnings(config_from_dict({"server": {"auth_timeout_waiting_s": 0}})))


def test_a_frame_the_link_cannot_take_costs_its_identifier_nothing():
    limiter = RateLimiter(global_hz=0.001, global_burst=1, per_id_hz=0.001, per_id_burst=2)
    assert limiter.allow(0x120, 0.0) is True
    assert limiter.allow(0x130, 0.0) is False
    assert limiter.buckets[0x130].tokens == 2.0


def test_the_warnings_of_the_bus_are_said_while_the_connection_lasts(monkeypatch):
    monkeypatch.setattr(Gateway, "bus_warnings", lambda self, heads_on_bus=(), consume=True: [bus_health.BUS_ERRORS])
    config = config_from_dict({"session": {"enabled": False}, "server": {"port": 0}, "bus_health": {"report_every_s": 0.2, "report_to_peer": True}})
    port, stop, thread, lines = running(config, serve.LoopbackBus())
    try:
        conn = greeted(port)
        received = b""
        while b'"bus_warnings"' not in received:
            received += conn.recv(4096)
        time.sleep(0.7)
        assert [line for line in lines if line.startswith("bus warnings:")] == ["bus warnings: " + bus_health.BUS_ERRORS]   # said once, not every time it is looked at
        conn.close()
    finally:
        stop.set()
        thread.join(3)


def test_looking_at_the_warnings_takes_no_frame_away():
    gateway = Gateway(config_from_dict({"session": {"enabled": False}}), None, lambda i, d: None, lambda m: None, time.monotonic)
    gateway.health_frames.append(b"\x00" * 8)
    gateway.bus_warnings(consume=False)
    gateway.summary()
    assert len(gateway.health_frames) == 1
    gateway.bus_warnings()
    assert len(gateway.health_frames) == 0


def test_the_report_is_not_sent_to_the_peer_unless_asked():
    options = config_from_dict({}).bus_health
    assert options.report_every_s == 10.0 and options.report_to_peer is False


class AnsweringPort:
    """A serial port that answers each command with the byte given for it."""

    answers: dict[bytes, bytes] = {}

    def __init__(self, *args, **kwargs):
        self.pending = b""
        self.closed = False

    def write(self, data):
        self.pending += self.answers.get(bytes(data), b"\r")

    def read(self, size):
        out, self.pending = self.pending[:size], self.pending[size:]
        return out

    def close(self):
        self.closed = True


@pytest.fixture
def fake_serial(monkeypatch):
    module = type(sys)("serial")
    module.Serial = AnsweringPort
    module.serial_for_url = AnsweringPort
    monkeypatch.setitem(sys.modules, "serial", module)
    monkeypatch.setattr(AnsweringPort, "answers", {})
    monkeypatch.setattr(serve, "SLCAN_ANSWER_S", 0.05)
    return AnsweringPort


@pytest.mark.parametrize("command, what", [(b"S8\r", "bit rate"), (b"O\r", "open the channel")])
def test_an_adapter_that_refuses_a_setup_command_stops_the_start(fake_serial, command, what):
    fake_serial.answers = {command: b"\a"}
    with pytest.raises(RuntimeError, match=what):
        serve.SerialSlcanBus("COM9", bitrate=1000000)


def test_an_error_to_the_first_close_and_a_silent_adapter_are_accepted(fake_serial):
    fake_serial.answers = {b"C\r": b"\a"}
    serve.SerialSlcanBus("COM9")
    fake_serial.answers = {b"C\r": b"", b"S8\r": b"", b"O\r": b""}
    serve.SerialSlcanBus("COM9", bitrate=1000000)


@pytest.mark.parametrize("sddl, others", [
    ("D:PAI(A;;FA;;;SY)(A;;FA;;;BA)(A;;FA;;;S-1-5-21-1-2-3-1001)", False),
    ("D:AI(A;ID;FA;;;SY)(A;ID;0x1200a9;;;BU)", True),
    ("D:(A;;FR;;;WD)", True),
    ("D:(A;;FW;;;WD)", False),               # may write, may not read
    ("D:(D;;FA;;;WD)(A;;FA;;;SY)", False),
    ("D:(A;OICIIO;GA;;;AU)(A;;FA;;;SY)", False),   # only for what is created inside
    ("D:NO_ACCESS_CONTROL", True),
    ("O:BAG:SY", True),
])
def test_the_access_list_of_windows_is_read_for_the_groups_of_other_people(sddl, others):
    assert session.sddl_lets_others_read(sddl) is others


@pytest.mark.skipif(os.name != "nt", reason="the access lists of Windows")
def test_on_windows_a_file_that_everyone_may_read_is_noticed(tmp_path):
    import subprocess

    path = tmp_path / "keys.txt"
    session.write_new_key_file(path, ["a"])
    subprocess.run(["icacls", str(path), "/grant", "*S-1-1-0:(R)"], check=True, capture_output=True)
    assert session.key_file_is_private(path) is False


def test_an_entry_of_the_access_list_that_is_cut_short_is_ignored():
    from urtc_gateway import session

    assert session.sddl_lets_others_read("D:(A;;GR;;WD)") is False
