### Node-RED Home Assistant integration
- Always use the `action` property in service nodes instead of deprecated `domain` and `service` properties. Remove `domain` and `service` if present.
- When editing `node-red/hvac_control_flow.json` or `node-red/boiler_pump_flow.json`, always update `node-red/HVAC.md` to reflect any changes: triggers, function logic, conditions, temperature rules, season detection, entity names.
## General Guidelines
- always use english (US) for comments and documentation.

## Home Assistant MCP
- This Home Assistant instance has the built-in `mcp_server` integration configured. Its main endpoint is `https://dom.bielecki.it/api/mcp`; authentication is handled by the MCP client's Home Assistant sign-in, never by credentials stored in instructions.
- When Home Assistant MCP tools are available in the current session, prefer them for live entity/device discovery, states, history, statistics, logs, system information, and available actions rather than inferring runtime behavior from configuration files alone. Discover the tools actually exposed by the server before relying on a capability.
- A configured server does not mean its tools are connected to the current editor session. If they are unavailable, say so and distinguish file-based findings from live verification. Never claim to have called MCP or verified live state without a successful tool result.
- For diagnosis, use read-only tools. The main `/api/mcp` endpoint supports a Read-only option; individual API endpoints do not inherit that restriction. The Home Assistant tool set requires administrator access and can expose more than the entities shared with Assist.
- Calling actions, reloading integrations or automations, editing dashboards, restarting Home Assistant, and controlling devices are changes: only perform them within the user's explicitly requested scope. Do not assume dashboard editing or configuration validation is provided by MCP; verify the exposed tools first. Never print tokens, passwords, or other credentials.
