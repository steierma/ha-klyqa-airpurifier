"""Async QConnex cloud API client and state parsing helpers for Klyqa KL-AP50."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from typing import Any
import uuid

import aiohttp

from .const import DEFAULT_BASE_URL, SENSITIVE_KEYS


class KlyqaApiError(Exception):
    """Base exception for Klyqa API errors."""


class KlyqaAuthError(KlyqaApiError):
    """Raised when Klyqa cloud authentication fails."""


class KlyqaConnectionError(KlyqaApiError):
    """Raised when Klyqa cloud cannot be reached or returns server errors."""


@dataclass(slots=True)
class KlyqaCloudDevice:
    """Representation of a Klyqa air purifier returned by /settings."""

    cloud_device_id: str
    local_device_id: str
    name: str
    product_id: str
    raw: dict[str, Any] = field(default_factory=dict, repr=False)


def parse_bool_state(value: Any) -> bool | None:
    """Parse common device boolean representations ('on'/'off', bool, 1/0)."""
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)) and value in (0, 1):
        return bool(value)
    if isinstance(value, str):
        norm = value.strip().lower()
        if norm in ("on", "true", "1", "yes"):
            return True
        if norm in ("off", "false", "0", "no"):
            return False
    return None


def find_state_key(state: dict[str, Any], candidates: tuple[str, ...]) -> str | None:
    """Find the first matching key in state (case-insensitive)."""
    lower_map = {k.lower(): k for k in state}
    for candidate in candidates:
        if candidate.lower() in lower_map:
            return lower_map[candidate.lower()]
    return None


def extract_power_payload(key: str, current_value: Any, turn_on: bool) -> Any:
    """Format a boolean command value matching the device's current type."""
    if isinstance(current_value, bool):
        return turn_on
    if isinstance(current_value, int) and not isinstance(current_value, bool):
        return 1 if turn_on else 0
    return "on" if turn_on else "off"


def ha_brightness_to_pct(ha_brightness: int) -> int:
    """Convert Home Assistant brightness (0..255) to percentage (0..100)."""
    clamped = max(0, min(255, int(ha_brightness)))
    return round(clamped * 100 / 255)


def pct_to_ha_brightness(pct: int) -> int:
    """Convert percentage brightness (0..100) to Home Assistant brightness (0..255)."""
    clamped = max(0, min(100, int(pct)))
    return round(clamped * 255 / 100)


def compute_filter_remaining_percent(state: dict[str, Any]) -> int | None:
    """Compute remaining filter percentage from fremain_tm and ftotal_tm."""
    total = state.get("ftotal_tm")
    remaining = state.get("fremain_tm")
    if not isinstance(total, (int, float)) or total <= 0:
        return None
    if not isinstance(remaining, (int, float)):
        return None
    pct = round(remaining * 100 / total)
    return max(0, min(100, pct))


def compute_filter_status(state: dict[str, Any]) -> str:
    """Derive normalized filter status from KL-AP50 state fields."""
    if state.get("fremoval_status") == 1:
        return "removed"
    errors = state.get("error") or []
    error_list = [str(e).lower() for e in errors] if isinstance(errors, list) else []
    total = state.get("ftotal_tm") or 0
    remaining = state.get("fremain_tm") or 0
    fid = str(state.get("fid") or "").strip()
    if any("fid" in err for err in error_list) or (total == 0 and not fid):
        return "unrecognized_rfid"
    if isinstance(total, (int, float)) and total > 0:
        if remaining <= 0:
            return "replace_now"
        if (remaining / total) <= 0.10:
            return "replace_soon"
    return "ok"


def redact_sensitive(data: Any) -> Any:
    """Recursively redact sensitive fields for diagnostics output."""
    if isinstance(data, dict):
        return {
            k: ("**REDACTED**" if k.lower() in SENSITIVE_KEYS else redact_sensitive(v))
            for k, v in data.items()
        }
    if isinstance(data, list):
        return [redact_sensitive(item) for item in data]
    return data


class KlyqaCloudApi:
    """Async client for the Klyqa / QConnex cloud API."""

    def __init__(
        self,
        session: aiohttp.ClientSession,
        email: str,
        password: str,
        base_url: str = DEFAULT_BASE_URL,
    ) -> None:
        """Initialize the API client."""
        self._session = session
        self._email = email
        self._password = password
        self._base_url = base_url.rstrip("/")
        self._access_token: str | None = None

    @staticmethod
    def _default_headers(token: str | None = None) -> dict[str, str]:
        headers = {
            "X-Request-Id": str(uuid.uuid4()),
            "Accept": "application/json",
            "Content-Type": "application/json",
        }
        if token:
            headers["Authorization"] = f"Bearer {token}"
        return headers

    async def async_login(self) -> str:
        """Authenticate against POST /auth/login and store the bearer token."""
        url = f"{self._base_url}/auth/login"
        payload = {"email": self._email, "password": self._password}
        try:
            async with self._session.request(
                "POST",
                url,
                json=payload,
                headers=self._default_headers(),
                timeout=aiohttp.ClientTimeout(total=15),
            ) as resp:
                if resp.status in (401, 403):
                    raise KlyqaAuthError("Invalid Klyqa credentials")
                if resp.status not in (200, 201):
                    body = await resp.text()
                    raise KlyqaConnectionError(
                        f"Login failed with HTTP {resp.status}: {body[:200]}"
                    )
                data = await resp.json(content_type=None)
        except (aiohttp.ClientError, asyncio.TimeoutError) as err:
            raise KlyqaConnectionError(f"Error connecting to Klyqa cloud: {err}") from err

        token = data.get("accessToken") if isinstance(data, dict) else None
        if not token:
            raise KlyqaAuthError("Missing accessToken in Klyqa login response")
        self._access_token = str(token)
        return self._access_token

    async def _async_request(
        self,
        method: str,
        path: str,
        json_data: dict[str, Any] | None = None,
        retry_auth: bool = True,
    ) -> tuple[int, Any]:
        if not self._access_token:
            await self.async_login()

        url = f"{self._base_url}/{path.lstrip('/')}"
        try:
            async with self._session.request(
                method,
                url,
                json=json_data,
                headers=self._default_headers(self._access_token),
                timeout=aiohttp.ClientTimeout(total=20),
            ) as resp:
                if resp.status in (401, 403) and retry_auth:
                    await self.async_login()
                    return await self._async_request(
                        method, path, json_data=json_data, retry_auth=False
                    )
                if resp.status in (401, 403):
                    raise KlyqaAuthError("Klyqa cloud rejected bearer token")
                if resp.status >= 500:
                    body = await resp.text()
                    raise KlyqaConnectionError(
                        f"Klyqa cloud HTTP {resp.status}: {body[:200]}"
                    )
                if resp.status in (200, 201):
                    return resp.status, await resp.json(content_type=None)
                return resp.status, await resp.text()
        except (aiohttp.ClientError, asyncio.TimeoutError) as err:
            raise KlyqaConnectionError(f"Error requesting {path}: {err}") from err

    async def async_get_settings(self) -> dict[str, Any]:
        """Fetch account settings and onboarded device list."""
        status, data = await self._async_request("GET", "settings")
        if status != 200 or not isinstance(data, dict):
            raise KlyqaApiError(f"Unexpected /settings response ({status})")
        return data

    async def async_get_airpurifiers(self) -> list[KlyqaCloudDevice]:
        """Return all air purifier devices from /settings."""
        settings = await self.async_get_settings()
        raw_devices = settings.get("devices") or []
        purifiers: list[KlyqaCloudDevice] = []
        for item in raw_devices:
            if not isinstance(item, dict):
                continue
            product_id = str(item.get("productId") or "")
            if "airpurifier" not in product_id.lower():
                continue
            cloud_id = str(item.get("cloudDeviceId") or "")
            local_id = str(item.get("localDeviceId") or cloud_id)
            name = str(item.get("name") or "Klyqa Air Purifier").strip()
            safe_raw = {k: v for k, v in item.items() if k.lower() not in SENSITIVE_KEYS}
            purifiers.append(
                KlyqaCloudDevice(
                    cloud_device_id=cloud_id,
                    local_device_id=local_id,
                    name=name or "Klyqa Air Purifier",
                    product_id=product_id,
                    raw=safe_raw,
                )
            )
        return purifiers

    async def async_get_product_config(self, product_id: str) -> dict[str, Any] | None:
        """Fetch the product schema/traits from /config/product/{product_id}."""
        if not product_id:
            return None
        status, data = await self._async_request("GET", f"config/product/{product_id}")
        if status == 200 and isinstance(data, dict):
            return data
        return None

    async def async_get_device_state(self, cloud_device_id: str) -> dict[str, Any]:
        """Fetch live device state from GET /device/{cloud_device_id}/state."""
        status, data = await self._async_request("GET", f"device/{cloud_device_id}/state")
        if status != 200 or not isinstance(data, dict):
            raise KlyqaConnectionError(
                f"Failed to read state for {cloud_device_id}: HTTP {status}"
            )
        return data

    async def async_set_properties(
        self, cloud_device_id: str, properties: dict[str, Any]
    ) -> dict[str, Any] | None:
        """Send property updates via /state (primary) with fallback to /command."""
        status, data = await self._async_request(
            "POST",
            f"device/{cloud_device_id}/state",
            json_data={"payload": properties},
        )
        if status in (200, 201):
            return data if isinstance(data, dict) else {"result": data}

        if status in (400, 404, 405):
            command_payload = {"type": "request", "action": "set", **properties}
            status2, data2 = await self._async_request(
                "POST",
                f"device/{cloud_device_id}/command",
                json_data=command_payload,
            )
            if status2 in (200, 201):
                return data2 if isinstance(data2, dict) else {"result": data2}
            raise KlyqaApiError(
                f"Failed sending command to {cloud_device_id}: HTTP {status2}"
            )

        raise KlyqaApiError(
            f"Failed setting properties on {cloud_device_id}: HTTP {status}"
        )
