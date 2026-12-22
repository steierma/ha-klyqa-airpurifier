"""Diagnostics support for Klyqa Air Purifier (KL-AP50)."""

from __future__ import annotations

from typing import Any

from .api import redact_sensitive
from .coordinator import KlyqaAirPurifierConfigEntry


async def async_get_config_entry_diagnostics(
    hass: Any, entry: KlyqaAirPurifierConfigEntry
) -> dict[str, Any]:
    """Return redacted diagnostics including product schema and raw device state."""
    coordinator = entry.runtime_data
    devices_diag: list[dict[str, Any]] = []
    product_configs: dict[str, Any] = {}

    if coordinator.data:
        for local_id, runtime in coordinator.data.items():
            devices_diag.append(
                {
                    "local_device_id": local_id,
                    "cloud_device_id": runtime.device.cloud_device_id,
                    "name": runtime.device.name,
                    "product_id": runtime.device.product_id,
                    "raw_device": runtime.device.raw,
                    "state": runtime.state,
                }
            )
            if runtime.product_config is not None:
                product_configs[runtime.device.product_id] = runtime.product_config

    return redact_sensitive(
        {
            "entry": {
                "data": dict(entry.data),
                "options": dict(entry.options),
            },
            "product_configs": product_configs,
            "devices": devices_diag,
        }
    )
