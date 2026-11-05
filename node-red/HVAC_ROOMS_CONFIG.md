# HVAC Rooms Config Reference

Source file: `node-red/hvac_rooms_config.json`

This document contains **all current values** from the config and explanatory comments on how each field is used.

## 1) Full values snapshot

```json
{
  "global_settings": {
    "diag_logging": false,
    "outdoor_temp_sensor": "sensor.avg_temp_outdoor",
    "winter_threshold": 15,
    "summer_threshold": 22,
    "summer_cooling_target": 24,
    "base_temp_low": 17,
    "base_temp_mid": 20,
    "base_temp_comfort": 22,
    "fallback_outdoor_temp": 10,
    "min_target_temp": 8,
    "max_target_temp": 30,
    "home_zone": "zone.home",
    "quiet_mode_hysteresis": 1,
    "ac_heat_on_delta": 0.7,
    "ac_heat_on_delta_boost": 1.0,
    "ac_heat_off_delta": 0,
    "radiator_preheat_minutes": 30,
    "radiator_heating_offset": 2,
    "ac_delay_thresholds": [
      { "deficit": 1.0,  "delay_minutes": 0  },
      { "deficit": 0.5,  "delay_minutes": 10 },
      { "deficit": 0.25, "delay_minutes": 30 }
    ]
  },
  "rooms": {
    "salon": {
      "name": "Salon",
      "climate_entities": {
        "climate.klima_salon": {
          "device_id": "ec470091a5400f476a850cc838f968c3",
          "quiet_switch": "switch.klima_salon_quiet",
          "hvac_mode": "heat_and_cool",
          "supports_preset": false,
          "supports_off": true,
          "cool_schedule": {
            "enabled": true,
            "days": [0, 1, 2, 3, 4, 5, 6],
            "start_time": "00:00:00",
            "end_time": "23:59:59"
          }
        },
        "climate.grzejnik_salon_l": {
          "supports_preset": true,
          "supports_off": false,
          "hvac_mode": "heat_only"
        },
        "climate.grzejnik_salon_r": {
          "supports_preset": true,
          "supports_off": false,
          "hvac_mode": "heat_only"
        }
      }
    },
    "krystiana": {
      "name": "Krystiana",
      "climate_entities": {
        "climate.klima_krystiana": {
          "device_id": "8019f2daefd0efc64bb7cb5f40d749f4",
          "quiet_switch": "switch.klima_krystiana_quiet",
          "hvac_mode": "heat_and_cool",
          "supports_preset": false,
          "supports_off": true,
          "cool_schedule": {
            "enabled": true,
            "days": [0, 1, 2, 3, 4, 5, 6],
            "start_time": "00:00:00",
            "end_time": "23:59:59"
          }
        },
        "climate.grzejnik_krystiana": {
          "supports_preset": false,
          "supports_off": true,
          "hvac_mode": "heat_only"
        }
      }
    },
    "weroniki": {
      "name": "Weroniki",
      "climate_entities": {
        "climate.klima_weroniki": {
          "device_id": "02d4c5b41035fa51e8affafade690dcb",
          "quiet_switch": "switch.klima_weroniki_quiet",
          "hvac_mode": "heat_and_cool",
          "supports_preset": false,
          "supports_off": true,
          "cool_schedule": {
            "enabled": true,
            "days": [0, 1, 2, 3, 4, 5, 6],
            "start_time": "00:00:00",
            "end_time": "23:59:59"
          }
        },
        "climate.grzejnik_weroniki": {
          "supports_preset": true,
          "supports_off": false,
          "hvac_mode": "heat_only"
        }
      }
    },
    "sypialnia": {
      "name": "Sypialnia",
      "climate_entities": {
        "climate.klima_sypialnia": {
          "device_id": "3777de6e49d69864ead1e83f42f36729",
          "quiet_switch": "switch.klima_sypialnia_quiet",
          "hvac_mode": "heat_and_cool",
          "supports_preset": false,
          "supports_off": true,
          "cool_schedule": {
            "enabled": true,
            "days": [0, 1, 2, 3, 4, 5, 6],
            "start_time": "00:00:00",
            "end_time": "23:59:59"
          }
        },
        "climate.grzejnik_sypialnia": {
          "supports_preset": true,
          "supports_off": false,
          "hvac_mode": "heat_only"
        }
      }
    },
    "gabinet": {
      "name": "Gabinet",
      "climate_entities": {
        "climate.klima_gabinet": {
          "device_id": "f5d0b05a9ab57b2f348ecd7417a3ce3f",
          "quiet_switch": "switch.klima_gabinet_quiet",
          "hvac_mode": "heat_and_cool",
          "supports_preset": false,
          "supports_off": true,
          "cool_schedule": {
            "enabled": true,
            "days": [1, 2, 3, 4, 5],
            "start_time": "07:50:00",
            "end_time": "15:30:00"
          }
        },
        "climate.grzejnik_gabinet": {
          "supports_preset": false,
          "supports_off": true,
          "hvac_mode": "heat_only"
        }
      }
    },
    "lazienka": {
      "name": "Łazienka",
      "climate_entities": {
        "climate.grzejnik_lazienka": {
          "supports_preset": false,
          "supports_off": true,
          "hvac_mode": "heat_only"
        }
      }
    }
  }
}
```

## 2) Global settings: comments and usage

| Key | Value | Comment / usage |
|---|---:|---|
| `diag_logging` | `false` | Used. Set `true` to enable extra diagnostics in mode/AC command functions. |
| `outdoor_temp_sensor` | `sensor.avg_temp_outdoor` | Currently unused by `hvac_control_flow.json` (flow now uses hardcoded `sensor.avg_temp_outdoor`). Keep for compatibility or remove. |
| `winter_threshold` | `15` | Used. If outdoor temp is below this in auto season mode, logic goes to winter. |
| `summer_threshold` | `22` | Used. If outdoor temp is above this in auto season mode, logic goes to summer. |
| `summer_cooling_target` | `24` | Used. Summer target for rooms with AC units (`klima_*`). |
| `base_temp_low` | `17` | Used. Base low temperature for room temperature calculators. |
| `base_temp_mid` | `20` | Used. Base mid temperature and fallback when `var.target_temp_*` is missing. |
| `base_temp_comfort` | `22` | Used. Base comfort temperature for calculators. |
| `fallback_outdoor_temp` | `10` | Used. Fallback when outdoor sensor is unavailable/invalid. |
| `min_target_temp` | `8` | Used. Lower safety clamp for target temperature. |
| `max_target_temp` | `30` | Used. Upper safety clamp for target temperature. |
| `home_zone` | `zone.home` | Used. Occupancy source (`zone.home` count). |
| `quiet_mode_hysteresis` | `1` | Used. Quiet mode turns on when `abs(current - target) <= hysteresis`. |
| `radiator_heating_offset` | `2` | Currently unused by `hvac_control_flow.json`. Keep for future tuning or remove. |
| `ac_heat_on_delta` | `0.7` | Used. Winter AC heating starts when `target - current >= value`; smaller deficits are left to radiators. |
| `ac_heat_on_delta_boost` | `1.0` | Used. Winter AC start deficit when the target is above `base_temp_comfort` (morning boost). |
| `ac_heat_off_delta` | `0` | Used. Latched winter AC heating stops when `current >= target + value`. |
| `radiator_preheat_minutes` | `30` | Used. Winter radiators get an upcoming higher target this many minutes early; `0` disables. |
| `ac_delay_thresholds` | `[1.0→0, 0.5→10, 0.25→30]` | Used. Delay for AC cooling start based on temp deficit (`current - target`). |

### Optional global keys supported by flow (not present in current JSON)

- `ac_cool_on_delta` (default `0.3`)
- `ac_cool_off_delta` (default `0.2`)

## 3) Room-level field comments

These comments apply to every room under `rooms.<room>.climate_entities.<entity>`:

| Field | Comment / usage |
|---|---|
| `name` | Display label only. Currently not used by control logic. |
| `climate_entities` | Used. Source-of-truth map for room climate devices. |
| `device_id` | Currently unused by flow logic (metadata/inventory use). |
| `quiet_switch` | Currently unused directly. Quiet switch is derived dynamically from climate entity id as `switch.<climate_name>_quiet`. |
| `hvac_mode` | Currently unused metadata in this flow. Actual mode is computed by logic. |
| `supports_preset` | Currently unused by this flow. |
| `supports_off` | Used for radiator mode handling (`grzejnik_*`). If `false`, flow avoids sending HVAC `off`. |
| `cool_schedule.enabled/days/start_time/end_time` | Currently unused by this flow. AC room windows are hardcoded in function nodes. |

## 4) Room-by-room values + comments

### `salon`
- `name`: `Salon` (display only)
- `climate.klima_salon`
  - `device_id`: `ec470091a5400f476a850cc838f968c3` (currently unused)
  - `quiet_switch`: `switch.klima_salon_quiet` (currently unused directly)
  - `hvac_mode`: `heat_and_cool` (currently unused)
  - `supports_preset`: `false` (currently unused)
  - `supports_off`: `true` (ignored for AC path)
  - `cool_schedule`: enabled all days `00:00:00-23:59:59` (currently unused)
- `climate.grzejnik_salon_l`: `supports_preset=true`, `supports_off=false`, `hvac_mode=heat_only`
- `climate.grzejnik_salon_r`: `supports_preset=true`, `supports_off=false`, `hvac_mode=heat_only`

### `krystiana`
- `name`: `Krystiana` (display only)
- `climate.klima_krystiana`
  - `device_id`: `8019f2daefd0efc64bb7cb5f40d749f4` (currently unused)
  - `quiet_switch`: `switch.klima_krystiana_quiet` (currently unused directly)
  - `hvac_mode`: `heat_and_cool` (currently unused)
  - `supports_preset`: `false` (currently unused)
  - `supports_off`: `true` (ignored for AC path)
  - `cool_schedule`: enabled all days `00:00:00-23:59:59` (currently unused)
- `climate.grzejnik_krystiana`: `supports_preset=false`, `supports_off=true`, `hvac_mode=heat_only`

### `weroniki`
- `name`: `Weroniki` (display only)
- `climate.klima_weroniki`
  - `device_id`: `02d4c5b41035fa51e8affafade690dcb` (currently unused)
  - `quiet_switch`: `switch.klima_weroniki_quiet` (currently unused directly)
  - `hvac_mode`: `heat_and_cool` (currently unused)
  - `supports_preset`: `false` (currently unused)
  - `supports_off`: `true` (ignored for AC path)
  - `cool_schedule`: enabled all days `00:00:00-23:59:59` (currently unused)
- `climate.grzejnik_weroniki`: `supports_preset=true`, `supports_off=false`, `hvac_mode=heat_only`

### `sypialnia`
- `name`: `Sypialnia` (display only)
- `climate.klima_sypialnia`
  - `device_id`: `3777de6e49d69864ead1e83f42f36729` (currently unused)
  - `quiet_switch`: `switch.klima_sypialnia_quiet` (currently unused directly)
  - `hvac_mode`: `heat_and_cool` (currently unused)
  - `supports_preset`: `false` (currently unused)
  - `supports_off`: `true` (ignored for AC path)
  - `cool_schedule`: enabled all days `00:00:00-23:59:59` (currently unused)
- `climate.grzejnik_sypialnia`: `supports_preset=true`, `supports_off=false`, `hvac_mode=heat_only`

### `gabinet`
- `name`: `Gabinet` (display only)
- `climate.klima_gabinet`
  - `device_id`: `f5d0b05a9ab57b2f348ecd7417a3ce3f` (currently unused)
  - `quiet_switch`: `switch.klima_gabinet_quiet` (currently unused directly)
  - `hvac_mode`: `heat_and_cool` (currently unused)
  - `supports_preset`: `false` (currently unused)
  - `supports_off`: `true` (ignored for AC path)
  - `cool_schedule`: enabled weekdays `07:50:00-15:30:00` (currently unused)
- `climate.grzejnik_gabinet`: `supports_preset=false`, `supports_off=true`, `hvac_mode=heat_only`

### `lazienka`
- `name`: `Łazienka` (display only)
- `climate.grzejnik_lazienka`
  - `supports_preset`: `false` (currently unused)
  - `supports_off`: `true` (used by radiator off handling)
  - `hvac_mode`: `heat_only` (currently unused metadata)

## 5) Practical usage notes

- Room keys (for example `salon`, `krystiana`) must remain aligned with:
  - `sensor.avg_temp_<room>`
  - `input_boolean.auto_hvac_<room>`
  - `var.target_temp_<room>`
- AC devices are detected by entity id containing `klima_`.
- Radiators are detected by entity id containing `grzejnik_`.
- If you want schedules from config to drive AC behavior, flow functions need to be refactored to consume `cool_schedule` instead of hardcoded windows.
