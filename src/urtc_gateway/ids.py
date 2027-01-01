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


# ---- the emergency stop of the stack and the multinode extension: identifiers of the specification that are outside its table of messages ------------
ESTOP_ID: int = proto.ESTOP_CAN_ID
_NODES: int = proto.MN_NODE_MAX
MN_HOST_IDS = frozenset({proto.MN_ID_DISCOVER, proto.MN_ID_SELECT, proto.MN_ID_SAFE_STOP})
MN_NODE_CMD_BASE = 0x460
MN_NODE_RESP_BASE = 0x480
MN_NODE_CMD_IDS = frozenset(range(MN_NODE_CMD_BASE, MN_NODE_CMD_BASE + _NODES))
MN_FROM_NODE_IDS = frozenset(range(proto.MN_ID_NODE_INFO_BASE, proto.MN_ID_NODE_INFO_BASE + _NODES)) \
    | frozenset(range(proto.MN_ID_NODE_STATUS_BASE, proto.MN_ID_NODE_STATUS_BASE + _NODES)) \
    | frozenset(range(MN_NODE_RESP_BASE, MN_NODE_RESP_BASE + _NODES))
MN_CMD_FUNC_STATUS = 0x110     # the only function the firmware takes in a node-addressed command: a read


def stack_inbound_ids() -> frozenset[int]:
    """What a host sends that is not in the table of messages: the stop frame 0x001 and the host side of the multinode extension."""
    return frozenset({ESTOP_ID}) | MN_HOST_IDS | MN_NODE_CMD_IDS


def estop_is_way_out(data: bytes) -> bool:
    """True for a well-formed release or "all is well" heartbeat on 0x001. Every other frame on 0x001 is a stop to the heads, malformed ones included."""
    if len(data) != 8 or data[6] != data[0] ^ 0xFF or data[7] != data[1] ^ 0xFF or data[2] != 0x00:
        return False
    return data[0] in (0x02, 0x03) and data[1] == 0x00


def is_stop(can_id: int, data: bytes) -> bool:
    """True for a frame that only stops: a trip (or anything malformed) on 0x001, and the multinode safe stop."""
    if can_id == ESTOP_ID:
        return not estop_is_way_out(data)
    return can_id == proto.MN_ID_SAFE_STOP and len(data) == 1


def safe_off_frames(keep_magnet: bool = False) -> list[tuple[int, bytes]]:
    """The "off" of every output the firmware understands, whatever tool is fitted (the same list as the emergency stop of the tester): heaters to 0, laser, drill,
    UV and layer fan to 0, the electromagnet released, 0 steps to the steppers and the crimper. The hotend fan is left alone, as the nozzle may still be hot.
    With ``keep_magnet`` the electromagnet gets no frame at all, so that a part it holds is not dropped."""
    frames = [
        (proto.CAN_ID_PRINTER_THERMAL_MOTION, bytes(6)),      # 6 = heater 0 and extruder stopped; the board ignores 3 to 5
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
    from_rack = frozenset(i for i, direction in RACK_DIRECTIONS.items() if direction == "rack_to_host")
    return from_boards | from_rack | MN_FROM_NODE_IDS | {ESTOP_ID}      # a stop raised on the bus is shown to the peer too


def name_of(can_id: int) -> str:
    info = MESSAGES.get(can_id)
    if info:
        return info["name"]
    if can_id in RACK_NAMES:
        return "RACK_" + RACK_NAMES[can_id]
    if can_id == ESTOP_ID:
        return "ESTOP"
    named = {proto.MN_ID_DISCOVER: "MN_DISCOVER", proto.MN_ID_SELECT: "MN_SELECT", proto.MN_ID_SAFE_STOP: "MN_SAFE_STOP"}
    if can_id in named:
        return named[can_id]
    for base, label in ((proto.MN_ID_NODE_INFO_BASE, "MN_NODE_INFO"), (proto.MN_ID_NODE_STATUS_BASE, "MN_NODE_STATUS"),
                        (MN_NODE_CMD_BASE, "MN_NODE_CMD"), (MN_NODE_RESP_BASE, "MN_NODE_RESP")):
        if base <= can_id < base + _NODES:
            return label
    return f"0x{can_id:03X}"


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
    last = _NODES - 1
    lines += ["", "## The stop of the stack and several heads on one bus", "",
              "| Identifier | Name | Towards the bus | Towards the network |", "|---|---|---|---|",
              f"| 0x{ESTOP_ID:03X} | ESTOP | forwarded (a stop is never held back) | forwarded |",
              f"| 0x{proto.MN_ID_DISCOVER:03X} | MN_DISCOVER | forwarded | refused |",
              f"| 0x{proto.MN_ID_SELECT:03X} | MN_SELECT | forwarded | refused |",
              f"| 0x{proto.MN_ID_SAFE_STOP:03X} | MN_SAFE_STOP | forwarded (a stop is never held back) | refused |"]
    for base, label, to_bus, to_net in ((proto.MN_ID_NODE_INFO_BASE, "MN_NODE_INFO", "refused", "forwarded"),
                                        (proto.MN_ID_NODE_STATUS_BASE, "MN_NODE_STATUS", "refused", "forwarded"),
                                        (MN_NODE_CMD_BASE, "MN_NODE_CMD", "forwarded (status query only)", "refused"),
                                        (MN_NODE_RESP_BASE, "MN_NODE_RESP", "refused", "forwarded")):
        lines.append(f"| 0x{base:03X}-0x{base + last:03X} | {label} | {to_bus} | {to_net} |")
    return "\n".join(lines) + "\n"
