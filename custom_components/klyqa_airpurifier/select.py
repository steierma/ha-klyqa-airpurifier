"""Select platform for Klyqa Air Purifier (KL-AP50)."""

from __future__ import annotations

from homeassistant.components.select import SelectEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import (
    FAN_SPEED_LEVELS,
    FAN_SPEED_TO_INT,
    RUN_MODES,
    RUN_MODE_TO_INT,
)
from .coordinator import KlyqaAirPurifierConfigEntry, KlyqaAirPurifierCoordinator
from .entity import KlyqaAirPurifierEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: KlyqaAirPurifierConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up mode and fan level select entities."""
    coordinator = entry.runtime_data
    if not coordinator.data:
        return
    entities: list[SelectEntity] = []
    for local_id in coordinator.data:
        entities.append(KlyqaRunModeSelect(coordinator, local_id))
        entities.append(KlyqaFanLevelSelect(coordinator, local_id))
    async_add_entities(entities)


class KlyqaRunModeSelect(KlyqaAirPurifierEntity, SelectEntity):
    """Select entity for KL-AP50 operating mode (manual, auto, sleep, pet)."""

    _attr_translation_key = "run_mode"
    _attr_options = list(RUN_MODES.values())

    def __init__(
        self, coordinator: KlyqaAirPurifierCoordinator, local_device_id: str
    ) -> None:
        """Initialize the run mode select entity."""
        super().__init__(coordinator, local_device_id, "run_mode")

    @property
    def current_option(self) -> str | None:
        """Return the currently active operating mode."""
        runtime = self._runtime
        if runtime is None:
            return None
        val = runtime.state.get("run_mode")
        if isinstance(val, (int, float)) and not isinstance(val, bool):
            return RUN_MODES.get(int(val))
        return None

    async def async_select_option(self, option: str) -> None:
        """Switch operating mode and ensure purifier is powered on."""
        mode_int = RUN_MODE_TO_INT.get(option)
        if mode_int is None:
            return
        await self.coordinator.async_send_set(
            self._local_device_id,
            {"status": "on", "run_mode": mode_int},
        )


class KlyqaFanLevelSelect(KlyqaAirPurifierEntity, SelectEntity):
    """Select entity for KL-AP50 fan speed (low, medium, high)."""

    _attr_translation_key = "fan_level"
    _attr_options = list(FAN_SPEED_LEVELS.values())

    def __init__(
        self, coordinator: KlyqaAirPurifierCoordinator, local_device_id: str
    ) -> None:
        """Initialize the fan level select entity."""
        super().__init__(coordinator, local_device_id, "fan_level")

    @property
    def current_option(self) -> str | None:
        """Return the currently active fan speed level."""
        runtime = self._runtime
        if runtime is None:
            return None
        val = runtime.state.get("p_level")
        if isinstance(val, (int, float)) and not isinstance(val, bool):
            return FAN_SPEED_LEVELS.get(int(val))
        return None

    async def async_select_option(self, option: str) -> None:
        """Set manual fan speed level and switch to manual mode."""
        level_int = FAN_SPEED_TO_INT.get(option)
        if level_int is None:
            return
        await self.coordinator.async_send_set(
            self._local_device_id,
            {"status": "on", "run_mode": 0, "p_level": level_int},
        )
