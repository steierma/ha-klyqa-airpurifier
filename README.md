# Klyqa Air Purifier (KL-AP50) for Home Assistant

[![Open your Home Assistant instance and open a repository inside the Home Assistant Community Store.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=steierma&repository=ha-klyqa-airpurifier&category=integration)

Unofficial Home Assistant custom integration for the **Klyqa KL-AP50** air purifier (*Klyqa Luftreiniger*, Qconnex cloud API, `@klyqa.cleaning.airpurifier1`), compatible with [HACS](https://hacs.xyz/).

> **Disclaimer:** This is an independent community integration and is not affiliated with, endorsed by, or supported by Klyqa.

## Supported Devices

- **Klyqa KL-AP50** (`@klyqa.cleaning.airpurifier1`)

## Screenshots

| Controls | Sensors & Configuration |
| :---: | :---: |
| ![Controls](https://raw.githubusercontent.com/steierma/ha-klyqa-airpurifier/main/docs/controls.png) | ![Sensors & Configuration](https://raw.githubusercontent.com/steierma/ha-klyqa-airpurifier/main/docs/sensors-config.png) |

| Diagnostics | Device Info |
| :---: | :---: |
| ![Diagnostics](https://raw.githubusercontent.com/steierma/ha-klyqa-airpurifier/main/docs/diagnostics.png) | ![Device Info](https://raw.githubusercontent.com/steierma/ha-klyqa-airpurifier/main/docs/device-info.png) |

## Requirements

- Home Assistant **2024.12.0** or newer
- A Klyqa account with your KL-AP50 air purifier paired

## Installation

### HACS (Custom Repository)

1. Open **HACS** in Home Assistant.
2. Open the menu in the top right and select **Custom repositories**.
3. Add the repository URL:
   ```text
   https://github.com/steierma/ha-klyqa-airpurifier
   ```
4. Select category **Integration** and click **Add**.
5. Search for **Klyqa Air Purifier (KL-AP50)**, install it, and restart Home Assistant.

### Manual Installation

1. Copy the `custom_components/klyqa_airpurifier` directory into your Home Assistant configuration directory under `<config>/custom_components/klyqa_airpurifier`.
2. Restart Home Assistant.

## Configuration

1. Go to **Settings → Devices & Services → Add Integration**.
2. Search for **Klyqa Air Purifier (KL-AP50)**.
3. Enter your **Klyqa email** and **password**.
   - Optionally enter a **local IP address** (reserved for future local control).

### Options & Maintenance

- **Polling interval:** Configurable between **10** and **600** seconds (default: `30` s) via the integration's **Configure** dialog.
- **Re-authentication:** Handled automatically via the Home Assistant re-auth flow if your password changes or authentication fails.
- **Diagnostics:** Available on the device/integration page with automatic redaction of credentials and tokens.

## Entities

### Fan
- **Air Purifier** — Power control, fan speeds (`low`, `medium`, `high`), and preset modes (`manual`, `auto`, `sleep`, `pet`)

### Light
- **RGB Ring Light**
- **Panel Light**

### Select
- **Operating Mode** (`manual`, `auto`, `sleep`, `pet`)
- **Fan Level** (`low`, `medium`, `high`)

### Number
- **Pet mode duration**
- **Sleep mode brightness**

### Switch
- **Ionizer**
- **AQI light ring**
- **Child lock**
- **Key tone**
- **Auto-resume on power loss**

### Sensor
- **PM2.5**
- **Air quality** (`excellent`, `good`, `slightly_polluted`, `heavily_polluted`)
- **Air volume**
- **Filter status** (`ok`, `replace_soon`, `replace_now`, `removed`, `unrecognized_rfid`)
- **Filter remaining** (%)
- **Filter remaining hours**
- **Filter total hours**
- **Pet mode remaining time**
- **Total runtime**
- **Wi-Fi signal**
- **Device errors**
- **Product ID**

### Binary Sensor
- **Cloud connection**
- **Filter removed**
- **Filter warning**
- **Tilt alarm**
- **Ionizer active**

## Translations

- English (`en`)
- German (`de`)

## Development & Testing

Run the unit tests locally (no Home Assistant installation required):

```bash
python3 -m unittest discover -s tests -p "test_*.py" -v
```

## Issues & Feedback

Please report bugs or feature requests via [GitHub Issues](https://github.com/steierma/ha-klyqa-airpurifier/issues).

## License

This project is licensed under the [MIT License](LICENSE).
