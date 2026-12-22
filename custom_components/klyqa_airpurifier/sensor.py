"""Sensor platform for Klyqa Air Purifier (KL-AP50)."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.const import (
    EntityCategory,
    PERCENTAGE,
    SIGNAL_STRENGTH_DECIBELS_MILLIWATT,
    UnitOfDensity,
    UnitOfTime,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .api import compute_filter_remaining_percent, compute_filter_status
from .const import AQI_GRADES, FILTER_STATUS_OPTIONS, FILTER_TYPES
from .coordinator import (
    KlyqaAirPurifierConfigEntry,
    KlyqaAirPurifierCoordinator,
    KlyqaPurifierRuntimeData,
)
from .entity import KlyqaAirPurifierEntity


def _extract_rssi(runtime: KlyqaPurifierRuntimeData) -> int | None:
    wifi = runtime.state.get("wifi_parameters")
    if isinstance(wifi, dict):
        rssi = wifi.get("rssi")
        if isinstance(rssi, (int, float)):
            return int(rssi)
    return None


def _extract_errors(runtime: KlyqaPurifierRuntimeData) -> str:
    err = runtime.state.get("error")
    if isinstance(err, list) and err:
        return ", ".join(str(item) for item in err)
    return "none"


def _extract_aqi_grade(runtime: KlyqaPurifierRuntimeData) -> str | None:
    val = runtime.state.get("aqi")
    if isinstance(val, (int, float)) and not isinstance(val, bool):
        return AQI_GRADES.get(int(val))
    return None


@dataclass(frozen=True, slots=True)
class _SensorSpec:
    key: str
    translation_key: str
    value_fn: Callable[[KlyqaPurifierRuntimeData], Any]
    device_class: SensorDeviceClass | None = None
    state_class: SensorStateClass | None = None
    unit: str | None = None
    entity_category: EntityCategory | None = None
    options: list[str] | None = None
    attrs_fn: Callable[[KlyqaPurifierRuntimeData], dict[str, Any]] | None = None


def _filter_attrs(runtime: KlyqaPurifierRuntimeData) -> dict[str, Any]:
    s = runtime.state
    ft = s.get("filter_type")
    filter_type_name = (
        FILTER_TYPES.get(int(ft), str(ft))
        if isinstance(ft, (int, float)) and not isinstance(ft, bool)
        else ft
    )
    return {
        "fremain_tm": s.get("fremain_tm"),
        "ftotal_tm": s.get("ftotal_tm"),
        "filter_type": filter_type_name,
        "fid": s.get("fid", ""),
        "errors": s.get("error", []),
    }


SENSOR_SPECS: tuple[_SensorSpec, ...] = (
    _SensorSpec(
        key="pm25",
        translation_key="pm25",
        value_fn=lambda r: r.state.get("aqi_num"),
        device_class=SensorDeviceClass.PM25,
        state_class=SensorStateClass.MEASUREMENT,
        unit=UnitOfDensity.MICROGRAMS_PER_CUBIC_METER,
    ),
    _SensorSpec(
        key="aqi_grade",
        translation_key="aqi_grade",
        value_fn=_extract_aqi_grade,
        device_class=SensorDeviceClass.ENUM,
        options=list(AQI_GRADES.values()),
    ),
    _SensorSpec(
        key="air_volume",
        translation_key="air_volume",
        value_fn=lambda r: r.state.get("air_volume"),
        state_class=SensorStateClass.MEASUREMENT,
    ),
    _SensorSpec(
        key="filter_status",
        translation_key="filter_status",
        value_fn=lambda r: compute_filter_status(r.state),
        device_class=SensorDeviceClass.ENUM,
        options=FILTER_STATUS_OPTIONS,
        attrs_fn=_filter_attrs,
    ),
    _SensorSpec(
        key="filter_remaining_percent",
        translation_key="filter_remaining_percent",
        value_fn=lambda r: compute_filter_remaining_percent(r.state),
        state_class=SensorStateClass.MEASUREMENT,
        unit=PERCENTAGE,
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
    _SensorSpec(
        key="filter_remaining_hours",
        translation_key="filter_remaining_hours",
        value_fn=lambda r: r.state.get("fremain_tm"),
        state_class=SensorStateClass.MEASUREMENT,
        unit=UnitOfTime.HOURS,
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
    _SensorSpec(
        key="filter_total_hours",
        translation_key="filter_total_hours",
        value_fn=lambda r: r.state.get("ftotal_tm"),
        unit=UnitOfTime.HOURS,
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
    _SensorSpec(
        key="pet_remaining_time",
        translation_key="pet_remaining_time",
        value_fn=lambda r: r.state.get("peting_tm"),
        state_class=SensorStateClass.MEASUREMENT,
        unit=UnitOfTime.MINUTES,
    ),
    _SensorSpec(
        key="total_runtime",
        translation_key="total_runtime",
        value_fn=lambda r: r.state.get("total_tm"),
        state_class=SensorStateClass.TOTAL_INCREASING,
        unit=UnitOfTime.MINUTES,
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
    _SensorSpec(
        key="wifi_rssi",
        translation_key="wifi_rssi",
        value_fn=_extract_rssi,
        device_class=SensorDeviceClass.SIGNAL_STRENGTH,
        state_class=SensorStateClass.MEASUREMENT,
        unit=SIGNAL_STRENGTH_DECIBELS_MILLIWATT,
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
    _SensorSpec(
        key="errors",
        translation_key="errors",
        value_fn=_extract_errors,
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
    _SensorSpec(
        key="product_id",
        translation_key="product_id",
        value_fn=lambda r: r.device.product_id,
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: KlyqaAirPurifierConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up KL-AP50 sensors."""
    coordinator = entry.runtime_data
    if not coordinator.data:
        return
    entities = [
        KlyqaSensor(coordinator, local_id, spec)
        for local_id in coordinator.data
        for spec in SENSOR_SPECS
    ]
    async_add_entities(entities)


class KlyqaSensor(KlyqaAirPurifierEntity, SensorEntity):
    """Sensor entity exposing a KL-AP50 measurement or diagnostic."""

    def __init__(
        self,
        coordinator: KlyqaAirPurifierCoordinator,
        local_device_id: str,
        spec: _SensorSpec,
    ) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator, local_device_id, spec.key)
        self._spec = spec
        self._attr_translation_key = spec.translation_key
        self._attr_device_class = spec.device_class
        self._attr_state_class = spec.state_class
        self._attr_native_unit_of_measurement = spec.unit
        self._attr_entity_category = spec.entity_category
        self._attr_options = spec.options

    @property
    def native_value(self) -> Any:
        """Return the sensor value."""
        runtime = self._runtime
        if runtime is None:
            return None
        return self._spec.value_fn(runtime)

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        """Return optional extra state attributes."""
        runtime = self._runtime
        if runtime is None or self._spec.attrs_fn is None:
            return None
        return self._spec.attrs_fn(runtime)
