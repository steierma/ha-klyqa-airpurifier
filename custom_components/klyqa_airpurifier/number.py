"""Number platform for Klyqa Air Purifier (KL-AP50)."""

from __future__ import annotations

from dataclasses import dataclass

from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.const import EntityCategory, PERCENTAGE, UnitOfTime
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .coordinator import KlyqaAirPurifierConfigEntry, KlyqaAirPurifierCoordinator
from .entity import KlyqaAirPurifierEntity


@dataclass(frozen=True, slots=True)
class _NumberSpec:
    key: str
    state_key: str
    translation_key: str
    min_value: float
    max_value: float
    step: float
    unit: str
    mode: NumberMode
    entity_category: EntityCategory | None = None


NUMBER_SPECS: tuple[_NumberSpec, ...] = (
    _NumberSpec(
        key="pet_duration",
        state_key="pet_tm",
        translation_key="pet_duration",
        min_value=5,
        max_value=120,
        step=5,
        unit=UnitOfTime.MINUTES,
        mode=NumberMode.BOX,
        entity_category=EntityCategory.CONFIG,
    ),
    _NumberSpec(
        key="sleep_brightness",
        state_key="slp_bright",
        translation_key="sleep_brightness",
        min_value=0,
        max_value=100,
        step=1,
        unit=PERCENTAGE,
        mode=NumberMode.SLIDER,
        entity_category=EntityCategory.CONFIG,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: KlyqaAirPurifierConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up configurable number entities."""
    coordinator = entry.runtime_data
    if not coordinator.data:
        return
    entities = [
        KlyqaNumber(coordinator, local_id, spec)
        for local_id in coordinator.data
        for spec in NUMBER_SPECS
    ]
    async_add_entities(entities)


class KlyqaNumber(KlyqaAirPurifierEntity, NumberEntity):
    """Number entity controlling a numeric KL-AP50 property."""

    def __init__(
        self,
        coordinator: KlyqaAirPurifierCoordinator,
        local_device_id: str,
        spec: _NumberSpec,
    ) -> None:
        """Initialize the number entity."""
        super().__init__(coordinator, local_device_id, spec.key)
        self._spec = spec
        self._attr_translation_key = spec.translation_key
        self._attr_native_min_value = spec.min_value
        self._attr_native_max_value = spec.max_value
        self._attr_native_step = spec.step
        self._attr_native_unit_of_measurement = spec.unit
        self._attr_mode = spec.mode
        self._attr_entity_category = spec.entity_category

    @property
    def native_value(self) -> float | None:
        """Return current numeric value."""
        runtime = self._runtime
        if runtime is None:
            return None
        val = runtime.state.get(self._spec.state_key)
        if isinstance(val, (int, float)) and not isinstance(val, bool):
            return float(val)
        return None

    async def async_set_native_value(self, value: float) -> None:
        """Send updated integer value to the device."""
        await self.coordinator.async_send_set(
            self._local_device_id,
            {self._spec.state_key: int(round(value))},
        )
