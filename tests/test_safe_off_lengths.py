# =============================================================================
# URTC-GATEWAY - tests/test_safe_off_lengths.py
# Copyright (C) 2026 JuanenRac (Electro Hobby 3D) <electrohobby3d@gmail.com>
# GPL-3.0-or-later - see LICENSE
# =============================================================================
"""Every "off" the gateway sends has a length the board acts on, as the protocol specification writes it."""
from __future__ import annotations

from urtc_gateway import ids
from urtc_gateway import urtc_protocol as proto


def _accepts(can_id: int, length: int) -> bool:
    rules = [m["dlc"] for m in proto.LAYOUTS.values() if m["id"] == can_id and m["role"] == "request"]
    return any(length == r["exact"] if "exact" in r else r.get("min", 0) <= length <= r.get("max", 8) for r in rules)


def test_every_off_frame_has_a_length_the_specification_takes():
    wrong = [(hex(can_id), len(data)) for can_id, data in ids.safe_off_frames() if not _accepts(can_id, len(data))]
    assert wrong == []


def test_the_off_of_the_printer_stops_the_heater_and_the_extruder():
    # six bytes, not five (the board ignores 3 to 5), and not two (that frame leaves a move of the extruder running)
    frames = dict(ids.safe_off_frames())
    assert frames[proto.CAN_ID_PRINTER_THERMAL_MOTION] == bytes(6)
