"""Base entity for Maus-Tec Mercury BLE."""

from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity import Entity

from . import MercuryConfigEntry
from .const import DOMAIN
from .manager import MercuryManager


class MercuryEntity(Entity):
    """Entity backed by the shared persistent BLE connection."""

    _attr_has_entity_name = True

    def __init__(self, entry: MercuryConfigEntry, key: str) -> None:
        self.manager: MercuryManager = entry.runtime_data
        self._attr_unique_id = f"{entry.unique_id}_{key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.unique_id or entry.data["address"])},
            name=entry.title,
            manufacturer="Maus-Tec Electronics",
            model="Mercury / Tremble-Me-Not",
        )

    @property
    def available(self) -> bool:
        return self.manager.connected

    async def async_added_to_hass(self) -> None:
        self.async_on_remove(self.manager.add_listener(self._handle_manager_update))

    def _handle_manager_update(self) -> None:
        self.schedule_update_ha_state()
