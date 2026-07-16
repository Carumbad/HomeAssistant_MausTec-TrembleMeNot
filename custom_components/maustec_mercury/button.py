"""Safety and air controls for Maus-Tec TrembleMeNot."""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable

from homeassistant.components.button import ButtonEntity, ButtonEntityDescription
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import MercuryConfigEntry
from .client import MercuryClient
from .entity import MercuryEntity

BUTTONS = (
    ButtonEntityDescription(key="soft_stop", name="Soft stop", icon="mdi:stop"),
    ButtonEntityDescription(key="emergency_stop", name="Emergency stop", icon="mdi:alert-octagon"),
    ButtonEntityDescription(key="air_in", name="Air in", icon="mdi:arrow-collapse-down"),
    ButtonEntityDescription(key="air_out", name="Air out", icon="mdi:arrow-collapse-up"),
    ButtonEntityDescription(key="air_close", name="Close air valves", icon="mdi:valve-closed"),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: MercuryConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    async_add_entities(MercuryButton(entry, description) for description in BUTTONS)


class MercuryButton(MercuryEntity, ButtonEntity):
    """A command button; air movement is a safe 150 ms pulse."""

    entity_description: ButtonEntityDescription

    def __init__(self, entry: MercuryConfigEntry, description: ButtonEntityDescription) -> None:
        super().__init__(entry, description.key)
        self.entity_description = description

    @property
    def available(self) -> bool:
        if not super().available:
            return False
        if self.entity_description.key.startswith("air_"):
            client = self.manager.client
            return bool(client and client.capabilities.has_air)
        return True

    async def async_press(self) -> None:
        client = self.manager.client
        if not client:
            return
        actions: dict[str, Callable[[MercuryClient], Awaitable[None]]] = {
            "soft_stop": lambda item: item.soft_stop(),
            "emergency_stop": lambda item: item.emergency_stop(),
            "air_close": lambda item: item.air_close(),
        }
        key = self.entity_description.key
        if key == "air_in":
            await client.air_in()
            await asyncio.sleep(0.15)
            await client.air_close()
        elif key == "air_out":
            await client.air_out()
            await asyncio.sleep(0.15)
            await client.air_close()
        else:
            await actions[key](client)
