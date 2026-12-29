# =============================================================================
# URTC-GATEWAY - src/urtc_gateway/ids.py
# Copyright (C) 2026 JuanenRac (Electro Hobby 3D) <electrohobby3d@gmail.com>
# GPL-3.0-or-later - see LICENSE
# =============================================================================
"""Which identifiers may cross the gateway, taken from the protocol specification (the copy in urtc_protocol.py).

Three sets are made from the specification, never typed by hand:

* ``inbound``    frames a peer on the network may send to the bus: the identifiers a host sends (``host_to_board`` and ``both``)
                 that are not dangerous;
* ``dangerous``  identifiers a host can send that change what the board is: the bootloader and the update of the expansion slave,
                 the erase of the saved state, every persistent setting. They are refused unless the operator unlocks them;
* ``outbound``   frames the bus may send to the network: what a board sends (``board_to_host`` and ``both``) and the reply of the tool rack
                 (the frames of the ``rack`` section of the specification that go ``rack_to_host``, today ``0x261``).

An identifier that is in none of them (unknown, one the board only sends, or any frame of the rack) is not forwarded towards the bus: the rack order
``0x260`` and the rack reply ``0x261`` are refused towards the bus, and only the reply is forwarded towards the network.
"""
from __future__ import annotations

from typing import Any, cast

from . import dangerous_ids as _dangerous
from . import urtc_protocol as proto

# the table of the shared protocol copy, typed as what it is (the copy is generated and is not edited here)
MESSAGES = cast("dict[int, dict[str, Any]]", proto.MESSAGES)
RACK_NAMES = cast("dict[int, str]", proto.RACK_NAMES)
RACK_DIRECTIONS = cast("dict[int, str]", proto.RACK_DIRECTIONS)

LOCKED_GROUPS = _dangerous.LOCKED_GROUPS
PERSISTENT_NAMES = _dangerous.PERSISTENT_NAMES


def dangerous_reason(can_id: int) -> str | None:
    """Why an identifier is dangerous to forward, or None when it is not (the rule is the shared one of the tester, ``dangerous_ids.py``)."""
    return _dangerous.dangerous_reason(can_id, MESSAGES)


def _from_hosts() -> dict[int, dict]:
    return {i: m for i, m in MESSAGES.items() if m["direction"] in ("host_to_board", "both")}


def inbound_ids() -> frozenset[int]:
    return frozenset(i for i in _from_hosts() if dangerous_reason(i) is None)


def dangerous_ids() -> frozenset[int]:
    return frozenset(i for i in _from_hosts() if dangerous_reason(i) is not None)


#: Groups whose commands neither move nor heat nor switch an output of a head. Every other group counts as an actuator group, a new one included.
QUIET_GROUPS = frozenset({"global", "configuration", "diagnostics", "functionaltest", "thermal"}) | LOCKED_GROUPS


def actuator_ids() -> frozenset[int]:
    """The identifiers a host sends that move, heat or switch an output of a head (taken from the group of each message of the specification)."""
    return frozenset(i for i, m in _from_hosts().items() if m["group"] not in QUIET_GROUPS and not m["name"].startswith("QUERY_"))


def safe_off_frames(keep_magnet: bool = False) -> list[tuple[int, bytes]]:
    """The "off" of every output the firmware understands, whatever tool is fitted (the same list as the emergency stop of the tester): heaters to 0, laser, drill,
    UV and layer fan to 0, the electromagnet released, 0 steps to the steppers and the crimper. The hotend fan is left alone, as the nozzle may still be hot.
    With ``keep_magnet`` the electromagnet gets no frame at all, so that a part it holds is not dropped."""
    frames = [
        (proto.CAN_ID_PRINTER_THERMAL_MOTION, bytes(5)),
        (proto.CAN_ID_SOLDER_SETPOINT, bytes(2)),
        (proto.CAN_ID_HOTAIR_CMD, bytes(3)),
        (proto.CAN_ID_LASER_CMD, bytes(2)),
        (proto.CAN_ID_DRILL_CMD, bytes(2)),
        (proto.CAN_ID_UV_CURING_CMD, bytes(1)),
        (proto.CAN_ID_PRINTER_LAYERFAN_CMD, bytes(1)),
        (proto.CAN_ID_ELECTROMAGNET_CMD, bytes(1)),
        (proto.CAN_ID_MOTION_CMD, bytes(5)),
        (proto.CAN_ID_CRIMPING_CMD, bytes(5)),
    ]
    return [frame for frame in frames if not (keep_magnet and frame[0] == proto.CAN_ID_ELECTROMAGNET_CMD)]


def rack_ids() -> frozenset[int]:
    """The identifiers of the tool rack (the ``rack`` section of the specification, outside the messages of the tool head)."""
    return frozenset(RACK_DIRECTIONS)


def outbound_ids() -> frozenset[int]:
    from_boards = frozenset(i for i, m in MESSAGES.items() if m["direction"] in ("board_to_host", "both"))
    return from_boards | frozenset(i for i, direction in RACK_DIRECTIONS.items() if direction == "rack_to_host")


def name_of(can_id: int) -> str:
    info = MESSAGES.get(can_id)
    if info:
        return info["name"]
    return "RACK_" + RACK_NAMES[can_id] if can_id in RACK_NAMES else f"0x{can_id:03X}"


def table_markdown() -> str:
    """The table of docs/ALLOWED_IDS.md: every identifier of the specification and what the gateway does with it."""
    inbound, dangerous, outbound = inbound_ids(), dangerous_ids(), outbound_ids()
    lines = ["<!-- GENERATED from the protocol specification by tools/make_id_table.py - do not edit by hand. -->", "",
             "# Identifiers and the gateway", "",
             "| Identifier | Name | Towards the bus | Towards the network |", "|---|---|---|---|"]
    for can_id in sorted(set(MESSAGES) | rack_ids()):
        if can_id in inbound:
            to_bus = "forwarded"
        elif can_id in dangerous:
            to_bus = "refused (dangerous)"
        else:
            to_bus = "refused"
        lines.append(f"| 0x{can_id:03X} | {name_of(can_id)} | {to_bus} | {'forwarded' if can_id in outbound else 'refused'} |")
    return "\n".join(lines) + "\n"
