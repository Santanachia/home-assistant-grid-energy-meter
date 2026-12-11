# HVAC Control v4 - Full rules reference

This document describes `hvac_control_flow.json` and `hvac_rooms_config.json`. The room-by-room temperature rules below apply in winter. This update does not include a live Node-RED deployment.

## Regression tests

Run `node --test node-red/hvac_control_flow.test.cjs` from the repository root. The 19 tests use mocked Home Assistant (HA), shared state, and clock behavior; they do not test live integration or perform deployment.

---

## Global rules and shared conditions

### Temperature levels

- `low` = `global_settings.base_temp_low`
- `mid` = `global_settings.base_temp_mid`
- `comfort` = `global_settings.base_temp_comfort`
- `summer_cooling_target` = `global_settings.summer_cooling_target` (currently `25`, default `24`; global, all rooms with AC)

### Config-driven temperature settings

- `base_temp_low` (default `17`)
- `base_temp_mid` (default `20`)
- `base_temp_comfort` (default `22`)
- `base_temp_mid` is also the winter fallback when no fresh message target, same-season cached target, or valid `var.target_temp_<room>` is available
- `fallback_outdoor_temp` (default `10`) - used when outdoor sensor is unavailable
- Outdoor sensor source: `global_settings.outdoor_temp_sensor` (currently/default `sensor.avg_temp_outdoor`)
- `winter_threshold` (currently/default `15`) and `summer_threshold` (currently/default `22`) determine the operational season in Auto
- `min_target_temp` (default `8`)
- `max_target_temp` (default `30`)
- `ac_heat_on_delta` (currently/default `0.7`) - winter AC heating starts when `target - current` reaches this deficit
- `ac_heat_on_delta_boost` (currently/default `1.0`) - start deficit used instead when the target is above `base_temp_comfort` (morning `comfort + 1` boost)
- `ac_heat_off_delta` (currently/default `0`) - latched winter AC heating stops when `current >= target + ac_heat_off_delta`
- `radiator_preheat_minutes` (currently `30`, default `0`) - winter radiators receive an upcoming higher target this many minutes early

### Shared condition flags (used in room rules)

- `homeOccupancy` = `zone.home`
- `isFreeDay` = weekend (`Sat/Sun`) or `calendar.swieta_w_polsce == on`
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
- Absence: `schedule.krystian_at_school == on`, except when sick or on a free day

### Comfort mode
- `comfort + 1` during morning prep
- Otherwise `comfort`

### Eco mode
- Always `low`

### Auto mode
- `low` when nobody is home
- `mid` when absent or the schedule is unavailable and someone is home
- `comfort + 1` during morning prep
- `comfort` when not absent during `06:00-21:30`
- Otherwise `mid`

---

## 3) Weronika room (`input_select.ogrzewanie_weronika`)

### Derived windows
- Morning prep: work day and `06:00-07:15`
- Absence: `schedule.weronika_at_school == on`, except when sick or on a free day

### Comfort mode
- `comfort + 1` during morning prep
- Otherwise `comfort`

### Eco mode
- Always `low`

### Auto mode
- `low` when nobody is home
- `mid` when absent or the schedule is unavailable and someone is home
- `comfort + 1` during morning prep
- `comfort` when not absent during `06:00-21:30`
- Otherwise `mid`

For both children's rooms, a schedule other than `on` or `off` is logged and treated as absence. For radiator preheating, the target calculator uses the schedule's `next_event` to predict its next transition within the preheat window. If an active schedule has no valid future `next_event`, it logs a warning and cannot preheat for that transition. Quarter-hour evaluation may start preheating up to 15 minutes later than the configured lead time.

### Automatic radiator target offset

- In winter, configured radiators receive `1°C` above the calculated target whenever the room target is in Auto mode; rooms without a mode selector use their automatic rules. This includes the low setback target.
- The offset is applied after radiator preheating and is capped at the lowest configured radiator `max_temp` reported for the room and `max_target_temp`.
- If an available radiator does not report `max_temp`, the offset is skipped for that room and a warning is logged.
- AC setpoints, `var.target_temp_*`, and mode decisions continue to use the unadjusted room target. Comfort and Eco mode radiator targets are unchanged.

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

### Comfort mode
- Always `comfort`

### Auto mode
- `comfort` for guests in `07:50-19:30`
- `comfort` during work hours (`07:30-15:30`) on work days when someone is home; with `radiator_preheat_minutes = 30`, the radiator receives `comfort` from `07:00` and the AC from `07:30`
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

## Shared operational season resolver

All temperature and mode triggers enter `Resolve Operational Season` on the same `HVAC Control v4` tab, before either `Season Route (Temperature)` or `Season Route (Mode)`. It attaches room configuration, global settings, and the current `input_boolean.auto_hvac_<room>` state.

- `input_select.pora_roku`: `Zima` -> `winter`, `Lato` -> `summer`, `Przejściowy` -> `transition`.
- Only `Auto` uses the configured outdoor sensor and thresholds: below `winter_threshold` -> `winter`; above `summer_threshold` -> `summer`; the inclusive interval between them -> `transition` (currently `15..22°C`). An invalid outdoor reading uses `fallback_outdoor_temp`.
- A missing, `unknown`, `unavailable`, or unrecognized season helper leaves control idle; it does not imply Auto. Reversed thresholds also leave Auto idle. Missing configuration or HA states stops processing.
- There is no calendar-based operational season calculation.

### Transition and internal reset

Both manual and automatic `transition` stop temperature and mode processing: **no HA writes, no forced OFF, and no quiet-switch changes**. Existing device modes, setpoints, quiet states, and HA target variables are left as-is; an already running device is not stopped by this flow.

On initialization/config load or a per-room season change (including transition or invalid helper state), the resolver clears `ac_cooling_active_<room>` and `ac_heating_active_<room>`, invalidates that room's `hvac_target_cache`, records `ac_cooling_reset_epoch_<room>`, and emits an internal `acCoolRequest* = false` reset through `Persist AC Request State (by room)`. These resets run even when Auto HVAC is off and are not HA service calls. Transition/invalid states produce no temperature or mode output.

### Four seasonal groups and shared execution

Both season switches have only `summer` and `winter` outputs. Policies are grouped on the same tab:

Canvas layout: configuration is topmost, temperature groups are above mode groups, and triggers and the resolver stay on the left. The delay executor sits outside the summer group beside its room policies (only the summer branch is wired to it); internal request persistence sits on the right at the resolver's row so the season-reset wire runs through the free corridor between the temperature and mode rows, and shared mode writers and the final filter sit to the right of both seasonal branches. This layout-only update changes no behavior or connections.

- **SUMMER - TEMPERATURE**: `Calculate Summer Target` uses the configured global cooling target (currently `25°C`, default `24°C`). `Prepare Target Updates` writes only AC setpoints and the room's `var.target_temp_*` for rooms with AC; radiator setpoints are untouched. Radiator-only rooms bypass target writes but still proceed to mode evaluation.
- **WINTER - TEMPERATURE**: `Calculate Winter Target` preserves the room rules above; `Prepare Target Updates` updates room target variables and configured radiator/AC setpoints. In Auto mode, radiators receive `1°C` above the calculated target, including the low setback; Comfort/Eco targets are unchanged. The offset is capped at the lowest configured radiator `max_temp` and `max_target_temp`. With `radiator_preheat_minutes > 0`, the calculator also evaluates the room rules that many minutes ahead; if that upcoming target is higher, only radiators receive it early (`radiator_target_temp`), while AC setpoints, `var.target_temp_*`, and mode decisions keep the current target. Targets are recalculated every quarter hour (`:00/:15/:30/:45`), so with `30` pre-heat starts exactly 30 minutes before a change on a quarter hour (e.g. Gabinet `07:30` -> radiator `07:00`) and 15-30 minutes before other changes.
- **SUMMER - MODE**: `Calculate Summer AC Action` -> `AC Decision Ready?` -> `AC Room Route (Summer)` and room rules when needed -> shared `Apply AC Delay Thresholds` -> `Set AC HVAC Mode and Quiet`. Independently, `Summer Radiator Off` -> `Set Radiator HVAC Mode`, including radiator-only rooms and respecting `supports_off`.
- **WINTER - MODE**: `Calculate Winter AC Action` -> shared `Set AC HVAC Mode and Quiet` retains AC heating boost; `Winter Radiator Heat` -> shared `Set Radiator HVAC Mode` keeps radiators in heat mode.

`Auto HVAC Enabled?` gates **mode control only**, before `Get Current State` and `Season Route (Mode)`. Temperature evaluation/writes and internal season resets are not blocked by this toggle. All mode commands pass through `Filter Mode Commands (final)` -> `Call HA Service (Mode)`.

### Fresh targets before mode decisions

- The resolver forces temperature evaluation on startup/config load, season change, explicit temperature triggers, or missing/different-season target cache, even if the incoming trigger requested mode only.
- `Prepare Target Updates` stores `{season, target_temp}` per room in `hvac_target_cache` and always forwards the fresh target to mode control, even when no HA write is needed. It does not wait for HA variable/setpoint writes to complete.
- `Get Current State` prefers the fresh message target, then a same-season cached target, then the HA target variable, then the seasonal config fallback (`summer_cooling_target` or `base_temp_mid`). A target from another season is never reused from cache.
- Summer radiator-only rooms bypass the target cache/write path and still reach the mode gate with the calculated target, allowing radiator OFF evaluation.

---

## Action decision (`Calculate Summer AC Action`, `Calculate Winter AC Action`, and room AC nodes)

### Transition season
- No action decision or device commands; devices are left as-is.

### Winter season
- In Krystian's and Weronika's rooms, AC heating is `off` when nobody is home, the child is presumed absent by the schedule, or the schedule is unavailable, regardless of the temperature selector. Sick days and free days override an active schedule, but not an unavailable schedule. Radiators remain available.
- For other rooms, AC heating is allowed when someone is home or a sick override applies to the salon.
- When AC heating is not allowed, the action is `off` and the heating latch is cleared. Occupancy, sick-day, holiday, and schedule changes trigger recalculation.
- Anti-short-cycling hysteresis uses a per-room latch in flow context: `ac_heating_active_<room>`
	- Start `heat` when `target_temp - current_temp >= ac_heat_on_delta` (default `0.7°C`)
	- When `target_temp > base_temp_comfort` (morning `comfort + 1` boost), the start deficit is `ac_heat_on_delta_boost` (default `1.0°C`)
	- While latched, keep `heat` until `current_temp >= target_temp + ac_heat_off_delta` (default `0`)
- Smaller deficits are left to the radiators; `current_temp` stays the room average `sensor.avg_temp_<room>` (AC + radiator readings)
- Otherwise `off`

### Summer season
- Global rule for all AC rooms: if nobody is home -> `off`
- Cooling demand uses the hysteresis thresholds below, then must pass the room window and delay gate
- Room windows (implemented via `AC Room Route (Summer)` and per-room nodes):
	- `gabinet`: Mon-Fri excluding public holidays `07:50 <= time < 15:30`; no overheat override outside this window
	- `sypialnia`: Mon-Fri `06:00-07:30`, Sat-Sun and public holidays (`calendar.swieta_w_polsce` is `on`) `07:30-08:30`, and every day `19:00-22:00`
	- `krystiana`: all day when sick, on weekends/public holidays, or whenever `schedule.krystian_at_school` is not active
	- `weroniki`: all day when sick, on weekends/public holidays, or whenever `schedule.weronika_at_school` is not active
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

When `cool` first appears, the room state timestamp starts the delay timer. For a positive delay, cooling is allowed only when elapsed time is greater than or equal to the matched delay and the active request timestamp is at or after `ac_cooling_reset_epoch_<room>`. A stale request from a previous season cannot satisfy the delay; missing/invalid timestamps or reset epochs give zero elapsed time. A nonpositive delay allows cooling immediately.

Before delay elapses, flow now uses **hold semantics** (`ac_delay_hold=true`): no AC mode command is sent (instead of forcing `off`). This means delay truly postpones turning cooling on and does not actively switch units off while waiting.

A periodic trigger (`Every 1 min (AC delay re-check)`) re-runs mode evaluation so delayed cooling can activate even when no new HA state change event arrives.
The timer now passes through `Route Active AC Delay Rooms`, which emits only rooms with active `acCoolRequest* == true` state.
If no room has an active cool request, the flow exits early and does not continue through mode evaluation.

### Summer anti-flapping hysteresis (`Calculate Summer AC Action`)

- To prevent rapid `off/cool` oscillation, summer cooling now uses a per-room latch in flow context: `ac_cooling_active_<room>`.
- Start demand at or above `target_temp + ac_cool_on_delta` (default `+0.3°C`).
- Stop demand at or below `target_temp - ac_cool_off_delta` (default `-0.2°C`).
- While latched, demand continues above the stop threshold, but room rules can still request `off`.
- The resolver resets the latch on initialization/season changes; summer action logic also clears it when no one is home or temperature inputs/source are invalid.

Output contract of `Apply AC Delay Thresholds` (2 outputs):
- Output 1 -> persistence path (`Persist AC Request State (by room)`) receives only `persistMsg`
- Output 2 -> control path (`Set AC HVAC Mode and Quiet`) receives full HVAC message (`msg.state`, `msg.action`, `msg.quiet_mode`, etc.)
- For rooms without a delay-state mapping, the node now skips persistence and still forwards the full control message to output 2
- Regression guard: keep return order as `[persistMsg, msg]` (reversing it breaks AC control and causes missing `msg.state.climate_entities` downstream)

---

## Device-control rules

### Radiators (`grzejnik_*`)
- `winter` -> set mode `heat`
- `summer` -> set mode `off` only if the configured radiator has `supports_off: true`
- `transition`/invalid season -> no commands; existing mode is unchanged
- The final mode filter skips commands for missing/`unavailable`/`unknown` radiator entities

### AC units (`klima_*`)
- Target mode comes from action: `heat` / `cool` / `off`
- `Set AC HVAC Mode and Quiet` honors the selected action, including `off` above target. There is no overheat override and no blanket above-target skip; summer windows and winter OFF decisions remain effective
- Universal compare-and-apply guard in `Set AC HVAC Mode and Quiet`: commands are enqueued only when current state differs from target state (applies to both HVAC mode and quiet switch)
- Diagnostic logging in `Set AC HVAC Mode and Quiet` (`[SET_AC]`) applies to all rooms when `global_settings.diag_logging == true`
- Quiet switch is adjusted only while action is `heat` or `cool`
- Summer room-window logic lives in the `AC Rules - ...` nodes, not in config `cool_schedule`/`cooling_policy`
- The executor exits when states or `msg.state.climate_entities` are missing, the season/action is invalid, or a cooling delay hold is active; advertised `hvac_modes` are respected
- Commands are skipped when AC entity state is `unavailable`/`unknown`
- Quiet-switch commands are skipped when quiet switch state is `unavailable`/`unknown`
- All mode-path commands pass through `Filter Mode Commands (final)` before `Call HA Service (Mode)` as a last safety gate

### Temperature writes (`Prepare Target Updates`)
- `climate.set_temperature` and `var.set` writes skip missing/`unavailable`/`unknown` entities
- In winter, `grzejnik_*` entities are written with `radiator_target_temp` (pre-heat target) when present; all other entities and `var.target_temp_*` use `target_temp`
- Writes are emitted only for an invalid current numeric value or a difference greater than `0.1°C`; climate calls use `Call HA Service (Temp)` and variable writes use `Update var.target_temp_*`

---

## Triggers and routing scope

Every route below enters `Resolve Operational Season`; none bypasses the shared season gate. Temperature requests calculate first and then forward to mode evaluation. Mode requests also calculate first when initialization, season change, or a missing same-season cache requires it.

### Initialization, configuration, and global triggers

- `Initialize on Deploy` (once, after 10 seconds) and `Home Assistant Started` read and parse `hvac_rooms_config.json`, then `Store Config in Flow Context` stores static config and sets `configLoaded = true`.
- Same-tab links `Config Ready - Recalculate All Targets` -> `Config Ready - Temperature Entry` enter `Trigger All Rooms (Temp)`: reset/recalculate all configured rooms, then evaluate modes. Config becomes active when this load path runs; there is no file-change watcher.
- `Every 15 min` enters `Trigger All Rooms (Temp)` for periodic target calculation followed by mode evaluation.
- Despite its name, `Mode Triggers (Global)` (`zone.home`, `input_select.pora_roku`) also enters `Trigger All Rooms (Temp)`: temperature first, then mode. Unknown/unavailable season-helper events are not filtered out by this trigger, allowing the resolver to become idle.
- Full-room fanout includes **all configured rooms**, even if every climate entity is missing/unavailable. There is no room-availability prefilter; unavailable entities are skipped at temperature writes or the final mode-command filter. There is no separate `Trigger All Rooms (Mode)` node in v4.

### Scoped temperature triggers

`Temperature Triggers` -> `Route Temperature Trigger Scope` -> shared resolver, with `section: temperature`:

- `input_select.ogrzewanie_.*` -> the matching configured room; `krystian` normalizes to `krystiana`, `weronika` to `weroniki` (other current matches: `salon`, `sypialnia`, `gabinet`).
- `calendar.swieta_w_polsce` -> all configured rooms, so winter targets are recalculated when the public-holiday calendar changes.
- Unmatched selections/events are ignored.

### Scoped mode triggers

`Mode Triggers (Targeted)` subscribes to both school schedules and the broad `^sensor\.` regex. `Route Mode Trigger Scope` filters events before the shared resolver, with `section: mode`:

- The configured `outdoor_temp_sensor` (default `sensor.avg_temp_outdoor`) is checked **before** room-name matching and broadcasts to all configured rooms, even when its name is outside `sensor.avg_temp_*`.
- `schedule.krystian_at_school` -> `krystiana` as a temperature request and `salon` as a mode request.
- `schedule.weronika_at_school` -> `weroniki` as a temperature request and `salon` as a mode request.
- `sensor.avg_temp_<room>` -> that configured room only.
- Other `sensor.avg_temp_*` names broadcast to all configured rooms; unrelated sensors are ignored.
- `Every 1 min (AC delay re-check)` -> `Route Active AC Delay Rooms` -> shared resolver emits only configured rooms with an active mapped `acCoolRequest*`; no active requests means no evaluation.

### Boolean state triggers

`Boolean HVAC State Changes` -> `Handle Boolean HVAC Changes` -> shared resolver:

- `input_boolean.auto_hvac_*` -> only the matching configured room, as a mode request.
- `input_boolean.weronika_chora` -> `weroniki` + `salon`, as temperature requests followed by mode evaluation.
- `input_boolean.krystian_chory` -> `krystiana` + `salon`, as temperature requests followed by mode evaluation.
- `input_boolean.goscie` -> `gabinet` + `salon`, as temperature requests followed by mode evaluation.

These are the actual scoped routes, not a broadcast to every room whose winter rules reference a boolean. Boolean handlers do not mutate `hvac_config`; current HA states are the source of truth. `Store Config in Flow Context` stores static config without runtime hydration of `auto_hvac_enabled`, `isSick`, or `sickPeople`.

### Climate attribute triggers

- `Climate Attribute Changes` subscribes to `climate.klima_.*` and `climate.grzejnik_.*` with `outputOnlyOnStateChange: false`, so attribute-only changes are delivered.
- `Filter: Target Temp Changed` requires both old/new `attributes.temperature` and ignores differences below `0.1°C`.
- It resolves one room from `hvac_config.rooms[*].climate_entities`, with an entity-name fallback, and sends a mode request through the shared resolver; it does not broadcast.

### Current temperature source for mode decisions

- `Get Current State` reads `msg.state.current_temp` only from `sensor.avg_temp_<room>`; there is no fallback to climate `current_temperature` attributes.
- `current_temp_source` records that sensor. Seasonal AC action nodes choose `off` for invalid numeric inputs or an unexpected source; the shared executor does not suppress that OFF command because the room is above target.
- Mode occupancy uses `global_settings.home_zone` (default `zone.home`); winter room rules and the global occupancy trigger use `zone.home`.

### Current room/outdoor sensor names
- `sensor.avg_temp_gabinet`
- `sensor.avg_temp_krystiana`
- `sensor.avg_temp_lazienka`
- `sensor.avg_temp_outdoor`
- `sensor.avg_temp_salon`
- `sensor.avg_temp_sypialnia`
- `sensor.avg_temp_weroniki`
