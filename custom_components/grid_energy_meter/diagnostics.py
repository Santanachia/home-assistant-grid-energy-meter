"""Diagnostics support for Grid Energy Meter."""

from __future__ import annotations

from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr

from . import GridEnergyMeterConfigEntry
from .const import DOMAIN
from .manager import MeteringPointSnapshot


def _snapshot_summary(snap: MeteringPointSnapshot) -> dict[str, Any]:
    """Build a concise JSON-serializable summary of a KodPP snapshot."""
    return {
        "kod_pp": snap.kod_pp,
        "point_title": snap.point_title,
        "imported_statistic_id": snap.imported_statistic_id,
        "exported_statistic_id": snap.exported_statistic_id,
        "current_imported_kwh": snap.imported.current_value,
        "current_exported_kwh": snap.exported.current_value,
        "net_balanced_kwh": snap.net_balanced_value,
        "imported_source": snap.imported.current_source,
        "exported_source": snap.exported.current_source,
        "csv_hours_count": snap.csv_hours_count,
        "csv_coverage_start": (
            snap.csv_coverage_start.isoformat() if snap.csv_coverage_start else None
        ),
        "csv_coverage_end": (
            snap.csv_coverage_end.isoformat() if snap.csv_coverage_end else None
        ),
        "net_export_hours_count": snap.net_export_hours_count,
        "imported_manual_readings_count": snap.imported.manual_readings_count,
        "exported_manual_readings_count": snap.exported.manual_readings_count,
        "last_csv_import": snap.last_csv_import,
    }


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: GridEnergyMeterConfigEntry
) -> dict[str, Any]:
    """Return diagnostics for a Grid Energy Meter config entry."""
    manager = entry.runtime_data
    points: dict[str, Any] = {}
    for kod_pp in manager.points_by_kod_pp():
        if snap := manager.get_snapshot(kod_pp):
            points[kod_pp] = _snapshot_summary(snap)
    return {
        "service_name": manager.service_name,
        "metering_points": points,
    }


async def async_get_device_diagnostics(
    hass: HomeAssistant,
    entry: GridEnergyMeterConfigEntry,
    device: dr.DeviceEntry,
) -> dict[str, Any]:
    """Return diagnostics for a single KodPP metering point device."""
    manager = entry.runtime_data
    kod_pp = next(
        (ident[1] for ident in device.identifiers if ident[0] == DOMAIN),
        None,
    )
    if kod_pp is None or (snap := manager.get_snapshot(kod_pp)) is None:
        return {"error": "unknown_device"}

    ledger = manager.get_ledger(kod_pp)
    return {
        "summary": _snapshot_summary(snap),
        "manual_readings": {
            "imported": (
                {
                    hour.isoformat(): rec.as_dict()
                    for hour, rec in sorted(ledger.imported.manual_readings.items())
                }
                if ledger
                else {}
            ),
            "exported": (
                {
                    hour.isoformat(): rec.as_dict()
                    for hour, rec in sorted(ledger.exported.manual_readings.items())
                }
                if ledger
                else {}
            ),
        },
    }
