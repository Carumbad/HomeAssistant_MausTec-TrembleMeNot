"""Pure protocol helpers for Maus-Tec TrembleMeNot controllers."""

from __future__ import annotations

import re
import struct
from dataclasses import dataclass, field

ACK_RE = re.compile(r"^Q(?P<nonce>\d+);(?P<status>[A-Z_]+)$")
CAP_RE = re.compile(
    r"^(?P<letter>[A-Z])(?:\[(?P<channel>\d+)\])?\s*=\s*"
    r"(?P<minimum>-?[\d.]+),(?P<maximum>-?[\d.]+)(?P<unit>[%A-Za-z0-9]*)$"
)


@dataclass(slots=True, frozen=True)
class Capability:
    """One TS-Code capability."""

    letter: str
    channel: int
    minimum: float
    maximum: float
    unit: str


@dataclass(slots=True)
class DeviceCapabilities:
    """Parsed TS-Code capstring."""

    vendor: str = "MausTec"
    device: str = "Mercury"
    firmware: str | None = None
    channels: list[Capability] = field(default_factory=list)

    @property
    def has_air(self) -> bool:
        return any(item.letter == "A" for item in self.channels)

    @property
    def motor(self) -> Capability:
        for letter in ("R", "L", "T"):
            for item in self.channels:
                if item.letter == letter:
                    if item.maximum - item.minimum < 10:
                        return Capability(letter, item.channel, 0, 255, "B")
                    return item
        return Capability("R", 0, 0, 255, "B")


@dataclass(slots=True, frozen=True)
class Telemetry:
    """A decoded 100-byte Mercury Readings packet."""

    status: int
    speed_raw: int
    seek_target_psi: float
    stroke_mean_psi: float
    stroke_length_psi: float
    time_base_ms: int
    samples: tuple[tuple[int, float], ...]

    @property
    def fault(self) -> bool:
        return bool(self.status & 0x01)

    @property
    def stop_requested(self) -> bool:
        return bool(self.status & 0x02)

    @property
    def running(self) -> bool:
        return bool(self.status & 0x04)

    @property
    def moving_up(self) -> bool:
        return bool(self.status & 0x08)

    @property
    def moving_down(self) -> bool:
        return bool(self.status & 0x10)

    @property
    def seek_active(self) -> bool:
        return bool(self.status & 0x20)

    @property
    def speed_percent(self) -> float:
        return round((self.speed_raw / 255) ** 0.5 * 100, 1)


def pressure_to_psi(raw: int) -> float:
    """Convert the controller's uint16 pressure representation to PSI."""
    return raw / 65535.0 * 110.0 - 90.0


def parse_telemetry(data: bytes) -> Telemetry | None:
    """Parse a Mercury Readings packet, rejecting startup fragments."""
    if len(data) < 20:
        return None
    status, _, speed, target, mean, length, base, count = struct.unpack_from("<BBBHHHIB", data, 0)
    available = max(0, (len(data) - 14) // 4)
    samples: list[tuple[int, float]] = []
    for index in range(min(count, available)):
        delta, pressure = struct.unpack_from("<HH", data, 14 + index * 4)
        samples.append((base + delta, pressure_to_psi(pressure)))
    return Telemetry(
        status=status,
        speed_raw=speed,
        seek_target_psi=pressure_to_psi(target),
        stroke_mean_psi=pressure_to_psi(mean),
        stroke_length_psi=pressure_to_psi(length),
        time_base_ms=base,
        samples=tuple(samples),
    )


def parse_capstring(lines: list[str]) -> DeviceCapabilities:
    """Parse capability lines collected after raw S115."""
    result = DeviceCapabilities()
    for line in lines:
        line = line.strip("\x00\r\n ")
        if not line or ACK_RE.match(line):
            continue
        if ";" in line and "=" not in line:
            fields = line.split(";", 2)
            if len(fields) == 3:
                result.vendor, result.device, result.firmware = fields
            continue
        match = CAP_RE.match(line)
        if match:
            result.channels.append(
                Capability(
                    match["letter"],
                    int(match["channel"] or 0),
                    float(match["minimum"]),
                    float(match["maximum"]),
                    match["unit"],
                )
            )
    return result


def speed_command(channel: int, raw: int) -> str:
    """Build a byte-range reciprocating speed command."""
    return f"T{channel} BV{max(0, min(255, round(raw)))}"
