"""Telemetry sensors for Maus-Tec TrembleMeNot."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from homeassistant.components.sensor import SensorEntity, SensorEntityDescription
from homeassistant.const import PERCENTAGE, UnitOfPressure
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import MercuryConfigEntry
from .entity import MercuryEntity
from .protocol import Telemetry


@dataclass(frozen=True, kw_only=True)
class MercurySensorDescription(SensorEntityDescription):
    value_fn: Callable[[Telemetry], float]


SENSORS = (
    MercurySensorDescription(
        key="speed_readback",
        name="Speed readback",
        native_unit_of_measurement=PERCENTAGE,
        icon="mdi:speedometer-medium",
        suggested_display_precision=1,
        value_fn=lambda data: data.speed_percent,
    ),
    MercurySensorDescription(
        key="pressure",
        name="Pressure",
        native_unit_of_measurement=UnitOfPressure.PSI,
        device_class="pressure",
        state_class="measurement",
        suggested_display_precision=2,
        value_fn=lambda data: data.samples[-1][1] if data.samples else data.stroke_mean_psi,
    ),
    MercurySensorDescription(
        key="pressure_target",
        name="Pressure target",
        native_unit_of_measurement=UnitOfPressure.PSI,
        device_class="pressure",
        suggested_display_precision=2,
        value_fn=lambda data: data.seek_target_psi,
    ),
    MercurySensorDescription(
        key="stroke_mean",
        name="Stroke mean pressure",
        native_unit_of_measurement=UnitOfPressure.PSI,
        device_class="pressure",
        suggested_display_precision=2,
        value_fn=lambda data: data.stroke_mean_psi,
    ),
    MercurySensorDescription(
        key="stroke_length",
        name="Stroke pressure range",
        native_unit_of_measurement=UnitOfPressure.PSI,
        icon="mdi:arrow-expand-vertical",
        suggested_display_precision=2,
        value_fn=lambda data: data.stroke_length_psi,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: MercuryConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    async_add_entities(MercurySensor(entry, item) for item in SENSORS)


class MercurySensor(MercuryEntity, SensorEntity):
    entity_description: MercurySensorDescription

    def __init__(self, entry: MercuryConfigEntry, description: MercurySensorDescription) -> None:
        super().__init__(entry, description.key)
        self.entity_description = description

    @property
    def native_value(self) -> float | None:
        client = self.manager.client
        if not client or not client.telemetry:
            return None
        return round(self.entity_description.value_fn(client.telemetry), 3)
