"""Tests for protocol code that does not require Home Assistant."""

from __future__ import annotations

import importlib.util
import struct
import sys
from pathlib import Path

MODULE_PATH = (
    Path(__file__).parents[1] / "custom_components/maustec_tremblemenot/protocol.py"
)
SPEC = importlib.util.spec_from_file_location("maustec_protocol", MODULE_PATH)
assert SPEC and SPEC.loader
PROTOCOL = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = PROTOCOL
SPEC.loader.exec_module(PROTOCOL)

parse_capstring = PROTOCOL.parse_capstring
parse_telemetry = PROTOCOL.parse_telemetry
pressure_to_psi = PROTOCOL.pressure_to_psi
speed_command = PROTOCOL.speed_command


def _pressure_raw(psi: float) -> int:
    return round((psi + 90) / 110 * 65535)


def test_capstring_and_boolean_range_workaround() -> None:
    capabilities = parse_capstring(
        [
            "MausTec;Mercury;1.4.2\x00",
            "R = 0,1B",
            "A = 0,1B",
            "V[2] = 0,100%",
            "Q4;OK",
        ]
    )
    assert capabilities.device == "Mercury"
    assert capabilities.firmware == "1.4.2"
    assert capabilities.has_air
    assert capabilities.motor.channel == 0
    assert capabilities.motor.maximum == 255


def test_parse_telemetry() -> None:
    data = bytearray(100)
    struct.pack_into(
        "<BBBHHHIB",
        data,
        0,
        0x0D,
        0,
        64,
        _pressure_raw(-20),
        _pressure_raw(-30),
        _pressure_raw(5),
        123_000,
        2,
    )
    struct.pack_into("<HH", data, 14, 10, _pressure_raw(-31))
    struct.pack_into("<HH", data, 18, 20, _pressure_raw(-32))
    result = parse_telemetry(bytes(data))
    assert result is not None
    assert result.fault and result.running and result.moving_up
    assert not result.moving_down
    assert result.samples[1][0] == 123_020
    assert abs(result.samples[1][1] - -32) < 0.01


def test_short_telemetry_is_rejected() -> None:
    assert parse_telemetry(b"\x00" * 19) is None


def test_helpers() -> None:
    assert abs(pressure_to_psi(65535 // 2) - -35) < 0.01
    assert speed_command(0, -3) == "T0 BV0"
    assert speed_command(2, 999) == "T2 BV255"
