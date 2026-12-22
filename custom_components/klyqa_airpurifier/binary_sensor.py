"""Binary sensor platform for Klyqa Air Purifier (KL-AP50)."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .api import compute_filter_status, parse_bool_state
from .coordinator import (
    KlyqaAirPurifierConfigEntry,
    KlyqaAirPurifierCoordinator,
    KlyqaPurifierRuntimeData,
)
from .entity import KlyqaAirPurifierEntity


@dataclass(frozen=True, slots=True)
class _BinarySensorSpec:
    key: str
    translation_key: str
    value_fn: Callable[[KlyqaPurifierRuntimeData], bool | None]
    device_class: BinarySensorDeviceClass
    entity_category: EntityCategory | None = EntityCategory.DIAGNOSTIC


BINARY_SENSOR_SPECS: tuple[_BinarySensorSpec, ...] = (
    _BinarySensorSpec(
        key="connected",
        translation_key="connected",
        value_fn=lambda r: parse_bool_state(r.state.get("connected")),
        device_class=BinarySensorDeviceClass.CONNECTIVITY,
    ),
    _BinarySensorSpec(
        key="filter_removed",
        translation_key="filter_removed",
        value_fn=lambda r: r.state.get("fremoval_status") == 1,
        device_class=BinarySensorDeviceClass.PROBLEM,
    ),
    _BinarySensorSpec(
        key="filter_problem",
        translation_key="filter_problem",
        value_fn=lambda r: compute_filter_status(r.state) != "ok",
        device_class=BinarySensorDeviceClass.PROBLEM,
    ),
    _BinarySensorSpec(
        key="tilt",
        translation_key="tilt",
        value_fn=lambda r: r.state.get("tilt_status") == 1,
        device_class=BinarySensorDeviceClass.PROBLEM,
    ),
    _BinarySensorSpec(
        key="ionizer_active",
        translation_key="ionizer_active",
        value_fn=lambda r: r.state.get("anion_state") == 1,
        device_class=BinarySensorDeviceClass.RUNNING,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: KlyqaAirPurifierConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up binary sensors for all Klyqa air purifiers."""
    coordinator = entry.runtime_data
    if not coordinator.data:
        return
    entities = [
        KlyqaBinarySensor(coordinator, local_id, spec)
        for local_id in coordinator.data
        for spec in BINARY_SENSOR_SPECS
    ]
    async_add_entities(entities)


class KlyqaBinarySensor(KlyqaAirPurifierEntity, BinarySensorEntity):
    """Binary sensor mapped to KL-AP50 status flags."""

    def __init__(
        self,
        coordinator: KlyqaAirPurifierCoordinator,
        local_device_id: str,
        spec: _BinarySensorSpec,
    ) -> None:
        """Initialize the binary sensor."""
        super().__init__(coordinator, local_device_id, spec.key)
        self._spec = spec
        self._attr_translation_key = spec.translation_key
        self._attr_device_class = spec.device_class
        self._attr_entity_category = spec.entity_category

    @property
    def is_on(self) -> bool | None:
        """Return True when condition is active."""
        runtime = self._runtime
        if runtime is None:
            return None
        return self._spec.value_fn(runtime)
