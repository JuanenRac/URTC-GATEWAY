# =============================================================================
# URTC-GATEWAY - src/urtc_gateway/config.py
# Copyright (C) 2026 JuanenRac (Electro Hobby 3D) <electrohobby3d@gmail.com>
# GPL-3.0-or-later - see LICENSE
# =============================================================================
"""The options of the gateway. Every protection can be switched on and off, from the file and from the command line.

All protections are ON by default. Switching one off is allowed (an installation may have its own reasons), and every protection
that is off, or loosened, is listed by :func:`warnings` so that the program says it at start and in the ``policy`` command.
"""
from __future__ import annotations

import json
import math
import re
from dataclasses import dataclass, field, fields
from pathlib import Path
from typing import Any

SCHEMA = 1


class ConfigError(ValueError):
    """The configuration file is not valid."""


@dataclass
class WhitelistOptions:
    enabled: bool = True                      # only the identifiers of the specification a host sends cross to the bus
    unlock_dangerous: bool = False            # also let the dangerous ones (bootloader, persistent settings) cross
    extra_allow: list[int] = field(default_factory=list)   # identifiers added to the list
    deny: list[int] = field(default_factory=list)          # identifiers removed from the list, whatever the rest says
    allow_actuators: bool = True              # every peer may send the commands that move, heat or switch an output (true = as before); false = only the peers below
    actuator_peers: list[str] = field(default_factory=list)  # with allow_actuators false: the names (from the key file) that may still send them


@dataclass
class PayloadOptions:
    enabled: bool = True                      # the length and the values of a frame must be those the specification allows


@dataclass
class RateOptions:
    enabled: bool = True
    per_id_hz: float = 20.0                   # a command with a watchdog is repeated about every 150 ms: 20 per second is plenty
    per_id_burst: float = 10.0
    global_hz: float = 200.0
    global_burst: float = 50.0
    dangerous_hz: float = 1.0                 # the limit of an unlocked dangerous identifier
    dangerous_burst: float = 2.0
    off_hz: float = 20.0                      # a reserve, per identifier, for the orders that switch off or stop when the rest of the budget is used up (0 = no reserve)
    off_burst: float = 10.0
    overrides: dict[str, list[float]] = field(default_factory=dict)   # "0x160": [rate, burst]


@dataclass
class SessionOptions:
    enabled: bool = True                      # a peer must prove it holds a key
    key_file: str = ""


@dataclass
class OutboundOptions:
    enabled: bool = True                      # only what a board sends goes towards the network
    rate_hz: float = 500.0                    # frames per second towards the network (0 = no limit)


@dataclass
class UpdateImageOptions:
    header: str = "warn"                      # what to do with an update whose image has no header inside it: accept, warn (the default) or require. A header that is there is always checked
    remember_refused: bool = True             # a refused update is written to a state file and stays refused after a restart of the gateway, until a new start frame
    state_file: str = ""                      # that file ("" = one per bus in the .urtc-gateway folder of the home folder; none for the loopback bus)


@dataclass
class BusHealthOptions:
    tec_warn: int = 96                        # a transmit error counter of a head at or above this is a symptom of a bus in trouble (1 to 255)
    rec_warn: int = 96                        # the same for the receive error counter
    bus_off_warn: int = 1                     # the number of bus-offs of a head from which the bus is said to be in trouble
    legacy_heads: list[str] = field(default_factory=list)   # names or serial numbers of the heads built for 500 kbit/s
    report_every_s: float = 10.0              # during a connection the warnings are looked at this often and written to the log when they change (0 = only when the connection closes)
    report_to_peer: bool = False              # also send them to the peer, as {"type": "bus_warnings", "warnings": [...]}, once it has proved its key


@dataclass
class ServerOptions:
    host: str = "127.0.0.1"
    port: int = 8765
    allow_open_network: bool = False          # listen on a non-local address even without a session key
    send_timeout_s: float = 30.0              # a message towards the peer that cannot be written for this long ends the connection (0 = no limit)
    auth_timeout_s: float = 30.0              # with sessions: a peer that has not sent one valid message by then is disconnected (0 = no limit)
    auth_timeout_waiting_s: float = 3.0       # with sessions: the same, but shorter, while another connection is waiting for the place (0 = only auth_timeout_s)
    idle_timeout_s: float = 0.0               # a peer that has sent nothing for this long is disconnected (0 = no limit, as before)
    idle_timeout_waiting_s: float = 15.0      # the same, while another connection is waiting for the place (0 = only idle_timeout_s); a peer that only listens sends {"type":"ping"}
    keepalive_s: float = 10.0                 # seconds of silence before the system asks whether the peer is still there, so that a cut network is noticed (0 = not asked)
    safe_off_on_peer_loss: bool = True        # when a peer that commanded an output leaves, or the gateway stops, send the "off" of every output
    keep_magnet_on_peer_loss: bool = True     # that switch-off leaves the electromagnet as it is, so that the part it holds is not dropped (false = released too)
    forward_bus_before_auth: bool = False     # with sessions: frames of the bus go to a peer only after it proved its key (true = from the start, as before)
    send_queue: int = 0                       # frames of the bus wait in a queue of this size for a writer of their own (0 = written at once by the bus reader, as before); when it is full the oldest frame is dropped and counted


@dataclass
class GatewayConfig:
    whitelist: WhitelistOptions = field(default_factory=WhitelistOptions)
    payload: PayloadOptions = field(default_factory=PayloadOptions)
    rate: RateOptions = field(default_factory=RateOptions)
    session: SessionOptions = field(default_factory=SessionOptions)
    outbound: OutboundOptions = field(default_factory=OutboundOptions)
    server: ServerOptions = field(default_factory=ServerOptions)
    update_image: UpdateImageOptions = field(default_factory=UpdateImageOptions)
    bus_health: BusHealthOptions = field(default_factory=BusHealthOptions)


_SECTIONS = {f.name: f.type for f in fields(GatewayConfig)}
_CLASSES = {"whitelist": WhitelistOptions, "payload": PayloadOptions, "rate": RateOptions, "session": SessionOptions, "outbound": OutboundOptions, "server": ServerOptions,
            "update_image": UpdateImageOptions, "bus_health": BusHealthOptions}


def _finite(value: float) -> bool:
    """False for infinity, not-a-number and a whole number too large to be used as a float (JSON allows any size)."""
    try:
        return math.isfinite(value)
    except OverflowError:
        return False


_ID_TEXT = re.compile(r"0[xX][0-9A-Fa-f]+|[0-9]+")


def _id(value: Any, where: str) -> int:
    if isinstance(value, str):
        try:
            if _ID_TEXT.fullmatch(value) is None:      # int() alone also takes "1_0", "+5", spaces and the digits of other scripts
                raise ValueError(value)
            value = int(value, 0)
        except ValueError:
            raise ConfigError(f"{where}: {value!r} is not an identifier") from None
    if isinstance(value, bool) or not isinstance(value, int) or not 0 <= value <= 0x7FF:
        raise ConfigError(f"{where}: an identifier is a number from 0 to 0x7FF")
    return value


def config_from_dict(data: Any) -> GatewayConfig:
    if not isinstance(data, dict):
        raise ConfigError("the configuration must be a JSON object")
    unknown = set(data) - set(_CLASSES) - {"schema"}
    if unknown:
        raise ConfigError(f"unknown section(s): {', '.join(sorted(unknown))}")
    if "schema" in data and data["schema"] != SCHEMA:
        raise ConfigError(f"schema must be {SCHEMA}")
    config = GatewayConfig()
    for name, cls in _CLASSES.items():
        raw = data.get(name)
        if raw is None:
            continue
        if not isinstance(raw, dict):
            raise ConfigError(f"{name} must be an object")
        known = {f.name: f for f in fields(cls)}
        extra = set(raw) - set(known)
        if extra:
            raise ConfigError(f"{name}: unknown option(s): {', '.join(sorted(extra))}")
        section = getattr(config, name)
        for key, value in raw.items():
            default = getattr(section, key)
            if isinstance(default, bool):
                if not isinstance(value, bool):
                    raise ConfigError(f"{name}.{key} must be true or false")
            elif isinstance(default, (int, float)):
                if isinstance(value, bool) or not isinstance(value, (int, float)):
                    raise ConfigError(f"{name}.{key} must be a number")
                if not _finite(value):
                    raise ConfigError(f"{name}.{key} must be a finite number")
                if key.endswith("_burst") and value < 1:
                    raise ConfigError(f"{name}.{key} must be at least 1")
                if key == "dangerous_hz" and value <= 0:
                    raise ConfigError(f"{name}.{key} must be more than 0")
                if key == "port" and isinstance(value, float):
                    raise ConfigError("server.port must be a whole number")
                if key.endswith(("_hz", "_burst", "_s")) and value < 0:
                    raise ConfigError(f"{name}.{key} must not be negative")
                if key == "send_queue" and (isinstance(value, float) or value < 0):
                    raise ConfigError("server.send_queue must be a whole number, 0 or more")
                if key == "port" and not 0 <= value <= 65535:
                    raise ConfigError("server.port must be 0 (the system chooses) to 65535")
                if name == "bus_health" and key != "report_every_s" and (isinstance(value, float) or not 1 <= value <= 255):
                    raise ConfigError(f"bus_health.{key} must be a whole number from 1 to 255")
            elif isinstance(default, str):
                if not isinstance(value, str):
                    raise ConfigError(f"{name}.{key} must be text")
                if name == "update_image" and key == "header" and value not in ("accept", "warn", "require"):
                    raise ConfigError("update_image.header must be accept, warn or require")
            elif key == "actuator_peers":
                if not isinstance(value, list) or not all(isinstance(v, str) and v for v in value):
                    raise ConfigError("whitelist.actuator_peers must be a list of peer names")
                value = list(value)
            elif key == "legacy_heads":
                if not isinstance(value, list) or not all(isinstance(v, (str, int)) and not isinstance(v, bool) for v in value):
                    raise ConfigError("bus_health.legacy_heads must be a list of names or serial numbers")
                value = [str(v) for v in value]
            elif key in ("extra_allow", "deny"):
                if not isinstance(value, list):
                    raise ConfigError(f"{name}.{key} must be a list of identifiers")
                value = [_id(v, f"{name}.{key}") for v in value]
            elif key == "overrides":
                if not isinstance(value, dict):
                    raise ConfigError("rate.overrides must be an object")
                cleaned = {}
                for k, v in value.items():
                    ident = _id(k, "rate.overrides")
                    numbers = isinstance(v, list) and len(v) == 2 and all(isinstance(x, (int, float)) and not isinstance(x, bool) and _finite(x) for x in v)
                    if not (numbers and v[0] > 0 and v[1] >= 1):
                        raise ConfigError(f"rate.overrides[{k}] must be [rate, burst], both positive: a burst of at least 1")
                    cleaned[f"0x{ident:03X}"] = [float(v[0]), float(v[1])]
                value = cleaned
            setattr(section, key, value)
    return config


def load_config(path: str | Path) -> GatewayConfig:
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8-sig"))   # an editor on Windows may add a byte-order mark
    except OSError as error:
        raise ConfigError(f"cannot read the configuration: {error}") from error
    except (ValueError, RecursionError) as error:
        raise ConfigError(f"the configuration is not valid JSON: {error}") from error
    return config_from_dict(data)


def config_to_dict(config: GatewayConfig) -> dict[str, Any]:
    out: dict[str, Any] = {"schema": SCHEMA}
    for name in _CLASSES:
        section = getattr(config, name)
        out[name] = {f.name: getattr(section, f.name) for f in fields(section)}
    return out


def warnings(config: GatewayConfig) -> list[str]:
    """One sentence for every protection that is off or loosened."""
    out: list[str] = []
    if not config.session.enabled:
        out.append("session authentication is OFF: any peer that reaches the port can send frames to the bus")
    if not config.whitelist.enabled:
        out.append("the identifier list is OFF: every identifier from the network crosses to the bus, bootloader included")
    elif config.whitelist.unlock_dangerous:
        out.append("dangerous identifiers are UNLOCKED: the bootloader, the slave update and the persistent settings can be reached from the network "
                   "(a firmware update cannot be completed through the gateway: its rate limit drops the data; use the flasher on the bus)")
    if config.whitelist.extra_allow:
        out.append("identifiers added to the list by hand: " + ", ".join(f"0x{i:03X}" for i in config.whitelist.extra_allow))
    if config.whitelist.actuator_peers:
        names = ", ".join(config.whitelist.actuator_peers)
        if config.whitelist.allow_actuators:
            out.append("whitelist.actuator_peers has no effect while whitelist.allow_actuators is true: every peer may send actuator commands")
        elif not config.session.enabled:
            out.append("without session authentication no peer has a proven name: whitelist.actuator_peers lets nobody send actuator commands")
        else:
            out.append("peers allowed to send actuator commands: " + names)
    if not config.payload.enabled:
        out.append("the payload check is OFF: frames with a length or a value the specification refuses are forwarded")
    if not config.rate.enabled:
        out.append("the rate limit is OFF: a peer can flood the bus")
    elif config.rate.global_hz == 0 or config.rate.per_id_hz == 0:
        out.append("the rate limit is OFF because rate.global_hz or rate.per_id_hz is 0: a peer can flood the bus")
    if not config.outbound.enabled:
        out.append("the outbound filter is OFF: every frame of the bus goes to the network")
    if config.update_image.header == "accept":
        out.append("the image header check is lenient: an update whose image has no header inside it is forwarded without a note")
    if not config.update_image.remember_refused:
        out.append("refused updates are not remembered across restarts: after a restart the end frame of a refused update would cross")
    if config.server.send_timeout_s == 0:
        out.append("the send timeout is OFF: a peer that stops reading can hold the gateway on one write for as long as it likes")
    if config.session.enabled and config.server.auth_timeout_s == 0:
        out.append("the authentication deadline is OFF: a peer can stay connected without ever proving its key")
    if config.session.enabled and config.server.auth_timeout_waiting_s == 0:
        out.append("the shorter authentication deadline is OFF: a peer that never proves its key can keep others waiting for the whole of auth_timeout_s, again and again")
    if not config.server.safe_off_on_peer_loss:
        out.append("the switch-off on losing a peer is OFF: what has no watchdog in the firmware (the electromagnet, the crimper, a long move) stays as the peer left it")
    elif not config.server.keep_magnet_on_peer_loss:
        out.append("losing a peer releases the electromagnet: what it holds falls")
    if config.server.idle_timeout_waiting_s == 0 and config.server.idle_timeout_s == 0:
        out.append("the idle deadlines are OFF: a connection that is dead but not closed can keep the only place")
    if config.session.enabled and config.server.forward_bus_before_auth:
        out.append("frames of the bus are forwarded to a peer before it has proved its key")
    if config.server.host not in ("127.0.0.1", "::1", "localhost") and not config.session.enabled:
        out.append(f"listening on {config.server.host} without session authentication")
    return out
