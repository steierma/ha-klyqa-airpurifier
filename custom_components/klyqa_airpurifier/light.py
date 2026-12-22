"""Light platform for Klyqa Air Purifier (KL-AP50)."""

from __future__ import annotations

from typing import Any

from homeassistant.components.light import (
    ATTR_BRIGHTNESS,
    ATTR_RGB_COLOR,
    ColorMode,
    LightEntity,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .api import ha_brightness_to_pct, pct_to_ha_brightness
from .coordinator import KlyqaAirPurifierConfigEntry, KlyqaAirPurifierCoordinator
from .entity import KlyqaAirPurifierEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: KlyqaAirPurifierConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up RGB ring and control panel light entities for Klyqa KL-AP50."""
    coordinator = entry.runtime_data
    if not coordinator.data:
        return
    entities: list[LightEntity] = []
    for local_id in coordinator.data:
        entities.append(KlyqaAmbientRgbLight(coordinator, local_id))
        entities.append(KlyqaPanelLight(coordinator, local_id))
    async_add_entities(entities)


class KlyqaAmbientRgbLight(KlyqaAirPurifierEntity, LightEntity):
    """RGB ambient light ring controlled via les, brightness, and color."""

    _attr_translation_key = "ambient_light"
    _attr_supported_color_modes = {ColorMode.RGB}
    _attr_color_mode = ColorMode.RGB

    def __init__(
        self, coordinator: KlyqaAirPurifierCoordinator, local_device_id: str
    ) -> None:
        """Initialize the RGB ambient light."""
        super().__init__(coordinator, local_device_id, "ambient_light")

    @property
    def is_on(self) -> bool | None:
        """Return True if the ambient light is on."""
        runtime = self._runtime
        if runtime is None:
            return None
        les = runtime.state.get("les")
        if les is None:
            return None
        return str(les).strip().lower() == "on"

    @property
    def brightness(self) -> int | None:
        """Return brightness mapped to 0..255."""
        runtime = self._runtime
        if runtime is None:
            return None
        br = runtime.state.get("brightness")
        if isinstance(br, dict):
            pct = br.get("percentage")
            if isinstance(pct, (int, float)):
                return pct_to_ha_brightness(int(pct))
        return None

    @property
    def rgb_color(self) -> tuple[int, int, int] | None:
        """Return current RGB color tuple."""
        runtime = self._runtime
        if runtime is None:
            return None
        color = runtime.state.get("color")
        if isinstance(color, dict):
            return (
                int(color.get("red", 0)),
                int(color.get("green", 0)),
                int(color.get("blue", 0)),
            )
        return None

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Turn ambient light on and optionally set brightness or RGB color."""
        payload: dict[str, Any] = {"les": "on"}
        if ATTR_BRIGHTNESS in kwargs:
            payload["brightness"] = {
                "percentage": ha_brightness_to_pct(kwargs[ATTR_BRIGHTNESS])
            }
        if ATTR_RGB_COLOR in kwargs:
            r, g, b = kwargs[ATTR_RGB_COLOR]
            payload["color"] = {"red": int(r), "green": int(g), "blue": int(b)}
        await self.coordinator.async_send_set(self._local_device_id, payload)

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Turn ambient light off."""
        await self.coordinator.async_send_set(
            self._local_device_id, {"les": "off"}
        )


class KlyqaPanelLight(KlyqaAirPurifierEntity, LightEntity):
    """Control panel display illumination controlled via pl_switch and pl_brightness."""

    _attr_translation_key = "panel_light"
    _attr_supported_color_modes = {ColorMode.BRIGHTNESS}
    _attr_color_mode = ColorMode.BRIGHTNESS

    def __init__(
        self, coordinator: KlyqaAirPurifierCoordinator, local_device_id: str
    ) -> None:
        """Initialize the panel light."""
        super().__init__(coordinator, local_device_id, "panel_light")

    @property
    def is_on(self) -> bool | None:
        """Return True if the panel light is enabled."""
        runtime = self._runtime
        if runtime is None:
            return None
        val = runtime.state.get("pl_switch")
        if val is None:
            return None
        return bool(val)

    @property
    def brightness(self) -> int | None:
        """Return panel brightness mapped to 0..255."""
        runtime = self._runtime
        if runtime is None:
            return None
        pct = runtime.state.get("pl_brightness")
        if isinstance(pct, (int, float)):
            return pct_to_ha_brightness(int(pct))
        return None

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Turn panel light on and optionally set brightness."""
        payload: dict[str, Any] = {"pl_switch": 1}
        if ATTR_BRIGHTNESS in kwargs:
            payload["pl_brightness"] = ha_brightness_to_pct(kwargs[ATTR_BRIGHTNESS])
        await self.coordinator.async_send_set(self._local_device_id, payload)

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Turn panel light off."""
        await self.coordinator.async_send_set(
            self._local_device_id, {"pl_switch": 0}
        )
