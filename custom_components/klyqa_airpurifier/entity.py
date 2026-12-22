"""Base entity for Klyqa Air Purifier (KL-AP50)."""

from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, MANUFACTURER
from .coordinator import KlyqaAirPurifierCoordinator, KlyqaPurifierRuntimeData


class KlyqaAirPurifierEntity(CoordinatorEntity[KlyqaAirPurifierCoordinator]):
    """Base entity bound to one Klyqa air purifier."""

    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: KlyqaAirPurifierCoordinator,
        local_device_id: str,
        key: str,
    ) -> None:
        """Initialize the entity."""
        super().__init__(coordinator)
        self._local_device_id = local_device_id
        self._attr_unique_id = f"{local_device_id}_{key}"
        runtime = coordinator.data[local_device_id]
        raw = runtime.device.raw
        sw_version = raw.get("firmwareVersion")
        hw_version = raw.get("hardwareRevision")
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, local_device_id)},
            manufacturer=MANUFACTURER,
            model=runtime.device.product_id,
            name=runtime.device.name,
            sw_version=str(sw_version) if sw_version is not None else None,
            hw_version=str(hw_version) if hw_version is not None else None,
        )

    @property
    def _runtime(self) -> KlyqaPurifierRuntimeData | None:
        if not self.coordinator.data:
            return None
        return self.coordinator.data.get(self._local_device_id)

    @property
    def available(self) -> bool:
        """Return True if coordinator succeeded and device exists in data."""
        return super().available and self._runtime is not None
