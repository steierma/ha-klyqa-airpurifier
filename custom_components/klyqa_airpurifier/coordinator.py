"""DataUpdateCoordinator for Klyqa Air Purifier (KL-AP50)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta
import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_EMAIL, CONF_PASSWORD
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed, HomeAssistantError
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import (
    KlyqaApiError,
    KlyqaAuthError,
    KlyqaCloudApi,
    KlyqaCloudDevice,
    KlyqaConnectionError,
)
from .const import CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL, DOMAIN

_LOGGER = logging.getLogger(__name__)


@dataclass(slots=True)
class KlyqaPurifierRuntimeData:
    """Combined device metadata, live state, and product schema."""

    device: KlyqaCloudDevice
    state: dict[str, Any]
    product_config: dict[str, Any] | None = None


type KlyqaAirPurifierConfigEntry = ConfigEntry[KlyqaAirPurifierCoordinator]


class KlyqaAirPurifierCoordinator(
    DataUpdateCoordinator[dict[str, KlyqaPurifierRuntimeData]]
):
    """Coordinator managing Klyqa cloud polling and device commands."""

    config_entry: KlyqaAirPurifierConfigEntry

    def __init__(
        self,
        hass: HomeAssistant,
        entry: KlyqaAirPurifierConfigEntry,
    ) -> None:
        """Initialize the coordinator."""
        scan_seconds = int(
            entry.options.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL)
        )
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=f"{DOMAIN}_{entry.entry_id}",
            update_interval=timedelta(seconds=scan_seconds),
        )
        self.api = KlyqaCloudApi(
            async_get_clientsession(hass),
            entry.data[CONF_EMAIL],
            entry.data[CONF_PASSWORD],
        )
        self._devices: dict[str, KlyqaCloudDevice] = {}
        self._product_configs: dict[str, dict[str, Any] | None] = {}

    async def _async_update_data(self) -> dict[str, KlyqaPurifierRuntimeData]:
        """Fetch device list (once) and latest state for all air purifiers."""
        try:
            if not self._devices:
                purifiers = await self.api.async_get_airpurifiers()
                self._devices = {dev.local_device_id: dev for dev in purifiers}
                for dev in purifiers:
                    if dev.product_id not in self._product_configs:
                        self._product_configs[dev.product_id] = (
                            await self.api.async_get_product_config(dev.product_id)
                        )

            result: dict[str, KlyqaPurifierRuntimeData] = {}
            for local_id, dev in self._devices.items():
                state = await self.api.async_get_device_state(dev.cloud_device_id)
                result[local_id] = KlyqaPurifierRuntimeData(
                    device=dev,
                    state=state,
                    product_config=self._product_configs.get(dev.product_id),
                )
            return result
        except KlyqaAuthError as err:
            raise ConfigEntryAuthFailed("Klyqa cloud authentication failed") from err
        except (KlyqaConnectionError, KlyqaApiError) as err:
            raise UpdateFailed(f"Error updating Klyqa air purifier: {err}") from err

    async def async_send_set(
        self, local_device_id: str, properties: dict[str, Any]
    ) -> None:
        """Send a property update to the device and refresh coordinator state."""
        runtime = self.data.get(local_device_id) if self.data else None
        if runtime is None:
            raise HomeAssistantError(f"Unknown Klyqa device: {local_device_id}")
        try:
            await self.api.async_set_properties(
                runtime.device.cloud_device_id, properties
            )
        except KlyqaAuthError as err:
            raise ConfigEntryAuthFailed("Klyqa cloud authentication failed") from err
        except (KlyqaConnectionError, KlyqaApiError) as err:
            raise HomeAssistantError(
                f"Failed sending command to {runtime.device.name}: {err}"
            ) from err
        await self.async_request_refresh()
