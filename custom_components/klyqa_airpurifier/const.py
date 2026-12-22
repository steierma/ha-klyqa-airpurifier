"""Constants for the Klyqa Air Purifier (KL-AP50) integration."""

from __future__ import annotations

from typing import Final

DOMAIN: Final = "klyqa_airpurifier"
MANUFACTURER: Final = "Klyqa"

DEFAULT_BASE_URL: Final = "https://app-api.prod.qconnex.io"
DEFAULT_SCAN_INTERVAL: Final = 30
MIN_SCAN_INTERVAL: Final = 10
MAX_SCAN_INTERVAL: Final = 600

CONF_LOCAL_HOST: Final = "local_host"
CONF_SCAN_INTERVAL: Final = "scan_interval"

PLATFORMS: Final = [
    "fan",
    "light",
    "select",
    "number",
    "switch",
    "sensor",
    "binary_sensor",
]

RUN_MODES: Final[dict[int, str]] = {
    0: "manual",
    1: "auto",
    2: "sleep",
    3: "pet",
}
RUN_MODE_TO_INT: Final[dict[str, int]] = {v: k for k, v in RUN_MODES.items()}

FAN_SPEED_LEVELS: Final[dict[int, str]] = {
    1: "low",
    2: "medium",
    3: "high",
}
FAN_SPEED_TO_INT: Final[dict[str, int]] = {v: k for k, v in FAN_SPEED_LEVELS.items()}

AQI_GRADES: Final[dict[int, str]] = {
    0: "excellent",
    1: "good",
    2: "slightly_polluted",
    3: "heavily_polluted",
}

FILTER_TYPES: Final[dict[int, str]] = {
    0: "standard",
    1: "pet",
    2: "allergy",
}

FILTER_STATUS_OPTIONS: Final[list[str]] = [
    "ok",
    "replace_soon",
    "replace_now",
    "removed",
    "unrecognized_rfid",
]

POWER_KEYS: Final = ("status", "power", "switch", "on")
SPEED_KEYS: Final = ("p_level", "speed", "fanspeed", "fan_speed", "fan_level", "level")
MODE_KEYS: Final = ("run_mode", "mode", "workmode", "work_mode")

SENSITIVE_KEYS: Final = frozenset(
    {"email", "password", "aeskey", "aes_key", "accesstoken", "access_token", "token"}
)
