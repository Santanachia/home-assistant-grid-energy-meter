# HVAC Control v2 - Full rules reference

This document is the baseline ruleset for refactoring `hvac_control_flow.json` and `hvac_rooms_config.json`.

---

## Global rules and shared conditions

### Temperature levels

- `low` = `global_settings.base_temp_low`
- `mid` = `global_settings.base_temp_mid`
- `comfort` = `global_settings.base_temp_comfort`
- `summer_cooling_target` = `24` (global, all rooms with AC)

### Config-driven temperature settings

- `base_temp_low` (default `17`)
- `base_temp_mid` (default `20`)
- `base_temp_comfort` (default `22`)
- `base_temp_mid` is also used when `var.target_temp_<room>` is unavailable
- `fallback_outdoor_temp` (default `10`) - used when outdoor sensor is unavailable
- Outdoor sensor source is hardcoded in flow to `sensor.avg_temp_outdoor` (config key `global_settings.outdoor_temp_sensor` is not used by flow)
- `min_target_temp` (default `8`)
- `max_target_temp` (default `30`)

### Shared condition flags (used in room rules)

- `homeOccupancy` = `zone.home`
- `isFreeDay` = weekend (`Sat/Sun`) OR `calendar.swieta_w_polsce == on`
- `krystianChory` = `input_boolean.krystian_chory == on`
- `weronikaChora` = `input_boolean.weronika_chora == on`
- `goscie` = `input_boolean.goscie == on`

### Temperature safety

- Any calculated target must be in `min_target_temp..max_target_temp`.
- Out-of-range/invalid target falls back to `base_temp_mid`.

---

## Full room-by-room temperature rules

## 1) Salon (`input_select.ogrzewanie_salon`)

### Comfort mode
- Always `comfort`

### Eco mode
- Always `low`

### Auto mode
- `low` when outside `06:00-22:00`
- `low` when nobody is home
- `comfort` when a sick-day/guest window is active (`07:00-20:00` and at least one of: `krystianChory`, `weronikaChora`, `goscie`)
- `comfort` in evening window:
	- free day: `06:00-20:00`
	- work day: `15:45-20:00`
- Otherwise `mid`

---

## 2) Krystian room (`input_select.ogrzewanie_krystian`)

### Derived windows
- Morning prep: work day and `06:00-07:15`
- School end time:
	- Wednesday and Friday: `13:30`
	- Other weekdays: `15:30`
- School hours: work day, not sick, `07:15-schoolEnd`

### Comfort mode
- `comfort + 1` during morning prep
- Otherwise `comfort`

### Eco mode
- Always `low`

### Auto mode
- `low` when nobody is home
- `low` when `calendar.krystianbielecki16_gmail_com == on`
- `low` during school hours
- `comfort + 1` during morning prep
- `comfort` on work-day evening `15:30-21:30`
- `comfort` on free day `06:00-21:30`
- Otherwise `mid`

---

## 3) Weronika room (`input_select.ogrzewanie_weronika`)

### Derived windows
- Morning prep: work day and `06:00-07:15`
- School hours: work day, not sick, `07:15-15:30`

### Comfort mode
- `comfort + 1` during morning prep
- Otherwise `comfort`

### Eco mode
- Always `low`

### Auto mode
- `low` when nobody is home
- `low` during school hours
- `comfort + 1` during morning prep
- `comfort` on work-day evening `15:30-21:30`
- `comfort` on free day `06:00-21:30`
- Otherwise `mid`

---

## 4) Sypialnia (`input_select.ogrzewanie_sypialnia`)

### Derived windows
- Morning window:
	- work day: `05:20-07:15`
	- free day: `05:20-08:15`
- Work-hours window: work day `07:15-16:00`

### Comfort mode
- `comfort + 1` during morning window
- Otherwise `comfort`

### Eco mode
- Always `low`

### Auto mode
- `low` when nobody is home
- `low` during work-hours window
- `comfort + 1` during morning window
- Otherwise `mid - 1`

### Fallback
- `mid - 1`

---

## 5) Gabinet (`input_select.ogrzewanie_gabinet`)

### Derived conditions
- Calendar event: `calendar.santanachia_gmail_com == on`
- Meeting window: calendar active, someone home, and current time between calendar `start_time` and `23:59`

### Comfort mode
- Always `comfort`

### Auto mode
- `comfort` for guests in `07:50-19:30`
- `comfort` during work hours (`07:50-15:30`) on work days when someone is home
- `comfort` during meeting window
- `mid` for guests outside `07:50-19:30`
- Otherwise `low`

### Eco mode
- No explicit branch in code; falls through to `low`

---

## 6) Łazienka (automatic only)

No room mode select is used; logic is fully condition-based.

- `24` when someone is home and time is `20:00-22:00`
- `comfort` when someone is home and at least one is true:
	- `krystianChory`
	- `weronikaChora`
	- active period:
		- free day: `06:00-20:00`
		- work day: `15:45-20:00`
- `low` when nobody is home OR outside `06:00-22:00`
- Otherwise `mid`

---

## HVAC mode/action rules (applies after target temperature is calculated)

## Season selection (current behavior)

`Calculate Season` resolves `msg.season` in this order:

1. Manual override (`input_select.pora_roku`):
	 - `Zima` -> `winter`
	 - `Lato` -> `summer`
2. Otherwise (`Auto`):
	 - outdoor temp `< 15` -> `winter`
	 - outdoor temp `> 22` -> `summer`
	 - otherwise -> `transition`

### Important note
- The code also computes a calendar-based label (`spring_summer` vs `fall_winter`) and `msg.heating_threshold` (`10`/`15`) for status/info.
- That calendar threshold currently does **not** decide `msg.season`.

### Target separation rule (accepted baseline for refactor)
- `summer`: AC-only control with a **global target = 24°C** (same for all AC rooms).
- `winter`: radiator-only control with room targets derived from `low/mid/comfort`.
- In implementation, `Calculate Target Temperature` enforces `global_settings.summer_cooling_target` for rooms that have AC when season is `summer`.

### Season split after `Calculate Season` (current routing)

Flow is now split into explicit season routes immediately after `Calculate Season`:

- **AC route** (`Season Route (AC Path)`):
	- 2 outputs: `transition` and `non-transition` (`summer`/`winter`)
	- `transition` -> `Force AC Off (Transition)` -> `Set AC HVAC Mode and Quiet`
	- `summer`/`winter` -> `Calculate AC Action` -> `AC Decision Ready?` -> `AC Room Route (Summer)` -> room-specific AC rules -> `Set AC HVAC Mode and Quiet` (including winter heating boost path)

- **Radiator route** (`Season Route (Radiator Path)`):
	- `winter` -> `Prepare Radiator Heat Mode` -> `Set Radiator HVAC Mode`
	- non-winter (`summer`/`transition`) -> `Prepare Radiator Off Mode` -> `Set Radiator HVAC Mode`

This makes season behavior explicit and keeps winter AC boost while forcing AC off in transition.

`Calculate AC Action` is part of the AC path only; radiator control is handled independently by `Season Route (Radiator Path)` + `Set Radiator HVAC Mode`.

---

## Action decision (`Calculate AC Action` + room AC nodes)

### Transition season
- Force `off`

### Winter season
- `heat` when:
	- `current_temp < target_temp`
	- and (`someoneHome` OR sick override applies for personal rooms/salon)
- Otherwise `off`

### Summer season
- Global rule for all AC rooms: if nobody is home -> `off`
- Cooling is considered only when room is too hot (`current_temp > target_temp`)
- Room windows (implemented via `AC Room Route (Summer)` and per-room nodes):
	- `gabinet`: Mon-Fri `07:45-15:30`, plus overheat override when `current_temp - target_temp >= 1.0°C`
	- `sypialnia`: Mon-Fri `06:00-07:30`, Sat-Sun `07:30-08:30`, and every day `19:00-22:00`
	- `krystiana`: all day when sick, all weekend, and whenever `schedule.krystian_at_school` is not active
	- `weroniki`: all day when sick, all weekend, and whenever `schedule.weronika_at_school` is not active
	- `salon`: `08:00-22:00` when either child is sick or not in school; otherwise `16:00-22:00`

### Summer cooling delay (`Apply AC Delay Thresholds`)

After room rules decide `cool`/`off`, AC actions are passed through an additional delay gate:

- Delay source: `global_settings.ac_delay_thresholds` from `hvac_rooms_config.json`
- Deficit used for matching: `current_temp - target_temp`
- Threshold matching: sorted descending by `deficit`; first match is used
- If no threshold matches, the last (lowest deficit) entry delay is used
- If request is not `cool` (or season is not `summer`), delay metrics are reset and message passes as-is

Per room, a persistent boolean state (`node-red-contrib-state`) stores whether a cool request is currently active:

- `acCoolRequestGabinet`
- `acCoolRequestSypialnia`
- `acCoolRequestKrystiana`
- `acCoolRequestWeroniki`
- `acCoolRequestSalon`

When `cool` first appears, the room state timestamp starts the delay timer. Cooling is allowed only when elapsed time is greater than or equal to the matched delay.

Before delay elapses, flow now uses **hold semantics** (`ac_delay_hold=true`): no AC mode command is sent (instead of forcing `off`). This means delay truly postpones turning cooling on and does not actively switch units off while waiting.

A periodic trigger (`Every 1 min (AC delay re-check)`) re-runs mode evaluation so delayed cooling can activate even when no new HA state change event arrives.
The timer now passes through `Route Active AC Delay Rooms`, which emits only rooms with active `acCoolRequest* == true` state.
If no room has an active cool request, the flow exits early and does not continue through mode evaluation.

### Summer anti-flapping hysteresis (`Calculate AC Action`)

- To prevent rapid `off/cool` oscillation, summer cooling now uses a per-room latch in flow context: `ac_cooling_active_<room>`.
- Start cooling threshold: `target_temp + ac_cool_on_delta` (default `+0.3°C`).
- Stop cooling threshold: `target_temp - ac_cool_off_delta` (default `-0.2°C`).
- While cooling is active, the flow keeps cooling until temperature drops below the stop threshold.
- Latch resets to `false` when season is `winter`/`transition`, no one is home, or temperature inputs are invalid.

Output contract of `Apply AC Delay Thresholds` (2 outputs):
- Output 1 -> persistence path (`Persist AC Request State (by room)`) receives only `persistMsg`
- Output 2 -> control path (`Set AC HVAC Mode and Quiet`) receives full HVAC message (`msg.state`, `msg.action`, `msg.quiet_mode`, etc.)
- For rooms without a delay-state mapping, the node now skips persistence and still forwards the full control message to output 2
- Regression guard: keep return order as `[persistMsg, msg]` (reversing it breaks AC control and causes missing `msg.state.climate_entities` downstream)

---

## Device-control rules

### Radiators (`grzejnik_*`)
- `winter` -> set mode `heat`
- other seasons -> set mode `off` (if radiator supports off)
- Commands are skipped when radiator entity state is `unavailable`/`unknown`

### AC units (`klima_*`)
- Target mode comes from action: `heat` / `cool` / `off`
- Safety override in `Set AC HVAC Mode and Quiet`: when `current_temp - target_temp >= 1.0°C`, `off` is overridden to `cool` (prevents sending OFF while room is clearly overheated)
- Universal compare-and-apply guard in `Set AC HVAC Mode and Quiet`: commands are enqueued only when current state differs from target state (applies to both HVAC mode and quiet switch)
- Diagnostic logging in `Set AC HVAC Mode and Quiet` (`[DIAG SET_AC]`) now applies to **all rooms** when `global_settings.diag_logging == true` (no room-name filter)
- Quiet switch is adjusted only while action is `heat` or `cool`
- Summer room-window logic is implemented directly in `Calculate AC Action` (no `cooling_policy` in config)
- Defensive handling: `Set AC HVAC Mode and Quiet` now safely exits with warning/status when `msg.state.climate_entities` is missing
- Commands are skipped when AC entity state is `unavailable`/`unknown`
- Quiet-switch commands are skipped when quiet switch state is `unavailable`/`unknown`
- All mode-path commands pass through `Filter Mode Commands (final)` before `Call HA Service (Mode)` as a last safety gate

### Climate temperature writes (`Set Climate Temperatures`)
- `climate.set_temperature` commands are skipped for entities with state `unavailable`/`unknown`

---

## Trigger regex and entities currently used

### Trigger pre-filtering (`Trigger All Rooms`)

- Both `Trigger All Rooms (Temp)` and `Trigger All Rooms (Mode)` now pre-filter rooms before sending messages downstream.
- A room is skipped when all its configured climate entities are missing or currently `unavailable`/`unknown`.
- This reduces unnecessary downstream processing and avoids generating service calls for fully unavailable rooms.

### Current temperature source for mode decisions

- In `Get Current State`, `msg.state.current_temp` is taken **only** from `sensor.avg_temp_<room>` (for example `sensor.avg_temp_salon`).
- The flow does **not** use `climate.*.attributes.current_temperature` as a fallback for mode decisions.
- Diagnostic messages now include `currentTempSource` so the source sensor is visible in logs.
- Additional guards in `Calculate AC Action` and `Set AC HVAC Mode and Quiet` reject unexpected `current_temp_source` values and force-safe behavior (`off` / skip command).

### Temperature triggers
- `input_select.ogrzewanie_.*`
- `calendar.krystianbielecki16_gmail_com`
- `calendar.santanachia_gmail_com`
- `calendar.swieta_w_polsce`

### Temperature trigger routing scope

- `Temperature Triggers` now passes through `Route Temperature Trigger Scope` and then directly to `Get Room Config (Temp)`.
- Routing is targeted by trigger entity:
	- `input_select.ogrzewanie_salon` -> `salon`
	- `input_select.ogrzewanie_sypialnia` -> `sypialnia`
	- `input_select.ogrzewanie_gabinet` -> `gabinet`
	- `input_select.ogrzewanie_krystian` -> `krystiana` (name normalized)
	- `input_select.ogrzewanie_weronika` -> `weroniki` (name normalized)
	- `calendar.krystianbielecki16_gmail_com` -> `krystiana`
	- `calendar.santanachia_gmail_com` -> `gabinet`
- `calendar.swieta_w_polsce` is treated as a global trigger and fans out to all configured rooms.

### Mode triggers
- `Mode Triggers (Global)`:
	- `zone.home`
	- `input_select.pora_roku`
- `Mode Triggers (Targeted)`:
	- `sensor.avg_temp_.*`
	- `schedule.krystian_at_school`
	- `schedule.weronika_at_school`

### Mode trigger routing scope

- `Mode Triggers (Global)` goes directly to `Trigger All Rooms (Mode)`.

- `Mode Triggers (Targeted)` passes through `Route Mode Trigger Scope` (single output).

- Global triggers keep full-room evaluation via `Trigger All Rooms (Mode)`:
	- `zone.home`
	- `input_select.pora_roku`
- Selective triggers bypass `Trigger All Rooms (Mode)` and go directly to `Get Room Config (Mode)`:
	- `schedule.krystian_at_school` -> `krystiana` + `salon`
	- `schedule.weronika_at_school` -> `weroniki` + `salon`
	- `sensor.avg_temp_<room>` -> `<room>` only
- For non-room `sensor.avg_temp_*` entities (for example outdoor), flow still bypasses `Trigger All Rooms (Mode)` and fans out directly to all configured rooms.

### Boolean mode-state trigger (merged path)

- `Sick State Changes` and `Auto HVAC State Changes` are merged into one trigger: `Boolean HVAC State Changes`.
- The first node after it is `Handle Boolean HVAC Changes` and it handles all `input_boolean` mode-related updates in one place:
	- `input_boolean.auto_hvac_*` -> triggers only that room.
	- `input_boolean.weronika_chora` / `input_boolean.krystian_chory` -> triggers person room + `salon`.
	- `input_boolean.goscie` -> triggers `gabinet` + `salon`.
- `Handle Boolean HVAC Changes` no longer mutates `hvac_config` for these booleans.
- Source of truth for boolean state is Home Assistant entities read downstream (`Get Room Config (Mode)` / room logic), not cached writes in flow config.
- `Store Config in Flow Context` also keeps only static config metadata (no runtime hydration of `auto_hvac_enabled`, `isSick`, `sickPeople`).

### Climate attribute trigger routing

- `Climate Attribute Changes` (`climate.klima_.*|climate.grzejnik_.*`) is used only for target-temperature attribute changes.
- After `Filter: Target Temp Changed`, the flow resolves the room from `hvac_config.rooms[*].climate_entities`.
- The message is routed directly to `Get Room Config (Mode)` for that single room.
- This path intentionally bypasses `Trigger All Rooms (Mode)` to avoid duplicate logs and unnecessary full-room reevaluation.

### Live entities matching `sensor.avg_temp_.*` (from MariaDB via SQLTools connection)
- `sensor.avg_temp_gabinet`
- `sensor.avg_temp_krystiana`
- `sensor.avg_temp_lazienka`
- `sensor.avg_temp_outdoor`
- `sensor.avg_temp_salon`
- `sensor.avg_temp_sypialnia`
- `sensor.avg_temp_weroniki`
