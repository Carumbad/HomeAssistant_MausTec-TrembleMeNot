"""Maus-Tec TrembleMeNot integration."""

from __future__ import annotations

from homeassistant.components import bluetooth
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryNotReady

from .const import CONF_ADDRESS, PLATFORMS
from .manager import MercuryManager

type MercuryConfigEntry = ConfigEntry[MercuryManager]


async def async_setup_entry(hass: HomeAssistant, entry: MercuryConfigEntry) -> bool:
    """Set up a discovered Mercury controller."""
    address = entry.data[CONF_ADDRESS]

    def device_provider():
        return bluetooth.async_ble_device_from_address(hass, address, connectable=True)

    if device_provider() is None:
        raise ConfigEntryNotReady(f"Bluetooth device {address} is not currently visible")

    manager = MercuryManager(device_provider, entry.title)
    entry.runtime_data = manager
    await manager.start()
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: MercuryConfigEntry) -> bool:
    """Unload and disconnect."""
    if not await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        return False
    await entry.runtime_data.stop()
    return True
