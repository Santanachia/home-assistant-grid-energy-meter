"""Grid Energy Meter integration for Home Assistant."""

from __future__ import annotations

import voluptuous as vol

from homeassistant.config_entries import ConfigEntry, ConfigEntryState
from homeassistant.const import Platform
from homeassistant.core import (
    HomeAssistant,
    ServiceCall,
    ServiceResponse,
    SupportsResponse,
)
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import (
    config_validation as cv,
    device_registry as dr,
    entity_registry as er,
)
from homeassistant.helpers.storage import Store
from homeassistant.helpers.typing import ConfigType

from .const import (
    ATTR_CSV_CONTENT,
    ATTR_DEVICE_ID,
    ATTR_EXPORTED_ENERGY,
    ATTR_FILE_PATH,
    ATTR_IMPORTED_ENERGY,
    ATTR_READING_TIME,
    ATTR_UPLOADED_FILE_ID,
    CONF_KOD_PP,
    CONF_METERING_POINTS,
    CONF_POINT_NAME,
    CONF_SERVICE_NAME,
    DOMAIN,
    SERVICE_IMPORT_CSV,
    SERVICE_RECORD_READING,
    STORAGE_VERSION,
    SUBENTRY_TYPE_METERING_POINT,
)
from .manager import GridEnergyMeterManager

PLATFORMS: list[Platform] = [Platform.SENSOR]

type GridEnergyMeterConfigEntry = ConfigEntry[GridEnergyMeterManager]

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

RECORD_READING_SCHEMA = vol.Schema(
    {
        vol.Required(ATTR_DEVICE_ID): cv.string,
        vol.Required(ATTR_READING_TIME): cv.datetime,
        vol.Optional(ATTR_IMPORTED_ENERGY): vol.Coerce(float),
        vol.Optional(ATTR_EXPORTED_ENERGY): vol.Coerce(float),
    }
)

IMPORT_CSV_SCHEMA = vol.Schema(
    {
        vol.Required(ATTR_DEVICE_ID): cv.string,
        vol.Optional(ATTR_UPLOADED_FILE_ID): cv.string,
        vol.Optional(ATTR_FILE_PATH): cv.string,
        vol.Optional(ATTR_CSV_CONTENT): cv.string,
    }
)


def _resolve_device_target(
    hass: HomeAssistant, device_id: str
) -> tuple[GridEnergyMeterManager, str]:
    """Resolve a Home Assistant device_id to its loaded manager and KodPP."""
    dev_reg = dr.async_get(hass)
    device = dev_reg.async_get(device_id)
    if device is None:
        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="invalid_device",
            translation_placeholders={"device_id": device_id},
        )

    kod_pp = next(
        (ident[1] for ident in device.identifiers if ident[0] == DOMAIN),
        None,
    )
    if kod_pp is None:
        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="invalid_device",
            translation_placeholders={"device_id": device_id},
        )

    candidate_entry_ids = (
        [device.config_entry_id]
        if getattr(device, "config_entry_id", None)
        else list(device.config_entries)
    )
    for entry_id in candidate_entry_ids:
        entry = hass.config_entries.async_get_entry(entry_id)
        if (
            entry is not None
            and entry.domain == DOMAIN
            and entry.state is ConfigEntryState.LOADED
            and isinstance(getattr(entry, "runtime_data", None), GridEnergyMeterManager)
        ):
            manager: GridEnergyMeterManager = entry.runtime_data
            if kod_pp in manager.points_by_kod_pp():
                return manager, kod_pp

    raise ServiceValidationError(
        translation_domain=DOMAIN,
        translation_key="entry_not_loaded_for_device",
        translation_placeholders={"kod_pp": kod_pp},
    )


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Register domain actions for Grid Energy Meter."""

    async def _async_handle_record_reading(call: ServiceCall) -> ServiceResponse:
        manager, kod_pp = _resolve_device_target(hass, call.data[ATTR_DEVICE_ID])
        return await manager.async_record_reading(
            kod_pp=kod_pp,
            reading_time=call.data[ATTR_READING_TIME],
            imported_energy=call.data.get(ATTR_IMPORTED_ENERGY),
            exported_energy=call.data.get(ATTR_EXPORTED_ENERGY),
        )

    async def _async_handle_import_csv(call: ServiceCall) -> ServiceResponse:
        manager, kod_pp = _resolve_device_target(hass, call.data[ATTR_DEVICE_ID])
        return await manager.async_import_csv(
            kod_pp=kod_pp,
            uploaded_file_id=call.data.get(ATTR_UPLOADED_FILE_ID),
            file_path=call.data.get(ATTR_FILE_PATH),
            csv_content=call.data.get(ATTR_CSV_CONTENT),
        )

    if not hass.services.has_service(DOMAIN, SERVICE_RECORD_READING):
        hass.services.async_register(
            DOMAIN,
            SERVICE_RECORD_READING,
            _async_handle_record_reading,
            schema=RECORD_READING_SCHEMA,
            supports_response=SupportsResponse.OPTIONAL,
        )

    if not hass.services.has_service(DOMAIN, SERVICE_IMPORT_CSV):
        hass.services.async_register(
            DOMAIN,
            SERVICE_IMPORT_CSV,
            _async_handle_import_csv,
            schema=IMPORT_CSV_SCHEMA,
            supports_response=SupportsResponse.OPTIONAL,
        )

    return True


async def async_migrate_entry(
    hass: HomeAssistant, entry: GridEnergyMeterConfigEntry
) -> bool:
    """Migrate v1.1 subentry-based config entries to flat v1.2 2-level structure."""
    if entry.version > 1:
        return False

    if entry.version == 1 and entry.minor_version < 2:
        points: list[dict[str, str]] = []
        seen: set[str] = set()

        raw_existing = entry.data.get(CONF_METERING_POINTS)
        if isinstance(raw_existing, list):
            for item in raw_existing:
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

        for subentry in list(entry.subentries.values()):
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

        # Detach entities and devices from subentries before removing subentries
        # so existing device_id and entity_ids remain intact.
        ent_reg = er.async_get(hass)
        for entity_entry in er.async_entries_for_config_entry(ent_reg, entry.entry_id):
            if entity_entry.config_subentry_id is not None:
                ent_reg.async_update_entity(
                    entity_entry.entity_id,
                    config_subentry_id=None,
                )

        dev_reg = dr.async_get(hass)
        for device_entry in dr.async_entries_for_config_entry(dev_reg, entry.entry_id):
            if device_entry.config_subentry_id is not None:
                dev_reg.async_update_device(
                    device_entry.id,
                    new_config_subentry_id=None,
                )

        for subentry_id in list(entry.subentries):
            hass.config_entries.async_remove_subentry(entry, subentry_id)

        service_name = str(entry.data.get(CONF_SERVICE_NAME) or entry.title)
        hass.config_entries.async_update_entry(
            entry,
            data={
                CONF_SERVICE_NAME: service_name,
                CONF_METERING_POINTS: points,
            },
            minor_version=2,
        )

    return True


async def async_setup_entry(
    hass: HomeAssistant, entry: GridEnergyMeterConfigEntry
) -> bool:
    """Set up a Grid Energy Meter service entry."""
    manager = GridEnergyMeterManager(hass, entry)
    await manager.async_setup()
    entry.runtime_data = manager

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    await manager.async_post_platform_setup()
    entry.async_on_unload(entry.add_update_listener(_async_update_listener))
    return True


async def async_remove_config_entry_device(
    hass: HomeAssistant,
    entry: GridEnergyMeterConfigEntry,
    device: dr.DeviceEntry,
) -> bool:
    """Allow deleting an extra KodPP device directly from its device page."""
    kod_pp = next(
        (ident[1] for ident in device.identifiers if ident[0] == DOMAIN),
        None,
    )
    if kod_pp is None:
        return False

    raw_points = list(entry.data.get(CONF_METERING_POINTS, []))
    if len(raw_points) <= 1:
        return False

    remaining = [
        item
        for item in raw_points
        if isinstance(item, dict) and str(item.get(CONF_KOD_PP, "")).strip() != kod_pp
    ]
    if len(remaining) == len(raw_points):
        return True

    hass.config_entries.async_update_entry(
        entry,
        data={**entry.data, CONF_METERING_POINTS: remaining},
    )
    return True


async def async_unload_entry(
    hass: HomeAssistant, entry: GridEnergyMeterConfigEntry
) -> bool:
    """Unload a Grid Energy Meter service entry."""
    if not await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        return False
    await entry.runtime_data.async_unload()
    return True


async def async_remove_entry(
    hass: HomeAssistant, entry: GridEnergyMeterConfigEntry
) -> None:
    """Remove persisted ledger data when the config entry is deleted."""
    store: Store[dict[str, object]] = Store(
        hass,
        STORAGE_VERSION,
        f"{DOMAIN}.{entry.entry_id}",
    )
    await store.async_remove()


async def _async_update_listener(
    hass: HomeAssistant, entry: GridEnergyMeterConfigEntry
) -> None:
    """Reload config entry when subentries or settings are modified."""
    await hass.config_entries.async_reload(entry.entry_id)
