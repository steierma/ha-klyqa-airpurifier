"""Fan platform for Klyqa Air Purifier (KL-AP50)."""

from __future__ import annotations

from typing import Any

from homeassistant.components.fan import FanEntity, FanEntityFeature
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.util.percentage import (
    ordered_list_item_to_percentage,
    percentage_to_ordered_list_item,
)

from .const import RUN_MODES, RUN_MODE_TO_INT
from .coordinator import KlyqaAirPurifierConfigEntry, KlyqaAirPurifierCoordinator
from .entity import KlyqaAirPurifierEntity

FAN_LEVEL_VALUES: list[int] = [1, 2, 3]
PRESET_MODES: list[str] = list(RUN_MODES.values())


async def async_setup_entry(
    hass: HomeAssistant,
    entry: KlyqaAirPurifierConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up fan entities for all Klyqa air purifiers."""
    coordinator = entry.runtime_data
    if not coordinator.data:
        return
    async_add_entities(
        KlyqaPurifierFan(coordinator, local_id) for local_id in coordinator.data
    )


class KlyqaPurifierFan(KlyqaAirPurifierEntity, FanEntity):
    """KL-AP50 (@klyqa.cleaning.airpurifier1) main fan entity."""

    _attr_translation_key = "air_purifier"
    _attr_name = None
    _attr_supported_features = (
        FanEntityFeature.TURN_ON
        | FanEntityFeature.TURN_OFF
        | FanEntityFeature.SET_SPEED
        | FanEntityFeature.PRESET_MODE
    )
    _attr_speed_count = len(FAN_LEVEL_VALUES)
    _attr_preset_modes = PRESET_MODES

    def __init__(
        self, coordinator: KlyqaAirPurifierCoordinator, local_device_id: str
    ) -> None:
        """Initialize the air purifier fan entity."""
        super().__init__(coordinator, local_device_id, "fan")

    def _state_dict(self) -> dict[str, Any]:
        runtime = self._runtime
        return runtime.state if runtime else {}

    @property
    def is_on(self) -> bool | None:
        """Return True if the air purifier is powered on."""
        status = self._state_dict().get("status")
        if status is None:
            return None
        return str(status).strip().lower() == "on"

    @property
    def percentage(self) -> int | None:
        """Return the current fan speed percentage."""
        if self.is_on is False:
            return 0
        level = self._state_dict().get("p_level")
        if isinstance(level, (int, float)) and not isinstance(level, bool):
            int_level = int(level)
            if int_level in FAN_LEVEL_VALUES:
                return ordered_list_item_to_percentage(FAN_LEVEL_VALUES, int_level)
        return None

    @property
    def preset_mode(self) -> str | None:
        """Return the active run mode ('manual', 'auto', 'sleep', 'pet')."""
        run_mode = self._state_dict().get("run_mode")
        if isinstance(run_mode, (int, float)) and not isinstance(run_mode, bool):
            return RUN_MODES.get(int(run_mode))
        return None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Expose compact non-sensitive state metadata."""
        runtime = self._runtime
        if runtime is None:
            return {}
        state = runtime.state
        return {
            "product_id": runtime.device.product_id,
            "p_level": state.get("p_level"),
            "run_mode": state.get("run_mode"),
            "aqi_num": state.get("aqi_num"),
            "errors": state.get("error", []),
        }

    async def async_turn_on(
        self,
        percentage: int | None = None,
        preset_mode: str | None = None,
        **kwargs: Any,
    ) -> None:
        """Turn the air purifier on, optionally applying speed or preset mode."""
        if percentage == 0:
            await self.async_turn_off()
            return
        payload: dict[str, Any] = {"status": "on"}
        if percentage is not None:
            level = percentage_to_ordered_list_item(FAN_LEVEL_VALUES, percentage)
            payload["run_mode"] = 0
            payload["p_level"] = level
        if preset_mode is not None and preset_mode in RUN_MODE_TO_INT:
            payload["run_mode"] = RUN_MODE_TO_INT[preset_mode]
        await self.coordinator.async_send_set(self._local_device_id, payload)

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Turn the air purifier off."""
        await self.coordinator.async_send_set(
            self._local_device_id, {"status": "off"}
        )

    async def async_set_percentage(self, percentage: int) -> None:
        """Set manual fan speed level (low=1, medium=2, high=3); 0 turns off."""
        if percentage == 0:
            await self.async_turn_off()
            return
        level = percentage_to_ordered_list_item(FAN_LEVEL_VALUES, percentage)
        await self.coordinator.async_send_set(
            self._local_device_id,
            {"status": "on", "run_mode": 0, "p_level": level},
        )

    async def async_set_preset_mode(self, preset_mode: str) -> None:
        """Set operating mode ('manual', 'auto', 'sleep', 'pet')."""
        mode_int = RUN_MODE_TO_INT.get(preset_mode)
        if mode_int is None:
            return
        await self.coordinator.async_send_set(
            self._local_device_id,
            {"status": "on", "run_mode": mode_int},
        )
