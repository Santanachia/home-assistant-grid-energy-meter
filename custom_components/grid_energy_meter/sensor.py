"""Sensor entities for Grid Energy Meter metering points (KodPP)."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Any, override

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import EntityCategory, UnitOfEnergy
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import GridEnergyMeterConfigEntry
from .const import DOMAIN
from .manager import GridEnergyMeterManager, MeteringPointSnapshot

PARALLEL_UPDATES = 0


def _iso_or_none(value: datetime | None) -> str | None:
    """Format an optional datetime as ISO 8601 string."""
    return value.isoformat() if value is not None else None


@dataclass(frozen=True, kw_only=True)
class GridEnergyMeterSensorDescription(SensorEntityDescription):
    """Describes a sensor attached to a KodPP metering point device."""

    value_fn: Callable[[MeteringPointSnapshot], float | datetime | None]
    attrs_fn: Callable[[MeteringPointSnapshot], dict[str, Any]] = lambda _: {}


SENSORS: tuple[GridEnergyMeterSensorDescription, ...] = (
    GridEnergyMeterSensorDescription(
        key="imported_energy",
        translation_key="imported_energy",
        device_class=SensorDeviceClass.ENERGY,
        state_class=SensorStateClass.TOTAL,
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        suggested_display_precision=3,
        value_fn=lambda snap: snap.imported.current_value,
        attrs_fn=lambda snap: {
            "kod_pp": snap.kod_pp,
            "statistic_id": snap.imported_statistic_id,
            "data_source": snap.imported.current_source,
            "effective_at": _iso_or_none(snap.imported.effective_at),
            "last_synced_at": _iso_or_none(snap.last_synced_at),
            "csv_imported_total_kwh": round(snap.imported.csv_total_kwh, 3),
            "csv_hours_count": snap.imported.csv_hours_count,
            "manual_readings_count": snap.imported.manual_readings_count,
            "superseded_manual_readings_count": (
                snap.imported.superseded_manual_readings_count
            ),
            "last_manual_reading_kwh": snap.imported.last_manual_value,
            "last_manual_reading_at": _iso_or_none(snap.imported.last_manual_at),
            "peak_hourly_import_kwh": snap.imported.peak_hourly_kwh,
            "peak_hourly_import_at": _iso_or_none(snap.imported.peak_hourly_at),
        },
    ),
    GridEnergyMeterSensorDescription(
        key="exported_energy",
        translation_key="exported_energy",
        device_class=SensorDeviceClass.ENERGY,
        state_class=SensorStateClass.TOTAL,
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        suggested_display_precision=3,
        value_fn=lambda snap: snap.exported.current_value,
        attrs_fn=lambda snap: {
            "kod_pp": snap.kod_pp,
            "statistic_id": snap.exported_statistic_id,
            "data_source": snap.exported.current_source,
            "effective_at": _iso_or_none(snap.exported.effective_at),
            "last_synced_at": _iso_or_none(snap.last_synced_at),
            "csv_exported_total_kwh": round(snap.exported.csv_total_kwh, 3),
            "csv_hours_count": snap.exported.csv_hours_count,
            "manual_readings_count": snap.exported.manual_readings_count,
            "superseded_manual_readings_count": (
                snap.exported.superseded_manual_readings_count
            ),
            "last_manual_reading_kwh": snap.exported.last_manual_value,
            "last_manual_reading_at": _iso_or_none(snap.exported.last_manual_at),
            "peak_hourly_export_kwh": snap.exported.peak_hourly_kwh,
            "peak_hourly_export_at": _iso_or_none(snap.exported.peak_hourly_at),
        },
    ),
    GridEnergyMeterSensorDescription(
        key="net_balanced_energy",
        translation_key="net_balanced_energy",
        device_class=SensorDeviceClass.ENERGY,
        state_class=SensorStateClass.TOTAL,
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        suggested_display_precision=3,
        value_fn=lambda snap: snap.net_balanced_value,
        attrs_fn=lambda snap: {
            "kod_pp": snap.kod_pp,
            "statistic_id": snap.net_balanced_statistic_id,
            "last_synced_at": _iso_or_none(snap.last_synced_at),
            "csv_net_balanced_total_kwh": round(snap.csv_net_balanced_total_kwh, 3),
            "net_export_hours_count": snap.net_export_hours_count,
            "csv_coverage_start": _iso_or_none(snap.csv_coverage_start),
            "csv_coverage_end": _iso_or_none(snap.csv_coverage_end),
            "csv_hours_count": snap.csv_hours_count,
        },
    ),
    GridEnergyMeterSensorDescription(
        key="latest_data_time",
        translation_key="latest_data_time",
        device_class=SensorDeviceClass.TIMESTAMP,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda snap: snap.latest_data_time,
        attrs_fn=lambda snap: {
            "kod_pp": snap.kod_pp,
            "imported_statistic_id": snap.imported_statistic_id,
            "exported_statistic_id": snap.exported_statistic_id,
        },
    ),
    GridEnergyMeterSensorDescription(
        key="last_csv_import",
        translation_key="last_csv_import",
        device_class=SensorDeviceClass.TIMESTAMP,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda snap: snap.last_csv_import_time,
        attrs_fn=lambda snap: {
            "kod_pp": snap.kod_pp,
            **(snap.last_csv_import or {}),
        },
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: GridEnergyMeterConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up sensors for every configured KodPP metering point."""
    manager = entry.runtime_data
    entities: list[GridEnergyMeterSensor] = [
        GridEnergyMeterSensor(manager, kod_pp, description)
        for kod_pp in manager.points_by_kod_pp()
        for description in SENSORS
    ]
    if entities:
        async_add_entities(entities)


class GridEnergyMeterSensor(SensorEntity):
    """Sensor entity belonging to a KodPP metering point device."""

    _attr_has_entity_name = True
    _attr_should_poll = False
    entity_description: GridEnergyMeterSensorDescription

    def __init__(
        self,
        manager: GridEnergyMeterManager,
        kod_pp: str,
        description: GridEnergyMeterSensorDescription,
    ) -> None:
        """Initialize sensor entity."""
        self._manager = manager
        self._kod_pp = kod_pp
        self.entity_description = description
        self._attr_unique_id = f"{kod_pp}_{description.key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, kod_pp)},
            name=manager.point_title(kod_pp),
            manufacturer=manager.service_name,
            model=f"Metering Point ({kod_pp})",
            serial_number=kod_pp,
            entry_type=DeviceEntryType.SERVICE,
        )

    @property
    def _snapshot(self) -> MeteringPointSnapshot | None:
        """Return current snapshot for this KodPP."""
        return self._manager.get_snapshot(self._kod_pp)

    @property
    @override
    def available(self) -> bool:
        """Return True while this KodPP snapshot is active."""
        return self._snapshot is not None

    @property
    @override
    def native_value(self) -> float | datetime | None:
        """Return current sensor value."""
        snapshot = self._snapshot
        if snapshot is None:
            return None
        return self.entity_description.value_fn(snapshot)

    @property
    @override
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return extra metadata and CSV analytics attributes."""
        snapshot = self._snapshot
        if snapshot is None:
            return {}
        return self.entity_description.attrs_fn(snapshot)

    @override
    async def async_added_to_hass(self) -> None:
        """Subscribe to manager snapshot updates."""
        await super().async_added_to_hass()

        @callback
        def _handle_update() -> None:
            self.async_write_ha_state()

        self.async_on_remove(self._manager.async_add_listener(_handle_update))
