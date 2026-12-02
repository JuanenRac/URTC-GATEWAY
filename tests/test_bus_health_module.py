# =============================================================================
# URTC-GATEWAY - tests/test_bus_health_module.py
# Copyright (C) 2026 JuanenRac (Electro Hobby 3D) <electrohobby3d@gmail.com>
# GPL-3.0-or-later - see LICENSE
# =============================================================================
"""The vendored bus-health module on its own: the thresholds read from a section, every warning code and its order, the frames that feed it, and the tap that listens
on a transport without changing it. Cases of failure (bad values, short frames, a transport without ``read_frame``) are the point."""
from __future__ import annotations

import pytest

from urtc_gateway import bus_health as bh


def test_thresholds_default_when_the_section_is_not_a_mapping():
    for section in (None, [], "text", 7):
        assert bh.thresholds_from_config(section) == bh.Thresholds()


@pytest.mark.parametrize("bad", [0, 256, -3, True, False, 1.5, "9", None])
def test_a_threshold_outside_the_limits_or_not_a_whole_number_keeps_its_default(bad):
    found = bh.thresholds_from_config({"tec_warn": bad, "rec_warn": bad, "bus_off_warn": bad})
    assert (found.tec_warn, found.rec_warn, found.bus_off_warn) == (bh.TEC_WARN_DEFAULT, bh.REC_WARN_DEFAULT, bh.BUS_OFF_WARN_DEFAULT)


def test_the_limits_themselves_are_accepted():
    found = bh.thresholds_from_config({"tec_warn": 1, "rec_warn": 255, "bus_off_warn": 2})
    assert (found.tec_warn, found.rec_warn, found.bus_off_warn) == (1, 255, 2)


def test_legacy_heads_keep_names_and_whole_numbers_and_drop_the_rest():
    found = bh.thresholds_from_config({"legacy_heads": ["A", 7, True, None, 2.5, ["x"]]})
    assert found.legacy_heads == ("A", "7")
    assert bh.thresholds_from_config({"legacy_heads": "A"}).legacy_heads == ()


def test_is_legacy_head_compares_the_text_and_never_matches_none():
    limits = bh.Thresholds(legacy_heads=("A", "7"))
    assert bh.is_legacy_head("A", limits) and bh.is_legacy_head(7, limits)
    assert not bh.is_legacy_head(None, limits) and not bh.is_legacy_head("B", limits)


def test_a_quiet_bus_has_nothing_to_say():
    assert bh.warnings([]) == []
    assert bh.warnings([{"tec": 95, "rec": 95, "bus_off_count": 0}]) == []


def test_errors_are_judged_at_the_threshold_and_a_missing_field_counts_as_zero():
    assert bh.warnings([{"tec": 96}]) == [bh.BUS_ERRORS]
    assert bh.warnings([{"rec": 96}]) == [bh.BUS_ERRORS]
    assert bh.warnings([{"bus_off_count": 1}]) == [bh.BUS_ERRORS]
    assert bh.warnings([{"tec": None, "rec": None, "bus_off_count": None}]) == []


def test_custom_thresholds_are_used():
    limits = bh.Thresholds(tec_warn=10, rec_warn=200, bus_off_warn=5)
    assert bh.warnings([{"tec": 10}], thresholds=limits) == [bh.BUS_ERRORS]
    assert bh.warnings([{"rec": 199, "bus_off_count": 4}], thresholds=limits) == []


def test_two_declared_rates_differ_and_none_or_zero_does_not_count():
    assert bh.warnings([], declared_rates=[500_000, 1_000_000]) == [bh.RATES_DECLARED_DIFFER]
    assert bh.warnings([], declared_rates=[500_000, None, 0, 500_000]) == []


def test_every_code_in_one_call_comes_out_most_serious_first():
    limits = bh.Thresholds(legacy_heads=("old",))
    got = bh.warnings([{"tec": 200}], found_nobody_at_any_speed=True, heads_on_bus=["old"], thresholds=limits, declared_rates=[1, 2])
    assert got == [bh.RATES_DECLARED_DIFFER, bh.MIXED_BUS_SUSPECTED, bh.NO_HEAD_AT_ANY_SPEED, bh.BUS_ERRORS, bh.LEGACY_HEAD_KNOWN]
    assert tuple(got) == bh.CODES


def test_a_legacy_head_without_errors_is_only_known_and_nobody_found_stands_alone():
    limits = bh.Thresholds(legacy_heads=("old",))
    assert bh.warnings([], heads_on_bus=["old"], thresholds=limits) == [bh.LEGACY_HEAD_KNOWN]
    assert bh.warnings([], found_nobody_at_any_speed=True) == [bh.NO_HEAD_AT_ANY_SPEED]


def test_a_profile_needs_three_bytes_and_longer_frames_are_read_from_the_start():
    assert bh.profile_from_frame(b"") is None and bh.profile_from_frame(b"\x01\x02") is None
    assert bh.profile_from_frame(bytes([1, 2, 3, 9, 9])) == {"tec": 1, "rec": 2, "bus_off_count": 3}


def test_profiles_from_frames_skips_the_short_ones_and_accepts_any_bytes_like():
    got = bh.profiles_from_frames([bytearray([5, 6, 7]), b"\x01", memoryview(bytes([8, 9, 10, 11]))])
    assert got == [{"tec": 5, "rec": 6, "bus_off_count": 7}, {"tec": 8, "rec": 9, "bus_off_count": 10}]


class Transport:
    def __init__(self, frames):
        self._frames = list(frames)

    def read_frame(self, *args, **kwargs):
        return self._frames.pop(0) if self._frames else None


def test_the_tap_keeps_health_and_identity_frames_apart_and_hands_them_over_once():
    transport = Transport([(bh.CAN_ID_HEALTH_PROFILE, b"\x01\x02\x03"), (bh.CAN_ID_HEALTH_INFO, b"id"), (0x120, b"other"), None])
    tap = bh.HealthTap(transport)
    for _ in range(4):
        transport.read_frame()
    assert tap.take() == [b"\x01\x02\x03"] and tap.take() == []
    assert tap.take_info() == [b"id"] and tap.take_info() == []


def test_the_tap_returns_each_frame_unchanged_to_the_caller():
    frame = (bh.CAN_ID_HEALTH_PROFILE, b"\x00\x00\x00")
    transport = Transport([frame])
    bh.HealthTap(transport)
    assert transport.read_frame() is frame


def test_the_tap_forgets_the_oldest_frames_beyond_what_it_keeps():
    transport = Transport([(bh.CAN_ID_HEALTH_PROFILE, bytes([n, 0, 0])) for n in range(6)] + [(bh.CAN_ID_HEALTH_INFO, bytes([n])) for n in range(6)])
    tap = bh.HealthTap(transport, keep=3)
    for _ in range(12):
        transport.read_frame()
    assert [f[0] for f in tap.take()] == [3, 4, 5]
    assert [f[0] for f in tap.take_info()] == [3, 4, 5]


def test_release_gives_the_transport_its_own_read_back_and_is_safe_twice():
    transport = Transport([(bh.CAN_ID_HEALTH_PROFILE, b"\x01\x02\x03")])
    own = transport.read_frame
    tap = bh.HealthTap(transport)
    assert transport.read_frame != own
    tap.release()
    tap.release()
    assert transport.read_frame == own and transport.read_frame.__func__ is Transport.read_frame
    transport.read_frame()
    assert tap.take() == []


def test_a_transport_without_read_frame_is_left_alone():
    class Bare:
        pass

    bare = Bare()
    tap = bh.HealthTap(bare)
    assert not hasattr(bare, "read_frame")
    assert tap.take() == [] and tap.take_info() == []
    tap.release()
    assert not hasattr(bare, "read_frame")
