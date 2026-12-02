# =============================================================================
# URTC-GATEWAY - tests/test_cli_remaining_flags.py
# Copyright (C) 2026 JuanenRac (Electro Hobby 3D) <electrohobby3d@gmail.com>
# GPL-3.0-or-later - see LICENSE
# =============================================================================
"""The flags of `run` that only change one setting each: timeouts, forwarding before the key is proved, the image-header policy and what is remembered about
refused updates. Each one must override the value of a configuration file in the direction the flag says, and the opposite flag must be refused as a pair."""
from __future__ import annotations

import json

import pytest

from urtc_gateway import cli


def parse(*flags: str):
    return cli.build_parser().parse_args(["run", *flags])


def test_the_timeouts_the_key_file_and_the_state_file_come_from_their_flags():
    config = cli.config_from_args(parse("--send-timeout", "2.5", "--auth-timeout", "7", "--key-file", "keys.txt", "--update-state-file", "state.json"))
    assert config.server.send_timeout_s == 2.5 and config.server.auth_timeout_s == 7
    assert config.session.key_file == "keys.txt" and config.update_image.state_file == "state.json"


def test_a_timeout_of_zero_is_a_value_and_not_an_absent_flag():
    config = cli.config_from_args(parse("--send-timeout", "0", "--auth-timeout", "0"))
    assert config.server.send_timeout_s == 0 and config.server.auth_timeout_s == 0


@pytest.mark.parametrize("flag,expected", [("--forward-bus-before-auth", True), ("--no-forward-bus-before-auth", False)])
def test_forwarding_before_the_key_follows_the_flag(flag, expected):
    assert cli.config_from_args(parse(flag)).server.forward_bus_before_auth is expected


@pytest.mark.parametrize("flag,expected", [("--remember-refused", True), ("--no-remember-refused", False)])
def test_remembering_refused_updates_follows_the_flag(flag, expected):
    assert cli.config_from_args(parse(flag)).update_image.remember_refused is expected


@pytest.mark.parametrize("policy", ["accept", "warn", "require"])
def test_the_image_header_policy_is_taken_from_the_flag(policy):
    assert cli.config_from_args(parse("--image-header", policy)).update_image.header == policy


def test_an_unknown_image_header_policy_and_two_opposite_flags_are_refused_by_the_parser(capsys):
    for flags in (["--image-header", "ignore"], ["--forward-bus-before-auth", "--no-forward-bus-before-auth"],
                  ["--remember-refused", "--no-remember-refused"]):
        with pytest.raises(SystemExit) as stop:
            parse(*flags)
        assert stop.value.code == 2
    assert "invalid choice" in capsys.readouterr().err


def test_a_flag_overrides_the_file_and_an_absent_flag_leaves_the_file_alone(tmp_path):
    path = tmp_path / "gateway.json"
    path.write_text(json.dumps({"server": {"forward_bus_before_auth": True, "send_timeout_s": 9}, "update_image": {"remember_refused": False, "header": "require"}}),
                    encoding="utf-8")
    kept = cli.config_from_args(parse("--config", str(path)))
    assert kept.server.forward_bus_before_auth is True and kept.server.send_timeout_s == 9
    assert kept.update_image.remember_refused is False and kept.update_image.header == "require"
    changed = cli.config_from_args(parse("--config", str(path), "--no-forward-bus-before-auth", "--remember-refused", "--image-header", "warn", "--send-timeout", "3"))
    assert changed.server.forward_bus_before_auth is False and changed.update_image.remember_refused is True
    assert changed.update_image.header == "warn" and changed.server.send_timeout_s == 3
