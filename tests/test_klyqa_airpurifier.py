"""Unit tests for the Klyqa Air Purifier (KL-AP50) API client and helpers."""

from __future__ import annotations

import importlib.util
import pathlib
import sys
import types
import unittest
from typing import Any

# Provide a minimal aiohttp stub when running unit tests outside Home Assistant.
if "aiohttp" not in sys.modules:
    _aiohttp = types.ModuleType("aiohttp")

    class _ClientError(Exception):
        pass

    class _ClientTimeout:
        def __init__(self, total: float | None = None) -> None:
            self.total = total

    class _ClientSession:
        pass

    _aiohttp.ClientError = _ClientError  # type: ignore[attr-defined]
    _aiohttp.ClientTimeout = _ClientTimeout  # type: ignore[attr-defined]
    _aiohttp.ClientSession = _ClientSession  # type: ignore[attr-defined]
    sys.modules["aiohttp"] = _aiohttp

_COMPONENT_DIR = (
    pathlib.Path(__file__).resolve().parent.parent
    / "custom_components"
    / "klyqa_airpurifier"
)


def _load_module(name: str, filename: str):
    spec = importlib.util.spec_from_file_location(name, _COMPONENT_DIR / filename)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


# Pre-load const as a pseudo-package submodule so api.py's relative import works.
_pkg = type(sys)("klyqa_airpurifier")
_pkg.__path__ = [str(_COMPONENT_DIR)]  # type: ignore[attr-defined]
sys.modules["klyqa_airpurifier"] = _pkg
const = _load_module("klyqa_airpurifier.const", "const.py")
api = _load_module("klyqa_airpurifier.api", "api.py")


class _FakeResponse:
    def __init__(self, status: int, payload: Any = None, text_body: str = "") -> None:
        self.status = status
        self._payload = payload
        self._text = text_body

    async def __aenter__(self) -> _FakeResponse:
        return self

    async def __aexit__(self, *args: object) -> None:
        return None

    async def json(self, content_type: str | None = None) -> Any:
        return self._payload

    async def text(self) -> str:
        return self._text


class _FakeSession:
    def __init__(self, responses: list[_FakeResponse]) -> None:
        self._responses = list(responses)
        self.calls: list[tuple[str, str, dict[str, Any] | None, dict[str, str]]] = []

    def request(
        self,
        method: str,
        url: str,
        json: dict[str, Any] | None = None,
        headers: dict[str, str] | None = None,
        timeout: Any = None,
    ) -> _FakeResponse:
        self.calls.append((method, url, json, headers or {}))
        return self._responses.pop(0)


class TestPureHelpers(unittest.TestCase):
    def test_parse_bool_state(self) -> None:
        self.assertIs(api.parse_bool_state(True), True)
        self.assertIs(api.parse_bool_state(False), False)
        self.assertIs(api.parse_bool_state("on"), True)
        self.assertIs(api.parse_bool_state("ON"), True)
        self.assertIs(api.parse_bool_state("off"), False)
        self.assertIs(api.parse_bool_state("true"), True)
        self.assertIs(api.parse_bool_state("false"), False)
        self.assertIs(api.parse_bool_state(1), True)
        self.assertIs(api.parse_bool_state(0), False)
        self.assertIsNone(api.parse_bool_state("auto"))
        self.assertIsNone(api.parse_bool_state(None))

    def test_find_state_key_case_insensitive(self) -> None:
        state = {"Power": "on", "pm25": 12, "FanSpeed": 2}
        self.assertEqual(api.find_state_key(state, ("power", "switch")), "Power")
        self.assertEqual(api.find_state_key(state, ("speed", "fanspeed")), "FanSpeed")
        self.assertIsNone(api.find_state_key(state, ("ionizer",)))

    def test_extract_power_payload_preserves_type(self) -> None:
        self.assertEqual(api.extract_power_payload("power", "on", False), "off")
        self.assertEqual(api.extract_power_payload("power", "off", True), "on")
        self.assertEqual(api.extract_power_payload("power", "ON", False), "off")
        self.assertIs(api.extract_power_payload("power", True, False), False)
        self.assertEqual(api.extract_power_payload("power", 1, False), 0)
        self.assertEqual(api.extract_power_payload("power", None, True), "on")

    def test_redact_sensitive(self) -> None:
        raw = {
            "email": "user@example.com",
            "password": "secret",
            "aesKey": "deadbeef",
            "accessToken": "tok123",
            "nested": {"access_token": "tok456", "name": "Air Klyna"},
        }
        redacted = api.redact_sensitive(raw)
        self.assertEqual(redacted["email"], "**REDACTED**")
        self.assertEqual(redacted["password"], "**REDACTED**")
        self.assertEqual(redacted["aesKey"], "**REDACTED**")
        self.assertEqual(redacted["accessToken"], "**REDACTED**")
        self.assertEqual(redacted["nested"]["access_token"], "**REDACTED**")
        self.assertEqual(redacted["nested"]["name"], "Air Klyna")

    def test_compute_filter_status_all_states(self) -> None:
        # Live payload from KL-AP50 with non-std fid value
        live_state = {
            "fremain_tm": 0,
            "ftotal_tm": 0,
            "fremoval_status": 0,
            "fid": "",
            "error": ["non-std fid value"],
        }
        self.assertEqual(api.compute_filter_status(live_state), "unrecognized_rfid")
        self.assertEqual(
            api.compute_filter_status({"fremoval_status": 1, "error": ["non-std fid value"]}),
            "removed",
        )
        self.assertEqual(
            api.compute_filter_status({"fremoval_status": 0, "ftotal_tm": 2000, "fremain_tm": 0}),
            "replace_now",
        )
        self.assertEqual(
            api.compute_filter_status({"fremoval_status": 0, "ftotal_tm": 2000, "fremain_tm": 200}),
            "replace_soon",
        )
        self.assertEqual(
            api.compute_filter_status({"fremoval_status": 0, "ftotal_tm": 2000, "fremain_tm": 1500}),
            "ok",
        )
        self.assertEqual(
            api.compute_filter_status({"fremoval_status": 0, "ftotal_tm": 0, "fremain_tm": 0, "fid": ""}),
            "unrecognized_rfid",
        )

    def test_compute_filter_remaining_percent(self) -> None:
        self.assertIsNone(api.compute_filter_remaining_percent({"ftotal_tm": 0, "fremain_tm": 0}))
        self.assertEqual(
            api.compute_filter_remaining_percent({"ftotal_tm": 2000, "fremain_tm": 500}),
            25,
        )
        self.assertEqual(
            api.compute_filter_remaining_percent({"ftotal_tm": 1000, "fremain_tm": 1500}),
            100,
        )
        self.assertEqual(
            api.compute_filter_remaining_percent({"ftotal_tm": 1000, "fremain_tm": -5}),
            0,
        )

    def test_brightness_conversions(self) -> None:
        self.assertEqual(api.ha_brightness_to_pct(0), 0)
        self.assertEqual(api.ha_brightness_to_pct(255), 100)
        self.assertEqual(api.ha_brightness_to_pct(-10), 0)
        self.assertEqual(api.ha_brightness_to_pct(300), 100)
        self.assertEqual(api.pct_to_ha_brightness(0), 0)
        self.assertEqual(api.pct_to_ha_brightness(100), 255)
        self.assertEqual(api.pct_to_ha_brightness(-5), 0)
        self.assertEqual(api.pct_to_ha_brightness(120), 255)
        pct = 69
        ha_val = api.pct_to_ha_brightness(pct)
        self.assertEqual(api.ha_brightness_to_pct(ha_val), pct)


class TestKlyqaCloudApi(unittest.IsolatedAsyncioTestCase):
    async def test_login_success_201_and_airpurifier_filter(self) -> None:
        session = _FakeSession(
            [
                _FakeResponse(201, {"accessToken": "jwt-token-1"}),
                _FakeResponse(
                    200,
                    {
                        "devices": [
                            {
                                "cloudDeviceId": "cloud-1",
                                "localDeviceId": "ACEBE69C3578",
                                "name": "Air Klyna ",
                                "productId": "@klyqa.cleaning.airpurifier1",
                                "aesKey": "super-secret-aes",
                            },
                            {
                                "cloudDeviceId": "cloud-2",
                                "localDeviceId": "BULB123",
                                "name": "Lampe",
                                "productId": "@klyqa.lighting.rgb-cw-ww.e27",
                            },
                        ]
                    },
                ),
            ]
        )
        client = api.KlyqaCloudApi(session, "user@example.com", "pw")
        devices = await client.async_get_airpurifiers()
        self.assertEqual(len(devices), 1)
        self.assertEqual(devices[0].local_device_id, "ACEBE69C3578")
        self.assertEqual(devices[0].cloud_device_id, "cloud-1")
        self.assertEqual(devices[0].name, "Air Klyna")
        self.assertEqual(devices[0].product_id, "@klyqa.cleaning.airpurifier1")
        self.assertNotIn("aesKey", devices[0].raw)
        self.assertNotIn("super-secret-aes", repr(devices[0]))

    async def test_login_invalid_auth(self) -> None:
        session = _FakeSession([_FakeResponse(401, text_body="Unauthorized")])
        client = api.KlyqaCloudApi(session, "user@example.com", "wrong")
        with self.assertRaises(api.KlyqaAuthError):
            await client.async_login()

    async def test_request_retries_once_on_401(self) -> None:
        session = _FakeSession(
            [
                _FakeResponse(200, {"accessToken": "tok-old"}),
                _FakeResponse(401, text_body="expired"),
                _FakeResponse(200, {"accessToken": "tok-new"}),
                _FakeResponse(200, {"status": "on", "aqi_num": 5}),
            ]
        )
        client = api.KlyqaCloudApi(session, "user@example.com", "pw")
        state = await client.async_get_device_state("cloud-1")
        self.assertEqual(state, {"status": "on", "aqi_num": 5})
        self.assertEqual(len(session.calls), 4)
        self.assertEqual(
            session.calls[-1][3]["Authorization"], "Bearer tok-new"
        )

    async def test_set_properties_state_primary_and_command_fallback(self) -> None:
        # Primary POST /state succeeds
        session_ok = _FakeSession(
            [
                _FakeResponse(200, {"accessToken": "tok-1"}),
                _FakeResponse(200, {"ok": True}),
            ]
        )
        client_ok = api.KlyqaCloudApi(session_ok, "user@example.com", "pw")
        await client_ok.async_set_properties("cloud-1", {"run_mode": 3, "status": "on"})
        self.assertTrue(session_ok.calls[1][1].endswith("/device/cloud-1/state"))
        self.assertEqual(
            session_ok.calls[1][2],
            {"payload": {"run_mode": 3, "status": "on"}},
        )

        # Fallback to /command when /state returns 404
        session_fb = _FakeSession(
            [
                _FakeResponse(200, {"accessToken": "tok-1"}),
                _FakeResponse(404, text_body="not found"),
                _FakeResponse(200, {"ok": True}),
            ]
        )
        client_fb = api.KlyqaCloudApi(session_fb, "user@example.com", "pw")
        await client_fb.async_set_properties("cloud-1", {"status": "off"})
        self.assertTrue(session_fb.calls[1][1].endswith("/device/cloud-1/state"))
        self.assertEqual(session_fb.calls[1][2], {"payload": {"status": "off"}})
        self.assertTrue(session_fb.calls[2][1].endswith("/device/cloud-1/command"))
        self.assertEqual(
            session_fb.calls[2][2],
            {"type": "request", "action": "set", "status": "off"},
        )


if __name__ == "__main__":
    unittest.main()
