"""Recorder entity statistics synchronization for Grid Energy Meter."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
import re

from homeassistant.components.recorder import DOMAIN as RECORDER_DOMAIN, get_instance
from homeassistant.components.recorder.db_schema import StatisticsShortTerm
from homeassistant.components.recorder.models import (
    StatisticData,
    StatisticMeanType,
    StatisticMetaData,
)
from homeassistant.components.recorder.statistics import async_import_statistics
from homeassistant.components.recorder.tasks import PurgeEntitiesTask
from homeassistant.const import UnitOfEnergy
from homeassistant.core import HomeAssistant, callback, valid_entity_id
from homeassistant.util import dt as dt_util
from homeassistant.util.unit_conversion import EnergyConverter

from .const import DIRECTION_EXPORTED, DIRECTION_IMPORTED, DOMAIN
from .ledger import CompiledStatisticPoint

_CLEAR_RANGE_START = datetime(2000, 1, 1, tzinfo=UTC)
_SHORT_TERM_WINDOW = timedelta(days=14)


def slugify_kod_pp(kod_pp: str) -> str:
    """Convert any valid KodPP into a single-underscore slug."""
    slug = re.sub(r"[^0-9a-z]+", "_", kod_pp.lower()).strip("_")
    return slug or "point"


def build_legacy_external_statistic_id(kod_pp: str, direction: str) -> str:
    """Return the legacy v1 external statistic_id so it can be cleaned up."""
    return f"{DOMAIN}:pp_{slugify_kod_pp(kod_pp)}_{direction}"


def build_entity_statistic_metadata(entity_id: str) -> StatisticMetaData:
    """Create Recorder StatisticMetaData attached directly to a sensor entity."""
    return StatisticMetaData(
        mean_type=StatisticMeanType.NONE,
        has_sum=True,
        name=None,
        source=RECORDER_DOMAIN,
        statistic_id=entity_id,
        unit_class=EnergyConverter.UNIT_CLASS,
        unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
    )


@callback
def async_remove_legacy_external_statistics(
    hass: HomeAssistant, kod_pp: str
) -> None:
    """Delete legacy detached grid_energy_meter:pp_* external statistics."""
    legacy_ids = [
        build_legacy_external_statistic_id(kod_pp, DIRECTION_IMPORTED),
        build_legacy_external_statistic_id(kod_pp, DIRECTION_EXPORTED),
    ]
    get_instance(hass).async_clear_statistics(legacy_ids)


@callback
def async_purge_entity_states(
    hass: HomeAssistant, entity_ids: set[str]
) -> None:
    """Purge raw states rows so History charts render pure hourly statistics without import-time jumps."""
    targets = {eid for eid in entity_ids if eid and valid_entity_id(eid)}
    if not targets:
        return
    purge_before = dt_util.utcnow() + timedelta(seconds=1)
    get_instance(hass).queue_task(
        PurgeEntitiesTask(
            entity_filter=lambda eid, allowed=targets: eid in allowed,
            purge_before=purge_before,
        )
    )


@callback
def async_sync_entity_statistics(
    hass: HomeAssistant,
    *,
    entity_id: str,
    points: list[CompiledStatisticPoint],
) -> None:
    """Replace an entity's long-term and short-term statistics with exact hourly series."""
    if not entity_id or not valid_entity_id(entity_id) or not points:
        return

    now_utc = dt_util.utcnow()
    recorder = get_instance(hass)
    metadata = build_entity_statistic_metadata(entity_id)

    # Clear all prior hourly and 5-minute rows (including any flat rows compiled
    # between imports) while keeping statistics_meta intact.
    recorder.async_clear_statistics(
        [entity_id],
        start_time=_CLEAR_RANGE_START,
        end_time=now_utc + timedelta(days=2),
    )

    hourly_rows = [
        StatisticData(
            start=point.start.astimezone(UTC),
            state=point.state,
            sum=point.sum,
        )
        for point in points
    ]
    async_import_statistics(hass, metadata, hourly_rows)

    # Seed short-term statistics with recent points plus the latest completed 5-minute
    # slot so Recorder's periodic 5-minute compiler sees zero delta at current state.
    recent_cutoff = now_utc - _SHORT_TERM_WINDOW
    short_term_by_start: dict[datetime, StatisticData] = {
        point.start.astimezone(UTC): StatisticData(
            start=point.start.astimezone(UTC),
            state=point.state,
            sum=point.sum,
        )
        for point in points
        if point.start >= recent_cutoff
    }

    current_5min_minute = now_utc.minute - (now_utc.minute % 5)
    last_completed_5min = now_utc.replace(
        minute=current_5min_minute, second=0, microsecond=0
    ) - timedelta(minutes=5)
    last_point = points[-1]
    if last_point.start.astimezone(UTC) < last_completed_5min:
        short_term_by_start[last_completed_5min] = StatisticData(
            start=last_completed_5min,
            state=last_point.state,
            sum=last_point.sum,
        )

    short_term_rows = [
        short_term_by_start[ts] for ts in sorted(short_term_by_start)
    ]
    recorder.async_import_statistics(
        metadata,
        short_term_rows,
        StatisticsShortTerm,
    )
