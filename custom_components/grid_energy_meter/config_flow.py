"""Config flow and options flow for Grid Energy Meter."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, override

import voluptuous as vol

from homeassistant.config_entries import (
    ConfigEntry,
    ConfigEntryState,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlow,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.selector import (
    BooleanSelector,
    DateTimeSelector,
    FileSelector,
    FileSelectorConfig,
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
    TextSelectorConfig,
)
from homeassistant.util import dt as dt_util

from .const import (
    ATTR_EXPORTED_ENERGY,
    ATTR_IMPORTED_ENERGY,
    ATTR_READING_TIME,
    ATTR_UPLOADED_FILE_ID,
    CONF_KOD_PP,
    CONF_METERING_POINTS,
    CONF_POINT_NAME,
    CONF_REMOVE_POINT,
    CONF_SERVICE_NAME,
    DOMAIN,
    EXPECTED_CSV_HEADER_EXAMPLE,
    KOD_PP_PATTERN,
    SUBENTRY_TYPE_METERING_POINT,
)
from .manager import GridEnergyMeterManager


def normalize_kod_pp(raw_kod_pp: Any) -> str:
    """Validate and normalize a metering point code (KodPP)."""
    cleaned = str(raw_kod_pp or "").strip()
    if not KOD_PP_PATTERN.match(cleaned):
        raise ValueError("invalid_kod_pp")
    return cleaned


def entry_metering_points(entry: ConfigEntry) -> list[dict[str, str]]:
    """Extract normalized metering point dicts from a config entry."""
    points: list[dict[str, str]] = []
    seen: set[str] = set()
    raw_points = entry.data.get(CONF_METERING_POINTS)
    if isinstance(raw_points, list):
        for item in raw_points:
            if not isinstance(item, dict):
                continue
            kod_pp = str(item.get(CONF_KOD_PP, "")).strip()
            if kod_pp and kod_pp not in seen:
                seen.add(kod_pp)
                pt: dict[str, str] = {CONF_KOD_PP: kod_pp}
                point_name = str(item.get(CONF_POINT_NAME, "")).strip()
                if point_name:
                    pt[CONF_POINT_NAME] = point_name
                points.append(pt)

    for subentry in entry.subentries.values():
        if subentry.subentry_type != SUBENTRY_TYPE_METERING_POINT:
            continue
        kod_pp = str(subentry.data.get(CONF_KOD_PP, "")).strip()
        if kod_pp and kod_pp not in seen:
            seen.add(kod_pp)
            pt = {CONF_KOD_PP: kod_pp}
            point_name = str(subentry.data.get(CONF_POINT_NAME, "")).strip()
            if point_name:
                pt[CONF_POINT_NAME] = point_name
            points.append(pt)

    return points


def is_kod_pp_configured(
    hass: HomeAssistant,
    kod_pp: str,
) -> bool:
    """Return True if kod_pp is already configured in any Grid Energy Meter entry."""
    for entry in hass.config_entries.async_entries(DOMAIN):
        for pt in entry_metering_points(entry):
            if pt[CONF_KOD_PP] == kod_pp:
                return True
    return False


def _initial_user_schema() -> vol.Schema:
    """Build initial setup form requesting service name and first KodPP."""
    return vol.Schema(
        {
            vol.Required(CONF_SERVICE_NAME): TextSelector(TextSelectorConfig()),
            vol.Required(CONF_KOD_PP): TextSelector(TextSelectorConfig()),
            vol.Optional(CONF_POINT_NAME): TextSelector(TextSelectorConfig()),
        }
    )


def _reconfigure_service_schema() -> vol.Schema:
    """Build service rename form."""
    return vol.Schema(
        {
            vol.Required(CONF_SERVICE_NAME): TextSelector(TextSelectorConfig()),
        }
    )


def _point_select_options(entry: ConfigEntry) -> list[SelectOptionDict]:
    """Build dropdown options for configured KodPP points."""
    service_name = str(entry.data.get(CONF_SERVICE_NAME) or entry.title)
    options: list[SelectOptionDict] = []
    for pt in entry_metering_points(entry):
        kod_pp = pt[CONF_KOD_PP]
        label = pt.get(CONF_POINT_NAME) or f"{service_name} ({kod_pp})"
        options.append(SelectOptionDict(value=kod_pp, label=label))
    return options


class GridEnergyMeterConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle configuration of a Grid Energy Meter service and its KodPP points."""

    VERSION = 1
    MINOR_VERSION = 2

    @staticmethod
    @callback
    @override
    def async_get_options_flow(
        config_entry: ConfigEntry,
    ) -> GridEnergyMeterOptionsFlow:
        """Return options flow offering CSV upload, manual reading, and KodPP management."""
        return GridEnergyMeterOptionsFlow()

    @override
    async def async_step_user(
        self, user_input: Mapping[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Create a service entry along with its first KodPP metering point."""
        errors: dict[str, str] = {}
        if user_input is not None:
            service_name = str(user_input.get(CONF_SERVICE_NAME, "")).strip()
            point_name = str(user_input.get(CONF_POINT_NAME, "")).strip()

            if not service_name or len(service_name) > 100:
                errors[CONF_SERVICE_NAME] = "invalid_service_name"

            kod_pp = ""
            try:
                kod_pp = normalize_kod_pp(user_input.get(CONF_KOD_PP))
            except ValueError:
                errors[CONF_KOD_PP] = "invalid_kod_pp"
            else:
                if is_kod_pp_configured(self.hass, kod_pp):
                    errors[CONF_KOD_PP] = "kod_pp_already_configured"

            if not errors:
                point_item: dict[str, str] = {CONF_KOD_PP: kod_pp}
                if point_name:
                    point_item[CONF_POINT_NAME] = point_name

                return self.async_create_entry(
                    title=service_name,
                    data={
                        CONF_SERVICE_NAME: service_name,
                        CONF_METERING_POINTS: [point_item],
                    },
                )

        return self.async_show_form(
            step_id="user",
            data_schema=self.add_suggested_values_to_schema(
                _initial_user_schema(),
                user_input or {CONF_SERVICE_NAME: "Licznik PGE"},
            ),
            errors=errors,
        )

    async def async_step_reconfigure(
        self, user_input: Mapping[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Allow renaming the configured service."""
        entry = self._get_reconfigure_entry()
        errors: dict[str, str] = {}

        if user_input is not None:
            service_name = str(user_input.get(CONF_SERVICE_NAME, "")).strip()
            if not service_name or len(service_name) > 100:
                errors[CONF_SERVICE_NAME] = "invalid_service_name"
            else:
                return self.async_update_reload_and_abort(
                    entry,
                    title=service_name,
                    data_updates={CONF_SERVICE_NAME: service_name},
                )

        suggested = user_input or {
            CONF_SERVICE_NAME: entry.data.get(CONF_SERVICE_NAME, entry.title)
        }
        return self.async_show_form(
            step_id="reconfigure",
            data_schema=self.add_suggested_values_to_schema(
                _reconfigure_service_schema(),
                suggested,
            ),
            errors=errors,
        )


class GridEnergyMeterOptionsFlow(OptionsFlow):
    """Menu under Configure for importing CSVs, recording readings, and managing KodPP."""

    def _get_manager(self) -> GridEnergyMeterManager | None:
        """Return active runtime manager when the entry is loaded."""
        if self.config_entry.state is not ConfigEntryState.LOADED:
            return None
        runtime = getattr(self.config_entry, "runtime_data", None)
        return runtime if isinstance(runtime, GridEnergyMeterManager) else None

    @override
    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Display action menu for this energy meter service."""
        return self.async_show_menu(
            step_id="init",
            menu_options=[
                "import_csv",
                "record_reading",
                "add_point",
                "manage_points",
            ],
        )

    async def async_step_import_csv(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Upload and import an OSD/PGE hourly CSV file directly from the browser."""
        manager = self._get_manager()
        if manager is None:
            return self.async_abort(
                reason="entry_not_loaded",
                description_placeholders={"entry_title": self.config_entry.title},
            )

        options = _point_select_options(self.config_entry)
        default_kod_pp = options[0]["value"] if options else ""
        errors: dict[str, str] = {}
        placeholders: dict[str, str] = {
            "expected_header": EXPECTED_CSV_HEADER_EXAMPLE,
        }

        if user_input is not None:
            try:
                await manager.async_import_csv(
                    kod_pp=str(user_input[CONF_KOD_PP]),
                    uploaded_file_id=str(user_input[ATTR_UPLOADED_FILE_ID]),
                )
            except ServiceValidationError as err:
                errors["base"] = err.translation_key or "invalid_csv_header"
                if err.translation_placeholders:
                    placeholders.update(err.translation_placeholders)
            else:
                return self.async_create_entry(
                    title="",
                    data=dict(self.config_entry.options),
                )

        schema = vol.Schema(
            {
                vol.Required(CONF_KOD_PP, default=default_kod_pp): SelectSelector(
                    SelectSelectorConfig(
                        options=options,
                        mode=SelectSelectorMode.DROPDOWN,
                    )
                ),
                vol.Required(ATTR_UPLOADED_FILE_ID): FileSelector(
                    FileSelectorConfig(accept=".csv,text/csv")
                ),
            }
        )
        return self.async_show_form(
            step_id="import_csv",
            data_schema=schema,
            errors=errors,
            description_placeholders=placeholders,
        )

    async def async_step_record_reading(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Manually enter cumulative meter state and timestamp."""
        manager = self._get_manager()
        if manager is None:
            return self.async_abort(
                reason="entry_not_loaded",
                description_placeholders={"entry_title": self.config_entry.title},
            )

        options = _point_select_options(self.config_entry)
        default_kod_pp = options[0]["value"] if options else ""
        errors: dict[str, str] = {}
        placeholders: dict[str, str] = {}

        if user_input is not None:
            try:
                reading_time = cv.datetime(user_input[ATTR_READING_TIME])
                imported_val = user_input.get(ATTR_IMPORTED_ENERGY)
                exported_val = user_input.get(ATTR_EXPORTED_ENERGY)
                await manager.async_record_reading(
                    kod_pp=str(user_input[CONF_KOD_PP]),
                    reading_time=reading_time,
                    imported_energy=(
                        float(imported_val) if imported_val is not None else None
                    ),
                    exported_energy=(
                        float(exported_val) if exported_val is not None else None
                    ),
                )
            except vol.Invalid:
                errors[ATTR_READING_TIME] = "naive_reading_time"
            except ServiceValidationError as err:
                errors["base"] = err.translation_key or "missing_reading_values"
                if err.translation_placeholders:
                    placeholders.update(err.translation_placeholders)
            else:
                return self.async_create_entry(
                    title="",
                    data=dict(self.config_entry.options),
                )

        schema = vol.Schema(
            {
                vol.Required(CONF_KOD_PP, default=default_kod_pp): SelectSelector(
                    SelectSelectorConfig(
                        options=options,
                        mode=SelectSelectorMode.DROPDOWN,
                    )
                ),
                vol.Required(ATTR_READING_TIME): DateTimeSelector(),
                vol.Optional(ATTR_IMPORTED_ENERGY): NumberSelector(
                    NumberSelectorConfig(
                        min=0,
                        step=0.001,
                        mode=NumberSelectorMode.BOX,
                        unit_of_measurement="kWh",
                    )
                ),
                vol.Optional(ATTR_EXPORTED_ENERGY): NumberSelector(
                    NumberSelectorConfig(
                        min=0,
                        step=0.001,
                        mode=NumberSelectorMode.BOX,
                        unit_of_measurement="kWh",
                    )
                ),
            }
        )
        suggested = user_input or {
            CONF_KOD_PP: default_kod_pp,
            ATTR_READING_TIME: dt_util.now().strftime("%Y-%m-%d %H:%M:%S"),
        }
        return self.async_show_form(
            step_id="record_reading",
            data_schema=self.add_suggested_values_to_schema(schema, suggested),
            errors=errors,
            description_placeholders=placeholders,
        )

    async def async_step_add_point(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Add another KodPP metering point directly under this service."""
        errors: dict[str, str] = {}
        if user_input is not None:
            point_name = str(user_input.get(CONF_POINT_NAME, "")).strip()
            try:
                kod_pp = normalize_kod_pp(user_input.get(CONF_KOD_PP))
            except ValueError:
                errors[CONF_KOD_PP] = "invalid_kod_pp"
            else:
                if is_kod_pp_configured(self.hass, kod_pp):
                    errors[CONF_KOD_PP] = "kod_pp_already_configured"
                else:
                    points = entry_metering_points(self.config_entry)
                    new_pt: dict[str, str] = {CONF_KOD_PP: kod_pp}
                    if point_name:
                        new_pt[CONF_POINT_NAME] = point_name
                    points.append(new_pt)
                    self.hass.config_entries.async_update_entry(
                        self.config_entry,
                        data={
                            **self.config_entry.data,
                            CONF_METERING_POINTS: points,
                        },
                    )
                    return self.async_create_entry(
                        title="",
                        data=dict(self.config_entry.options),
                    )

        schema = vol.Schema(
            {
                vol.Required(CONF_KOD_PP): TextSelector(TextSelectorConfig()),
                vol.Optional(CONF_POINT_NAME): TextSelector(TextSelectorConfig()),
            }
        )
        return self.async_show_form(
            step_id="add_point",
            data_schema=self.add_suggested_values_to_schema(schema, user_input or {}),
            errors=errors,
        )

    async def async_step_manage_points(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Update custom label or remove a KodPP metering point."""
        points = entry_metering_points(self.config_entry)
        options = _point_select_options(self.config_entry)
        default_kod_pp = options[0]["value"] if options else ""
        can_remove = len(points) > 1
        errors: dict[str, str] = {}

        if user_input is not None:
            target_kod_pp = str(user_input[CONF_KOD_PP]).strip()
            remove = bool(user_input.get(CONF_REMOVE_POINT))
            point_name = str(user_input.get(CONF_POINT_NAME, "")).strip()

            if remove and not can_remove:
                errors["base"] = "cannot_remove_last_point"
            else:
                updated_points: list[dict[str, str]] = []
                for pt in points:
                    if pt[CONF_KOD_PP] != target_kod_pp:
                        updated_points.append(pt)
                    elif not remove:
                        new_pt: dict[str, str] = {CONF_KOD_PP: target_kod_pp}
                        if point_name:
                            new_pt[CONF_POINT_NAME] = point_name
                        updated_points.append(new_pt)

                self.hass.config_entries.async_update_entry(
                    self.config_entry,
                    data={
                        **self.config_entry.data,
                        CONF_METERING_POINTS: updated_points,
                    },
                )
                return self.async_create_entry(
                    title="",
                    data=dict(self.config_entry.options),
                )

        fields: dict[Any, Any] = {
            vol.Required(CONF_KOD_PP, default=default_kod_pp): SelectSelector(
                SelectSelectorConfig(
                    options=options,
                    mode=SelectSelectorMode.DROPDOWN,
                )
            ),
            vol.Optional(CONF_POINT_NAME): TextSelector(TextSelectorConfig()),
        }
        if can_remove:
            fields[vol.Optional(CONF_REMOVE_POINT, default=False)] = BooleanSelector()

        return self.async_show_form(
            step_id="manage_points",
            data_schema=self.add_suggested_values_to_schema(
                vol.Schema(fields),
                user_input or {CONF_KOD_PP: default_kod_pp},
            ),
            errors=errors,
        )
