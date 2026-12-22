"""Switch platform for Klyqa Air Purifier (KL-AP50)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .api import parse_bool_state
from .coordinator import KlyqaAirPurifierConfigEntry, KlyqaAirPurifierCoordinator
from .entity import KlyqaAirPurifierEntity


@dataclass(frozen=True, slots=True)
class _SwitchSpec:
    key: str
    state_key: str
    translation_key: str
    entity_category: EntityCategory | None = None


SWITCH_SPECS: tuple[_SwitchSpec, ...] = (
    _SwitchSpec("ionizer", "anion_switch", "ionizer"),
    _SwitchSpec("aqi_light", "aqil_switch", "aqi_light"),
    _SwitchSpec("child_lock", "child_lock", "child_lock"),
    _SwitchSpec("key_tone", "key_tone", "key_tone", EntityCategory.CONFIG),
    _SwitchSpec("boot_mode", "boot_mode", "boot_mode", EntityCategory.CONFIG),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: KlyqaAirPurifierConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up KL-AP50 switches."""
    coordinator = entry.runtime_data
    if not coordinator.data:
        return
    entities = [
        KlyqaSwitch(coordinator, local_id, spec)
        for local_id in coordinator.data
        for spec in SWITCH_SPECS
    ]
    async_add_entities(entities)


class KlyqaSwitch(KlyqaAirPurifierEntity, SwitchEntity):
    """Switch entity mapped to a 0/1 toggle property on KL-AP50."""

    def __init__(
        self,
        coordinator: KlyqaAirPurifierCoordinator,
        local_device_id: str,
        spec: _SwitchSpec,
    ) -> None:
        """Initialize the switch entity."""
        super().__init__(coordinator, local_device_id, spec.key)
        self._spec = spec
        self._attr_translation_key = spec.translation_key
        self._attr_entity_category = spec.entity_category

    @property
    def is_on(self) -> bool | None:
        """Return True if the switch is active."""
        runtime = self._runtime
        if runtime is None:
            return None
        return parse_bool_state(runtime.state.get(self._spec.state_key))

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Enable the switch (value 1)."""
        await self.coordinator.async_send_set(
            self._local_device_id, {self._spec.state_key: 1}
        )

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Disable the switch (value 0)."""
        await self.coordinator.async_send_set(
            self._local_device_id, {self._spec.state_key: 0}
        )
