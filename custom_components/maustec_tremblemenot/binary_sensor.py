"""State flags for Maus-Tec TrembleMeNot."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
    BinarySensorEntityDescription,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import MercuryConfigEntry
from .entity import MercuryEntity
from .protocol import Telemetry


@dataclass(frozen=True, kw_only=True)
class MercuryBinaryDescription(BinarySensorEntityDescription):
    value_fn: Callable[[Telemetry], bool]


BINARY_SENSORS = (
    MercuryBinaryDescription(
        key="running", name="Running", icon="mdi:engine", value_fn=lambda data: data.running
    ),
    MercuryBinaryDescription(
        key="fault",
        name="Fault",
        device_class=BinarySensorDeviceClass.PROBLEM,
        value_fn=lambda data: data.fault,
    ),
    MercuryBinaryDescription(
        key="stop_requested",
        name="Stop requested",
        icon="mdi:stop-circle-outline",
        value_fn=lambda data: data.stop_requested,
    ),
    MercuryBinaryDescription(
        key="seek_active",
        name="Pressure hold active",
        icon="mdi:target",
        value_fn=lambda data: data.seek_active,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: MercuryConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    async_add_entities(MercuryBinarySensor(entry, item) for item in BINARY_SENSORS)


class MercuryBinarySensor(MercuryEntity, BinarySensorEntity):
    entity_description: MercuryBinaryDescription

    def __init__(self, entry: MercuryConfigEntry, description: MercuryBinaryDescription) -> None:
        super().__init__(entry, description.key)
        self.entity_description = description

    @property
    def is_on(self) -> bool | None:
        client = self.manager.client
        if not client or not client.telemetry:
            return None
        return self.entity_description.value_fn(client.telemetry)
