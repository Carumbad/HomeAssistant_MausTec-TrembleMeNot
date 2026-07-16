"""Speed control for Maus-Tec TrembleMeNot."""

from __future__ import annotations

from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.const import PERCENTAGE
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import MercuryConfigEntry
from .entity import MercuryEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: MercuryConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    async_add_entities([MercurySpeed(entry)])


class MercurySpeed(MercuryEntity, NumberEntity):
    """Motor speed percentage."""

    _attr_name = "Speed"
    _attr_icon = "mdi:speedometer"
    _attr_native_min_value = 0
    _attr_native_max_value = 100
    _attr_native_step = 1
    _attr_native_unit_of_measurement = PERCENTAGE
    _attr_mode = NumberMode.SLIDER

    def __init__(self, entry: MercuryConfigEntry) -> None:
        super().__init__(entry, "speed")
        self._commanded_value = 0.0

    @property
    def native_value(self) -> float:
        client = self.manager.client
        if client and client.telemetry:
            return client.telemetry.speed_percent
        return self._commanded_value

    async def async_set_native_value(self, value: float) -> None:
        client = self.manager.client
        if not client:
            return
        await client.set_speed_percent(value)
        self._commanded_value = value
        self.async_write_ha_state()
