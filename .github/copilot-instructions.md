### Node-RED Home Assistant integration
- Always use the `action` property in service nodes instead of deprecated `domain` and `service` properties. Remove `domain` and `service` if present.
- When editing `node-red/hvac_control_flow.json` or `node-red/boiler_pump_flow.json`, always update `node-red/HVAC.md` to reflect any changes: triggers, function logic, conditions, temperature rules, season detection, entity names.
## General Guidelines
- always use english (US) for comments and documentation.
