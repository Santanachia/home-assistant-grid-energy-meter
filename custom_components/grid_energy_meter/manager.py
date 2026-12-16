"""Runtime manager for Grid Energy Meter config entries and metering points."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
import logging
from pathlib import Path
from typing import Any

from homeassistant.components.file_upload import process_uploaded_file
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EVENT_HOMEASSISTANT_STOP
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .const import (
    CONF_KOD_PP,
    CONF_METERING_POINTS,
    CONF_POINT_NAME,
    CONF_SERVICE_NAME,
    DOMAIN,
    EXPECTED_CSV_HEADER_EXAMPLE,
    STORAGE_VERSION,
    SUBENTRY_TYPE_METERING_POINT,
)
from .csv_parser import CsvFormatError, parse_osd_csv, read_csv_file_text
from .ledger import (
    CompiledDirectionSeries,
    CompiledStatisticPoint,
    LedgerValidationError,
    MeteringPointLedger,
    compile_balanced_points,
)
from .statistics import (
    async_purge_entity_states,
    async_remove_legacy_external_statistics,
    async_sync_entity_statistics,
)

_LOGGER = logging.getLogger(__name__)

_FORBIDDEN_CONFIG_FILENAMES = {"secrets.yaml", "known_devices.yaml"}


@dataclass(slots=True)
class MeteringPointSnapshot:
    """Current computed state and metadata for one KodPP metering point."""

    kod_pp: str
    point_title: str
    service_name: str
    imported: CompiledDirectionSeries
    exported: CompiledDirectionSeries
    balanced_points: list[CompiledStatisticPoint]
    imported_statistic_id: str | None
    exported_statistic_id: str | None
    net_balanced_statistic_id: str | None
    net_balanced_value: float | None
    csv_net_balanced_total_kwh: float
    csv_coverage_start: datetime | None
    csv_coverage_end: datetime | None
    csv_hours_count: int
    net_export_hours_count: int
    latest_data_time: datetime | None
    last_csv_import_time: datetime | None
    last_csv_import: dict[str, Any] | None
    last_synced_at: datetime | None


class GridEnergyMeterManager:
    """Manages persistent ledgers, Recorder statistics, and listeners for an entry."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        """Initialize manager for a config entry."""
        self.hass = hass
        self.entry = entry
        self._store: Store[dict[str, Any]] = Store(
            hass,
            STORAGE_VERSION,
            f"{DOMAIN}.{entry.entry_id}",
        )
        self._ledgers: dict[str, MeteringPointLedger] = {}
        self._snapshots: dict[str, MeteringPointSnapshot] = {}
        self._listeners: list[Callable[[], None]] = []

    @property
    def service_name(self) -> str:
        """Return the configured service name."""
        return str(self.entry.data.get(CONF_SERVICE_NAME) or self.entry.title)

    def points_by_kod_pp(self) -> dict[str, dict[str, str]]:
        """Return configured metering points keyed by KodPP."""
        result: dict[str, dict[str, str]] = {}
        raw_points = self.entry.data.get(CONF_METERING_POINTS)
        if isinstance(raw_points, list):
            for item in raw_points:
                if not isinstance(item, dict):
                    continue
                kod_pp = str(item.get(CONF_KOD_PP, "")).strip()
                if not kod_pp:
                    continue
                point_data: dict[str, str] = {CONF_KOD_PP: kod_pp}
                point_name = str(item.get(CONF_POINT_NAME, "")).strip()
                if point_name:
                    point_data[CONF_POINT_NAME] = point_name
                result[kod_pp] = point_data

        # Fallback for pre-migration subentries if present
        for subentry in self.entry.subentries.values():
            if subentry.subentry_type != SUBENTRY_TYPE_METERING_POINT:
                continue
            kod_pp = str(subentry.data.get(CONF_KOD_PP, "")).strip()
            if kod_pp and kod_pp not in result:
                point_data = {CONF_KOD_PP: kod_pp}
                point_name = str(subentry.data.get(CONF_POINT_NAME, "")).strip()
                if point_name:
                    point_data[CONF_POINT_NAME] = point_name
                result[kod_pp] = point_data
        return result

    def point_title(self, kod_pp: str) -> str:
        """Return display title for a KodPP device."""
        point = self.points_by_kod_pp().get(kod_pp)
        if point and point.get(CONF_POINT_NAME):
            return point[CONF_POINT_NAME]
        return f"{self.service_name} ({kod_pp})"

    def get_snapshot(self, kod_pp: str) -> MeteringPointSnapshot | None:
        """Return current compiled snapshot for a KodPP."""
        return self._snapshots.get(kod_pp)

    def get_ledger(self, kod_pp: str) -> MeteringPointLedger | None:
        """Return raw ledger for diagnostics."""
        return self._ledgers.get(kod_pp)

    @callback
    def async_add_listener(self, listener: Callable[[], None]) -> Callable[[], None]:
        """Register an entity update callback."""
        self._listeners.append(listener)

        @callback
        def _remove() -> None:
            if listener in self._listeners:
                self._listeners.remove(listener)

        return _remove

    @callback
    def _notify_listeners(self) -> None:
        """Notify all sensor entities that snapshots changed."""
        for listener in list(self._listeners):
            listener()

    def _resolve_sensor_entity_id(self, kod_pp: str, key: str) -> str | None:
        """Look up the registered sensor entity_id for a KodPP and sensor key."""
        ent_reg = er.async_get(self.hass)
        return ent_reg.async_get_entity_id("sensor", DOMAIN, f"{kod_pp}_{key}")

    async def async_setup(self) -> None:
        """Load persisted ledgers and clean stale devices before platform setup."""
        stored = await self._store.async_load() or {}
        raw_points = stored.get("points", {})

        active_points = self.points_by_kod_pp()
        for kod_pp, raw_ledger in raw_points.items():
            self._ledgers[kod_pp] = MeteringPointLedger.from_dict(kod_pp, raw_ledger)

        dev_reg = dr.async_get(self.hass)
        for kod_pp in active_points:
            ledger = self._ledgers.setdefault(
                kod_pp, MeteringPointLedger(kod_pp=kod_pp)
            )
            title = self.point_title(kod_pp)
            self._snapshots[kod_pp] = self._build_snapshot(kod_pp, title, ledger)
            existing_dev = dev_reg.async_get_device_by_identifier(
                (DOMAIN, kod_pp), self.entry.entry_id
            )
            if existing_dev is not None and (
                existing_dev.name != title
                or existing_dev.manufacturer != self.service_name
            ):
                dev_reg.async_update_device(
                    existing_dev.id,
                    name=title,
                    manufacturer=self.service_name,
                )

        self._cleanup_removed_point_devices(set(active_points))

        self.entry.async_on_unload(
            self.hass.bus.async_listen_once(
                EVENT_HOMEASSISTANT_STOP, self._async_save_now
            )
        )

    async def async_post_platform_setup(self) -> None:
        """Attach entity IDs and migrate/sync persisted hourly data onto sensor entities."""
        dirty = False
        for kod_pp in self.points_by_kod_pp():
            ledger = self._ledgers[kod_pp]
            title = self.point_title(kod_pp)
            snapshot = self._build_snapshot(kod_pp, title, ledger)
            self._snapshots[kod_pp] = snapshot

            imp_eid = snapshot.imported_statistic_id
            exp_eid = snapshot.exported_statistic_id
            bal_eid = snapshot.net_balanced_statistic_id

            needs_sync = (
                (
                    bool(snapshot.imported.points)
                    and imp_eid is not None
                    and ledger.imported.synced_statistic_id != imp_eid
                )
                or (
                    bool(snapshot.exported.points)
                    and exp_eid is not None
                    and ledger.exported.synced_statistic_id != exp_eid
                )
                or (
                    bool(snapshot.balanced_points)
                    and bal_eid is not None
                    and ledger.balanced_synced_statistic_id != bal_eid
                )
            )

            if needs_sync:
                async_remove_legacy_external_statistics(self.hass, kod_pp)
                self._sync_and_refresh_point(kod_pp, ledger)
                dirty = True
            else:
                self._notify_listeners()
                if (
                    snapshot.imported.points
                    or snapshot.exported.points
                    or snapshot.balanced_points
                ):
                    async_purge_entity_states(
                        self.hass,
                        {
                            eid
                            for eid in (imp_eid, exp_eid, bal_eid)
                            if eid is not None
                        },
                    )

        if dirty:
            await self._async_save_now()

    @callback
    def _cleanup_removed_point_devices(self, active_kod_pps: set[str]) -> None:
        """Remove devices whose metering point was deleted from configuration."""
        dev_reg = dr.async_get(self.hass)
        ent_reg = er.async_get(self.hass)
        for device in dr.async_entries_for_config_entry(dev_reg, self.entry.entry_id):
            domain_kod_pps = {
                ident[1] for ident in device.identifiers if ident[0] == DOMAIN
            }
            if not domain_kod_pps or not domain_kod_pps.isdisjoint(active_kod_pps):
                continue
            for entity_entry in er.async_entries_for_device(
                ent_reg, device.id, include_disabled_entities=True
            ):
                if entity_entry.config_entry_id == self.entry.entry_id:
                    ent_reg.async_remove(entity_entry.entity_id)
            dev_reg.async_remove_device(device.id)

    def _build_snapshot(
        self,
        kod_pp: str,
        point_title: str,
        ledger: MeteringPointLedger,
    ) -> MeteringPointSnapshot:
        """Compile series and derived metrics for one KodPP."""
        imported_series = ledger.imported.compile()
        exported_series = ledger.exported.compile()
        balanced_points = compile_balanced_points(
            imported_series.points, exported_series.points
        )

        if balanced_points:
            net_balanced_value: float | None = balanced_points[-1].state
        elif (
            imported_series.current_value is not None
            or exported_series.current_value is not None
        ):
            net_balanced_value = round(
                (imported_series.current_value or 0.0)
                - (exported_series.current_value or 0.0),
                6,
            )
        else:
            net_balanced_value = None

        csv_start, csv_end, csv_hours_count = ledger.csv_coverage_bounds()
        csv_net_total = round(sum(ledger.balanced_csv_hours.values()), 6)

        candidate_times = [
            ts
            for ts in (imported_series.effective_at, exported_series.effective_at)
            if ts is not None
        ]
        latest_data_time = max(candidate_times) if candidate_times else None

        last_import_time: datetime | None = None
        if ledger.last_csv_import and ledger.last_csv_import.get("imported_at"):
            last_import_time = datetime.fromisoformat(
                ledger.last_csv_import["imported_at"]
            )

        return MeteringPointSnapshot(
            kod_pp=kod_pp,
            point_title=point_title,
            service_name=self.service_name,
            imported=imported_series,
            exported=exported_series,
            balanced_points=balanced_points,
            imported_statistic_id=self._resolve_sensor_entity_id(
                kod_pp, "imported_energy"
            ),
            exported_statistic_id=self._resolve_sensor_entity_id(
                kod_pp, "exported_energy"
            ),
            net_balanced_statistic_id=self._resolve_sensor_entity_id(
                kod_pp, "net_balanced_energy"
            ),
            net_balanced_value=net_balanced_value,
            csv_net_balanced_total_kwh=csv_net_total,
            csv_coverage_start=csv_start,
            csv_coverage_end=csv_end,
            csv_hours_count=csv_hours_count,
            net_export_hours_count=ledger.net_export_hours_count(),
            latest_data_time=latest_data_time,
            last_csv_import_time=last_import_time,
            last_csv_import=ledger.last_csv_import,
            last_synced_at=dt_util.utcnow(),
        )

    def _serialize_store(self) -> dict[str, Any]:
        """Serialize all point ledgers for storage."""
        return {
            "points": {
                kod_pp: ledger.as_dict()
                for kod_pp, ledger in sorted(self._ledgers.items())
            }
        }

    async def _async_save_now(self, _event: Event | None = None) -> None:
        """Persist ledger state immediately."""
        await self._store.async_save(self._serialize_store())

    async def async_unload(self) -> None:
        """Persist state before unload."""
        await self._async_save_now()

    def _require_configured_kod_pp(self, kod_pp: str) -> MeteringPointLedger:
        """Verify that KodPP belongs to this entry and return its ledger."""
        if kod_pp not in self.points_by_kod_pp():
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="unknown_metering_point",
                translation_placeholders={"kod_pp": kod_pp},
            )
        return self._ledgers.setdefault(kod_pp, MeteringPointLedger(kod_pp=kod_pp))

    def _sync_and_refresh_point(
        self, kod_pp: str, ledger: MeteringPointLedger
    ) -> MeteringPointSnapshot:
        """Recompile a KodPP ledger, notify entities, and push entity Recorder statistics."""
        title = self.point_title(kod_pp)
        snapshot = self._build_snapshot(kod_pp, title, ledger)
        self._snapshots[kod_pp] = snapshot
        # Notify entities first so hass.states has fresh last_updated before purging DB states
        self._notify_listeners()

        imp_eid = snapshot.imported_statistic_id
        exp_eid = snapshot.exported_statistic_id
        bal_eid = snapshot.net_balanced_statistic_id

        purge_targets: set[str] = set()
        if imp_eid and snapshot.imported.points:
            purge_targets.add(imp_eid)
        if exp_eid and snapshot.exported.points:
            purge_targets.add(exp_eid)
        if bal_eid and snapshot.balanced_points:
            purge_targets.add(bal_eid)

        if purge_targets:
            async_purge_entity_states(self.hass, purge_targets)

        if imp_eid and snapshot.imported.points:
            async_sync_entity_statistics(
                self.hass,
                entity_id=imp_eid,
                points=snapshot.imported.points,
            )
            ledger.imported.synced_hours = {pt.start for pt in snapshot.imported.points}
            ledger.imported.synced_statistic_id = imp_eid

        if exp_eid and snapshot.exported.points:
            async_sync_entity_statistics(
                self.hass,
                entity_id=exp_eid,
                points=snapshot.exported.points,
            )
            ledger.exported.synced_hours = {pt.start for pt in snapshot.exported.points}
            ledger.exported.synced_statistic_id = exp_eid

        if bal_eid and snapshot.balanced_points:
            async_sync_entity_statistics(
                self.hass,
                entity_id=bal_eid,
                points=snapshot.balanced_points,
            )
            ledger.balanced_synced_statistic_id = bal_eid

        return snapshot

    async def async_record_reading(
        self,
        *,
        kod_pp: str,
        reading_time: datetime,
        imported_energy: float | None,
        exported_energy: float | None,
    ) -> dict[str, Any]:
        """Record a manual cumulative meter reading for a KodPP."""
        ledger = self._require_configured_kod_pp(kod_pp)
        if reading_time.tzinfo is None or reading_time.tzinfo.utcoffset(reading_time) is None:
            reading_time = reading_time.replace(tzinfo=dt_util.get_default_time_zone())

        try:
            result = ledger.record_manual_reading(
                reading_time=reading_time,
                imported_kwh=imported_energy,
                exported_kwh=exported_energy,
                recorded_at=dt_util.utcnow(),
            )
        except LedgerValidationError as err:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key=err.error_key,
                translation_placeholders=err.placeholders,
            ) from err

        snapshot = self._sync_and_refresh_point(kod_pp, ledger)
        await self._async_save_now()

        return {
            **result,
            "current_imported_kwh": snapshot.imported.current_value,
            "current_exported_kwh": snapshot.exported.current_value,
            "imported_statistic_id": snapshot.imported_statistic_id,
            "exported_statistic_id": snapshot.exported_statistic_id,
        }

    def _resolve_and_validate_csv_path(self, raw_path: str) -> Path:
        """Validate that raw_path points to an allowed .csv file."""
        cleaned = raw_path.strip()
        if not cleaned.lower().endswith(".csv"):
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="invalid_file_extension",
                translation_placeholders={
                    "file_path": cleaned,
                    "expected_header": EXPECTED_CSV_HEADER_EXAMPLE,
                },
            )

        candidate = Path(cleaned)
        if not candidate.is_absolute():
            candidate = Path(self.hass.config.path(cleaned))

        try:
            resolved = candidate.resolve(strict=False)
        except OSError as err:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="file_not_allowed",
                translation_placeholders={"file_path": cleaned},
            ) from err

        config_root = Path(self.hass.config.config_dir).resolve()
        in_config_dir = resolved.is_relative_to(config_root)
        in_allowlist = self.hass.config.is_allowed_path(str(resolved))
        if not (in_config_dir or in_allowlist):
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="file_not_allowed",
                translation_placeholders={"file_path": cleaned},
            )

        if (
            ".storage" in resolved.parts
            or resolved.name.lower() in _FORBIDDEN_CONFIG_FILENAMES
        ):
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="file_not_allowed",
                translation_placeholders={"file_path": cleaned},
            )

        return resolved

    async def async_import_csv(
        self,
        *,
        kod_pp: str,
        uploaded_file_id: str | None = None,
        file_path: str | None = None,
        csv_content: str | None = None,
    ) -> dict[str, Any]:
        """Parse, validate, and import an OSD hourly CSV export for a KodPP."""
        ledger = self._require_configured_kod_pp(kod_pp)

        has_upload = bool(uploaded_file_id and uploaded_file_id.strip())
        has_path = bool(file_path and file_path.strip())
        has_content = bool(csv_content and csv_content.strip())
        if sum((has_upload, has_path, has_content)) != 1:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="provide_exactly_one_csv_source",
            )

        local_tz = dt_util.get_default_time_zone()
        source_name = "inline_csv"

        try:
            if has_upload:
                assert uploaded_file_id is not None
                source_name, parsed = await self.hass.async_add_executor_job(
                    self._read_and_parse_uploaded_file,
                    self.hass,
                    uploaded_file_id.strip(),
                    kod_pp,
                    local_tz,
                )
            elif has_path:
                assert file_path is not None
                resolved_path = self._resolve_and_validate_csv_path(file_path)
                source_name = resolved_path.name
                parsed = await self.hass.async_add_executor_job(
                    self._read_and_parse_file,
                    resolved_path,
                    kod_pp,
                    local_tz,
                )
            else:
                assert csv_content is not None
                parsed = await self.hass.async_add_executor_job(
                    lambda: parse_osd_csv(
                        csv_content,
                        expected_kod_pp=kod_pp,
                        local_tz=local_tz,
                    )
                )
        except CsvFormatError as err:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key=err.error_key,
                translation_placeholders=err.placeholders,
            ) from err

        summary = ledger.apply_csv(
            parsed,
            imported_at=dt_util.utcnow(),
            source_name=source_name,
        )
        snapshot = self._sync_and_refresh_point(kod_pp, ledger)
        await self._async_save_now()

        _LOGGER.info(
            "Imported %d day(s) (%s..%s) for KodPP %s from %s",
            parsed.days_count,
            parsed.date_from.isoformat(),
            parsed.date_to.isoformat(),
            kod_pp,
            source_name,
        )

        return {
            "kod_pp": kod_pp,
            **summary,
            "current_imported_kwh": snapshot.imported.current_value,
            "current_exported_kwh": snapshot.exported.current_value,
            "imported_statistic_id": snapshot.imported_statistic_id,
            "exported_statistic_id": snapshot.exported_statistic_id,
        }

    @staticmethod
    def _read_and_parse_uploaded_file(
        hass: HomeAssistant,
        uploaded_file_id: str,
        kod_pp: str,
        local_tz: Any,
    ) -> tuple[str, Any]:
        """Read and parse a browser-uploaded CSV file on the executor thread."""
        try:
            with process_uploaded_file(hass, uploaded_file_id) as temp_path:
                source_name = temp_path.name
                if not source_name.lower().endswith(".csv"):
                    raise CsvFormatError(
                        "invalid_file_extension",
                        {
                            "file_path": source_name,
                            "expected_header": EXPECTED_CSV_HEADER_EXAMPLE,
                        },
                    )
                text = read_csv_file_text(temp_path)
        except CsvFormatError:
            raise
        except ValueError as err:
            raise CsvFormatError(
                "uploaded_file_not_found",
                {"file_id": uploaded_file_id},
            ) from err

        return source_name, parse_osd_csv(
            text,
            expected_kod_pp=kod_pp,
            local_tz=local_tz,
        )

    @staticmethod
    def _read_and_parse_file(
        resolved_path: Path,
        kod_pp: str,
        local_tz: Any,
    ) -> Any:
        """Read and parse CSV file in executor thread."""
        text = read_csv_file_text(resolved_path)
        return parse_osd_csv(
            text,
            expected_kod_pp=kod_pp,
            local_tz=local_tz,
        )
