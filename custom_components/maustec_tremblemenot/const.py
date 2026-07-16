"""Constants for Maus-Tec TrembleMeNot."""

from __future__ import annotations

DOMAIN = "maustec_tremblemenot"
PLATFORMS = ["binary_sensor", "button", "number", "sensor"]

CONF_ADDRESS = "address"

TSCODE_SERVICE_UUID = "9e509237-9609-4bd8-aec1-1fabe37efd39"
TSCODE_TX_UUID = "e4e9bb1a-dbe8-4626-9c9e-eecf2eebfb16"
TSCODE_RX_UUID = "60f928c0-3610-4816-af8b-84459e9403bd"
TELEMETRY_SERVICE_UUID = "b82c1c1c-a457-4610-89ec-1700ba7414fd"
TELEMETRY_UUID = "c730dade-1c1f-4ac9-9366-ba2e5665b5ec"

DEFAULT_MOTOR_CHANNEL = 0
DEFAULT_MOTOR_MIN = 0
DEFAULT_MOTOR_MAX = 255
