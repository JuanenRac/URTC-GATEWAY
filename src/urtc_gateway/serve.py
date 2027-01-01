# =============================================================================
# URTC-GATEWAY - src/urtc_gateway/serve.py
# Copyright (C) 2026 JuanenRac (Electro Hobby 3D) <electrohobby3d@gmail.com>
# GPL-3.0-or-later - see LICENSE
# =============================================================================
"""The ends of the gateway: a TCP port with one JSON object per line towards the network, and a bus port (SLCAN serial adapter, or a loopback).

One peer is served at a time: the robot controller. A second connection waits until the first one closes; a peer that has not proved its key gives the place up
sooner when somebody is waiting. A line longer than ``MAX_LINE`` bytes ends the connection. Nothing here has been run against a real adapter.
"""
from __future__ import annotations

import json
import queue
import re
import select
import socket
import threading
import time
from typing import Any, Protocol

from . import ids
from .config import GatewayConfig
from .gateway import Gateway
from .policy import Limits
from .update_guard import UpdateGuard
from .urtc_protocol import BITRATE as BUS_BITRATE

MAX_LINE = 4096
MAX_SERIAL_LINE = 128    # the longest line of a frame is about 25 characters; more without a line end is noise
SLCAN_ANSWER_S = 0.3     # how long an adapter is given to answer a setup command
SERIAL_WRITE_TIMEOUT_S = 1.0   # a port that takes nothing for this long has failed: the write raises and the bus is said to be lost
MAX_UNPROVED_LOGGED = 5        # refusals of a peer that has not proved its key that are written to the log; the rest are only counted
# "tIIIL" + the data, and after it only the four digits of the time stamp that some adapters add
_SLCAN_FRAME = re.compile(r"t([0-7][0-9A-Fa-f]{2})([0-8])((?:[0-9A-Fa-f]{2}){0,10})")


def _slcan_frame(line: bytes) -> tuple[int, bytes] | None:
    """The identifier and data of a received SLCAN line, or None when it is not a whole standard data frame."""
    match = _SLCAN_FRAME.fullmatch(line.decode("ascii", errors="replace").lstrip("\a\n"))
    if match is None:
        return None
    count, digits = int(match.group(2)), match.group(3)
    if len(digits) not in (2 * count, 2 * count + 4):
        return None   # cut, or run together with another line: it must not be forwarded as a shorter frame
    return int(match.group(1), 16), bytes.fromhex(digits[:2 * count])


class BusLost(OSError):
    """The bus port stopped working (an adapter unplugged): the gateway ends, so that whatever runs it notices and starts it again."""


class Bus(Protocol):
    def send(self, can_id: int, data: bytes) -> None: ...
    def recv(self, timeout: float) -> tuple[int, bytes] | None: ...
    def close(self) -> None: ...


class LoopbackBus:
    """A bus with nothing on it: what is sent is kept for the caller and what the caller injects is received. For tests and for a dry run."""

    def __init__(self) -> None:
        self.sent: list[tuple[int, bytes]] = []
        self._inbox: queue.Queue[tuple[int, bytes]] = queue.Queue()

    def send(self, can_id: int, data: bytes) -> None:
        self.sent.append((can_id, bytes(data)))

    def inject(self, can_id: int, data: bytes) -> None:
        self._inbox.put((can_id, bytes(data)))

    def recv(self, timeout: float) -> tuple[int, bytes] | None:
        try:
            return self._inbox.get(timeout=timeout)
        except queue.Empty:
            return None

    def discard_pending(self) -> None:
        """Forget the frames injected and not received yet."""
        while True:
            try:
                self._inbox.get_nowait()
            except queue.Empty:
                return

    def close(self) -> None:
        pass


class SerialSlcanBus:
    """An SLCAN adapter on a serial port (needs the pyserial package). Standard frames only."""

    BITRATE_CODES = {10000: "S0", 20000: "S1", 50000: "S2", 100000: "S3", 125000: "S4", 250000: "S5", 500000: "S6", 800000: "S7", 1000000: "S8"}
    _refusals = 0

    def __init__(self, port: str, bitrate: int = BUS_BITRATE, baudrate: int = 115200) -> None:
        try:
            import serial  # noqa: PLC0415
        except ImportError as error:
            raise RuntimeError("the serial bus needs the pyserial package (pip install pyserial)") from error
        if bitrate not in self.BITRATE_CODES:
            raise ValueError(f"bit rate {bitrate} is not one an SLCAN adapter takes")
        if "://" in port:  # a pyserial URL such as socket://127.0.0.1:7777: the virtual board of URTC-COMMON, or a serial server
            self._port = serial.serial_for_url(port, baudrate=baudrate, timeout=0.05, write_timeout=SERIAL_WRITE_TIMEOUT_S)
        else:
            self._port = serial.Serial(port, baudrate, timeout=0.05, write_timeout=SERIAL_WRITE_TIMEOUT_S)
        self._buffer = b""
        self._refusals = 0        # BEL answers of the adapter: orders it did not put on the bus
        self._lock = threading.Lock()
        self._port.write(b"C\r")        # an adapter that was closed already may answer this with an error: that is fine
        self._answer()
        reset = getattr(self._port, "reset_input_buffer", None)
        if reset is not None:
            reset()
        for command, what in ((self.BITRATE_CODES[bitrate], f"the bit rate {bitrate}"), ("O", "to open the channel")):
            self._port.write(command.encode("ascii") + b"\r")
            if self._answer() == b"\a":
                self._port.close()
                raise RuntimeError(f"the adapter on {port} refused {what} (it answered an error to {command!r}): it would go on with whatever it had before")

    def _answer(self) -> bytes:
        """The end of the answer of the adapter to a setup command: carriage return (done), BEL (refused), or nothing when it says neither in time (some
        adapters and the virtual board stay silent). One byte at a time, so nothing that follows the answer is taken."""
        deadline = time.monotonic() + SLCAN_ANSWER_S
        while time.monotonic() < deadline:
            byte = self._port.read(1)
            if byte in (b"\r", b"\a"):
                return byte
            if not byte:
                time.sleep(0.01)      # a port that does not block on an empty read must not turn the wait into a busy loop
        return b""

    def send(self, can_id: int, data: bytes) -> None:
        line = f"t{can_id:03X}{len(data)}{data.hex().upper()}\r".encode("ascii")
        with self._lock:
            self._port.write(line)

    def recv(self, timeout: float) -> tuple[int, bytes] | None:
        deadline = time.monotonic() + timeout
        while True:
            while b"\r" in self._buffer:       # what already arrived goes out first, so a busy bus does not pile up here
                line, _, self._buffer = self._buffer.partition(b"\r")
                frame = _slcan_frame(line)
                if frame is not None:
                    return frame
            if len(self._buffer) > MAX_SERIAL_LINE:
                self._buffer = b""
            if time.monotonic() >= deadline:
                return None
            chunk = self._port.read(64)
            self._refusals += chunk.count(b"\a")
            self._buffer += chunk.replace(b"\a", b"")

    def take_refusals(self) -> int:
        """How many frames the adapter refused since the last call."""
        count, self._refusals = self._refusals, 0
        return count

    def check(self) -> None:
        """Raise OSError when the port is gone (looked at while no peer is connected and nothing is read)."""
        getattr(self._port, "in_waiting", 0)

    def discard_pending(self) -> None:
        """Forget what the adapter delivered while nobody was connected (the bus is not read between two peers), so that a new peer is not handed old frames as current ones."""
        self._buffer = b""
        self._refusals = 0
        try:
            reset = getattr(self._port, "reset_input_buffer", None)
            if reset is not None:
                reset()
            else:
                while getattr(self._port, "in_waiting", 0) > 0:
                    self._port.read(self._port.in_waiting)
        except OSError:
            pass    # an adapter that is gone is reported by the first read of the connection

    def close(self) -> None:
        try:
            self._port.write(b"C\r")
        finally:
            self._port.close()


POLL_S = 0.2


def _send_all(conn: socket.socket, payload: bytes, limit_s: float) -> None:
    """Write all of ``payload``; raise ``TimeoutError`` when the peer lets it take longer than ``limit_s`` seconds (0 = no limit)."""
    if not hasattr(conn, "send"):
        conn.sendall(payload)
        return
    deadline = time.monotonic() + limit_s if limit_s > 0 else None
    view = memoryview(payload)
    while view:
        try:
            sent = conn.send(view)
        except TimeoutError:
            if deadline is not None and time.monotonic() >= deadline:
                raise
            continue
        view = view[sent:]


def _lines(conn: socket.socket, stop: threading.Event, give_up=lambda: False):
    buffer = b""
    conn.settimeout(POLL_S)
    while not stop.is_set() and not give_up():
        try:
            chunk = conn.recv(1024)
        except TimeoutError:
            continue
        except OSError:
            return
        if not chunk:
            return
        buffer += chunk
        while b"\n" in buffer:
            line, _, buffer = buffer.partition(b"\n")
            if len(line) > MAX_LINE:    # its end may arrive in the same piece that takes it past the limit
                return
            yield line
        if len(buffer) > MAX_LINE:
            return


def _connection_waiting(server: socket.socket) -> bool:
    """True when a connection is waiting to be accepted."""
    try:
        return bool(select.select([server], [], [], 0)[0])
    except (OSError, ValueError, TypeError):
        return False


def _keep_alive(conn: socket.socket, seconds: float) -> None:
    """Ask the system to check a silent connection, so that a peer whose network was cut is noticed. Best effort: a system without one of the knobs keeps its own."""
    if seconds <= 0:
        return
    try:
        conn.setsockopt(socket.SOL_SOCKET, socket.SO_KEEPALIVE, 1)
        idle = max(1, int(seconds))
        for name, value in (("TCP_KEEPIDLE", idle), ("TCP_KEEPINTVL", max(1, idle // 3)), ("TCP_KEEPCNT", 3)):
            if hasattr(socket, name):
                conn.setsockopt(socket.IPPROTO_TCP, getattr(socket, name), value)
    except (OSError, AttributeError):
        pass


def _switch_off(bus: Bus, log, keep_magnet: bool = False) -> None:
    """Send every "off" (but that of the electromagnet, with ``keep_magnet``); one that fails never stops the others."""
    failed = 0
    for can_id, data in ids.safe_off_frames(keep_magnet):
        try:
            bus.send(can_id, data)
        except OSError:
            failed += 1
    log(f"outputs told to switch off ({failed} frames could not be sent)")


def serve_connection(conn: socket.socket, gateway: Gateway, bus: Bus, stop: threading.Event, log=lambda text: None, waiting=lambda: False,
                     bus_lost: threading.Event | None = None) -> None:
    """Serve one peer until it closes, or the stop event is set. The bus reader runs beside the line reader. ``waiting()`` says whether another connection wants the place.
    ``bus_lost`` is set, and the peer told, when the bus port stops working."""
    lost = bus_lost if bus_lost is not None else threading.Event()
    send_lock = threading.Lock()
    config = getattr(gateway, "config", None)
    send_limit = float(getattr(getattr(config, "server", None), "send_timeout_s", 0.0))
    sessions_on = bool(getattr(getattr(config, "session", None), "enabled", False))
    auth_limit = float(getattr(getattr(config, "server", None), "auth_timeout_s", 0.0)) if sessions_on else 0.0
    waiting_limit = float(getattr(getattr(config, "server", None), "auth_timeout_waiting_s", 0.0)) if sessions_on else 0.0
    report_every = float(getattr(getattr(config, "bus_health", None), "report_every_s", 0.0))
    report_to_peer = bool(getattr(getattr(config, "bus_health", None), "report_to_peer", False))
    server_options = getattr(config, "server", None)
    _keep_alive(conn, float(getattr(server_options, "keepalive_s", 0.0)))
    idle_waiting_limit = float(getattr(server_options, "idle_timeout_waiting_s", 0.0))
    safe_off = bool(getattr(server_options, "safe_off_on_peer_loss", False))
    keep_magnet = bool(getattr(server_options, "keep_magnet_on_peer_loss", True))
    actuators: frozenset[int] = getattr(getattr(gateway, "policy", None), "actuators", frozenset())
    commanded = False               # this peer sent something that moves, heats or switches an output
    unproved_refusals = 0
    conn.settimeout(POLL_S)         # a write is attempted in short steps, so that a peer that stops reading is noticed after ``send_limit``
    idle_limit = float(getattr(getattr(config, "server", None), "idle_timeout_s", 0.0))
    started = time.monotonic()
    last_heard = [started]          # when the peer last sent a line
    queue_size = max(0, int(getattr(getattr(config, "server", None), "send_queue", 0)))
    outbox: queue.Queue[dict[str, Any]] = queue.Queue(maxsize=queue_size)    # not used when queue_size is 0
    done = threading.Event()

    def write(message: dict[str, Any]) -> None:
        with send_lock:
            _send_all(conn, json.dumps(message, separators=(",", ":")).encode("utf-8") + b"\n", send_limit)

    def enqueue(message: dict[str, Any]) -> None:
        """Queue a frame for the writer; when the queue is full the oldest frame goes, and the drop is counted as ``out_slow_peer``."""
        while True:
            try:
                outbox.put_nowait(message)
                return
            except queue.Full:
                try:
                    outbox.get_nowait()
                except queue.Empty:
                    continue
                stats = getattr(gateway, "stats", None)
                if stats is not None:
                    stats.refused["out_slow_peer"] += 1

    def to_network(message: dict[str, Any]) -> None:
        # Messages of control (the greeting, a refusal, an answer) are written at once; frames of the bus go through the queue when there is one, so a peer that reads
        # slowly costs frames (counted) and not the bus reader. The writer holds the same lock, so a line is never written in pieces among others.
        if queue_size > 0 and message.get("type") == "frame":
            enqueue(message)
        else:
            write(message)

    gateway.to_network = to_network
    try:
        to_network(gateway.hello())
    except OSError as error:
        log(f"peer lost before it was greeted: {error.__class__.__name__}")   # one bad peer must not end the gateway
        return

    def writer() -> None:
        while not done.is_set() and not stop.is_set():
            try:
                message = outbox.get(timeout=0.1)
            except queue.Empty:
                continue
            try:
                write(message)
            except OSError as error:
                log(f"peer lost while writing to it: {error.__class__.__name__}")
                done.set()      # as for the bus reader: the connection cannot go on, and the line reader gives up too
                return

    reported: list[str] = []

    def report_bus() -> None:
        """Say the warnings of the bus while the connection lasts, each time they change. Looking takes nothing away from the summary at the end."""
        codes = gateway.bus_warnings(consume=False)
        if codes == reported:
            return
        reported[:] = codes
        log("bus warnings: " + (", ".join(codes) if codes else "none any more"))
        if report_to_peer and gateway.authenticated:
            to_network({"type": "bus_warnings", "warnings": codes})

    def bus_reader() -> None:
        next_report = time.monotonic() + report_every
        while not done.is_set() and not stop.is_set():
            if report_every > 0 and time.monotonic() >= next_report:
                next_report = time.monotonic() + report_every
                try:
                    report_bus()
                except OSError as error:
                    log(f"peer lost while writing to it: {error.__class__.__name__}")
                    done.set()
                    return
            try:
                frame = bus.recv(0.1)
            except OSError as error:       # the adapter was unplugged or its port failed
                bus_failed(error)
                return
            take = getattr(bus, "take_refusals", None)
            refused = take() if take is not None else 0
            if refused:
                stats = getattr(gateway, "stats", None)
                if stats is not None:
                    stats.refused["adapter_refused"] += refused
                log(f"the adapter refused {refused} frame(s): they did not reach the bus")
                if getattr(gateway, "authenticated", True):
                    try:
                        to_network({"type": "adapter_refused", "count": refused})
                    except OSError:
                        done.set()
                        return
            if frame is not None:
                try:
                    gateway.from_bus(*frame)
                except OSError as error:
                    log(f"peer lost while writing to it: {error.__class__.__name__}")
                    done.set()      # the connection cannot go on without its bus reader: the line reader gives up too
                    return

    def bus_failed(error: OSError) -> None:
        lost.set()
        log(f"the bus failed: {error.__class__.__name__}; the connection ends and the gateway stops")
        try:
            write({"type": "bus_error"})
        except OSError:
            pass    # the peer is gone too: the log and the exit code still say it
        done.set()

    reader = threading.Thread(target=bus_reader, daemon=True, name="urtc-gateway-bus")
    reader.start()
    emitter = threading.Thread(target=writer, daemon=True, name="urtc-gateway-writer")
    if queue_size > 0:
        emitter.start()
    try:
        def give_up() -> bool:
            if done.is_set():
                return True
            if auth_limit > 0 and not getattr(gateway, "authenticated", True) and time.monotonic() - started >= auth_limit:
                log(f"peer disconnected: it did not prove its key within {auth_limit:g} s")
                return True
            if waiting_limit > 0 and not getattr(gateway, "authenticated", True) and time.monotonic() - started >= waiting_limit and waiting():
                log(f"peer disconnected: it did not prove its key within {waiting_limit:g} s and another connection is waiting")
                return True
            if idle_limit > 0 and time.monotonic() - last_heard[0] >= idle_limit:
                log(f"peer disconnected: it sent nothing for {idle_limit:g} s")
                return True
            if idle_waiting_limit > 0 and time.monotonic() - last_heard[0] >= idle_waiting_limit and waiting():
                log(f"peer disconnected: it sent nothing for {idle_waiting_limit:g} s and another connection is waiting")
                return True
            return False

        for raw in _lines(conn, stop, give_up):
            last_heard[0] = time.monotonic()
            try:
                message = json.loads(raw.decode("utf-8"))
            except (ValueError, RecursionError):   # a very deeply nested line raises the second one on some versions of Python
                message = "not json"          # the gateway refuses anything that is not a JSON object, and counts it
            if isinstance(message, dict) and message.get("type") == "auth":
                decision = gateway.authenticate(message)
                if decision:
                    to_network({"type": "authenticated"})
                else:
                    log(f"refused {decision.code}: {decision.detail}")
                    to_network({"type": "refused", "code": decision.code})
                continue
            if isinstance(message, dict) and message.get("type") == "status" and "id" not in message:
                if sessions_on and not getattr(gateway, "authenticated", True):
                    to_network({"type": "refused", "code": "auth_missing"})     # nothing of the bus is said to a peer that has not proved its key
                else:
                    to_network({"type": "status", "bus": "lost" if lost.is_set() else "open", **gateway.summary()})
                continue
            # Until a peer has proved a key, one line that is not of this protocol ends the connection: the request of a web page starts with lines
            # of text, and its body would otherwise reach the bus when there is no key.
            foreign = not isinstance(message, dict) and (not sessions_on or not getattr(gateway, "authenticated", True))
            if isinstance(message, dict) and message.get("type") == "ping" and "id" not in message:
                to_network({"type": "pong"})  # a sign of life of a peer that has nothing to send
                continue
            try:
                decision = gateway.from_network(message)
            except OSError as error:       # the only thing that writes here is the bus
                bus_failed(error)
                break
            # an order of all zeros is an "off": only one that asks for something leaves an output to look after
            if decision and message.get("id") in actuators and any(bytes.fromhex(message.get("data", ""))):
                commanded = True
            if not decision:
                if sessions_on and not getattr(gateway, "authenticated", True):
                    unproved_refusals += 1
                if unproved_refusals <= MAX_UNPROVED_LOGGED or getattr(gateway, "authenticated", True):
                    log(f"refused {decision.code}: {decision.detail}")
                elif unproved_refusals == MAX_UNPROVED_LOGGED + 1:
                    log("further refusals of this peer, which has not proved its key, are counted and not written")
                to_network({"type": "refused", "code": decision.code})
            if foreign:
                log("peer disconnected: it sent a line that is not of this protocol")
                break
    except OSError as error:
        log(f"peer lost: {error.__class__.__name__}")      # only this connection ends; the gateway goes on to the next peer
    finally:
        done.set()
        # Also when the gateway is stopping: what has no watchdog in the firmware would stay on with nobody to switch it off.
        if safe_off and commanded:
            _switch_off(bus, log, keep_magnet)
        reader.join(timeout=1.0)
        if queue_size > 0:
            emitter.join(timeout=1.0)


def _listen_alone(server: socket.socket) -> None:
    """On Windows ``SO_REUSEADDR`` lets a second program listen on the same port; ``SO_EXCLUSIVEADDRUSE`` is what keeps it for one. Elsewhere it only
    lets a restart take the port again at once."""
    exclusive = getattr(socket, "SO_EXCLUSIVEADDRUSE", None)
    server.setsockopt(socket.SOL_SOCKET, exclusive if exclusive is not None else socket.SO_REUSEADDR, 1)


def run(config: GatewayConfig, keys: dict[str, bytes] | None, bus: Bus, stop: threading.Event, log=print,
        ready: threading.Event | None = None, bound: list | None = None) -> None:
    """Listen and serve peers one after the other until ``stop`` is set."""
    server = socket.socket(socket.AF_INET6 if ":" in config.server.host else socket.AF_INET, socket.SOCK_STREAM)
    _listen_alone(server)
    server.bind((config.server.host, config.server.port))
    server.listen(4)       # a few may wait for the place; who holds it without a key gives it up after auth_timeout_waiting_s
    server.settimeout(0.2)
    log(f"listening on {config.server.host} port {server.getsockname()[1]}")
    if bound is not None:
        bound.append(server.getsockname()[1])
    if ready is not None:
        ready.set()
    dropped = 0
    images = config.update_image
    # one for all the connections: an update the board is in does not end with the peer, nor, with a state file, with this process
    guard = UpdateGuard(images.header, images.state_file if images.remember_refused else None, log)
    limits = Limits(config)     # one for all the connections too: a peer that connects again does not get a new burst
    if guard.refused_kinds():
        log("still refused from before the restart, until a new start frame: " + ", ".join(guard.refused_kinds()) + " update")
    try:
        bus_lost = threading.Event()
        check = getattr(bus, "check", None)
        while not stop.is_set():
            if bus_lost.is_set():
                raise BusLost("the bus port stopped working")
            try:
                conn, address = server.accept()
            except TimeoutError:
                if check is not None:
                    try:
                        check()
                    except OSError as error:
                        raise BusLost(f"the bus port stopped working: {error.__class__.__name__}") from error
                continue
            except OSError as error:
                # A failed accept (no free descriptors, a connection reset before it was taken) must not end the service.
                dropped += 1
                log(f"accept failed ({error.__class__.__name__}); {dropped} connections dropped")
                stop.wait(0.2)
                continue
            log(f"peer connected from {address[0]}")
            discard = getattr(bus, "discard_pending", None)
            if discard is not None:
                discard()       # what the bus carried while nobody was connected is old: the new peer sees only what comes after it
            gateway = Gateway(config, keys, bus.send, lambda m: None, time.monotonic, guard, limits)
            try:
                with conn:
                    serve_connection(conn, gateway, bus, stop, log, lambda: _connection_waiting(server), bus_lost)
            except OSError as error:
                dropped += 1
                log(f"connection ended by {error.__class__.__name__}; {dropped} connections dropped")
            log("peer closed; " + json.dumps({**gateway.summary(), "connections_dropped": dropped}))
    finally:
        server.close()
