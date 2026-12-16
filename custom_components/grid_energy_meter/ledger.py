"""Persistent data ledger reconciling manual meter readings and CSV imports."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
import math
from typing import Any

from .csv_parser import ParsedCsvData

_EPSILON = 1e-6


class LedgerValidationError(ValueError):
    """Raised when a manual meter reading fails validation."""

    def __init__(
        self,
        error_key: str,
        placeholders: dict[str, str] | None = None,
    ) -> None:
        """Initialize a translatable ledger validation error."""
        self.error_key = error_key
        self.placeholders = placeholders or {}
        detail = ", ".join(f"{k}={v}" for k, v in self.placeholders.items())
        super().__init__(f"{error_key} ({detail})" if detail else error_key)


def floor_to_utc_hour(ts: datetime) -> datetime:
    """Normalize a timezone-aware datetime to the start of its UTC hour."""
    if ts.tzinfo is None or ts.tzinfo.utcoffset(ts) is None:
        raise LedgerValidationError("naive_reading_time")
    return ts.astimezone(UTC).replace(minute=0, second=0, microsecond=0)


@dataclass(slots=True, frozen=True)
class ManualReadingRecord:
    """One manually entered cumulative meter reading."""

    hour_utc: datetime
    value: float
    reading_time: datetime
    recorded_at: datetime

    def as_dict(self) -> dict[str, Any]:
        """Serialize to JSON-compatible dict."""
        return {
            "value": self.value,
            "reading_time": self.reading_time.astimezone(UTC).isoformat(),
            "recorded_at": self.recorded_at.astimezone(UTC).isoformat(),
        }

    @classmethod
    def from_dict(cls, hour_iso: str, data: dict[str, Any]) -> ManualReadingRecord:
        """Deserialize from persisted JSON dict."""
        hour_utc = floor_to_utc_hour(datetime.fromisoformat(hour_iso))
        reading_time = datetime.fromisoformat(
            data.get("reading_time", hour_utc.isoformat())
        )
        recorded_at = datetime.fromisoformat(
            data.get("recorded_at", hour_utc.isoformat())
        )
        return cls(
            hour_utc=hour_utc,
            value=round(float(data["value"]), 6),
            reading_time=reading_time.astimezone(UTC),
            recorded_at=recorded_at.astimezone(UTC),
        )


@dataclass(slots=True, frozen=True)
class CompiledStatisticPoint:
    """One compiled hourly Recorder statistic point."""

    start: datetime
    state: float
    sum: float


@dataclass(slots=True, frozen=True)
class CompiledDirectionSeries:
    """Compiled series and summary metrics for a single energy direction."""

    points: list[CompiledStatisticPoint]
    current_value: float | None
    current_source: str
    effective_at: datetime | None
    csv_total_kwh: float
    csv_hours_count: int
    manual_readings_count: int
    superseded_manual_readings_count: int
    last_manual_value: float | None
    last_manual_at: datetime | None
    peak_hourly_kwh: float | None
    peak_hourly_at: datetime | None


@dataclass(slots=True)
class DirectionLedger:
    """Stores CSV hourly increments and manual cumulative readings for one direction."""

    csv_hours: dict[datetime, float] = field(default_factory=dict)
    manual_readings: dict[datetime, ManualReadingRecord] = field(default_factory=dict)
    synced_hours: set[datetime] = field(default_factory=set)
    synced_statistic_id: str | None = None

    def validate_manual_reading(self, hour_utc: datetime, value: float) -> None:
        """Ensure manual cumulative meter readings remain non-negative and monotonic."""
        if not math.isfinite(value) or value < 0:
            raise LedgerValidationError("negative_meter_reading")

        for existing_hour, record in sorted(self.manual_readings.items()):
            if existing_hour == hour_utc:
                continue
            if existing_hour < hour_utc and value + _EPSILON < record.value:
                raise LedgerValidationError(
                    "manual_reading_below_previous",
                    {
                        "new_value": f"{value:.3f}",
                        "previous_value": f"{record.value:.3f}",
                        "previous_time": record.reading_time.isoformat(),
                    },
                )
            if existing_hour > hour_utc and value - _EPSILON > record.value:
                raise LedgerValidationError(
                    "manual_reading_above_later",
                    {
                        "new_value": f"{value:.3f}",
                        "later_value": f"{record.value:.3f}",
                        "later_time": record.reading_time.isoformat(),
                    },
                )

    def record_manual(
        self,
        *,
        reading_time: datetime,
        value: float,
        recorded_at: datetime,
    ) -> bool:
        """Store a manual reading; returns True if its hour is already in CSV data."""
        hour_utc = floor_to_utc_hour(reading_time)
        rounded = round(float(value), 6)
        self.validate_manual_reading(hour_utc, rounded)
        self.manual_readings[hour_utc] = ManualReadingRecord(
            hour_utc=hour_utc,
            value=rounded,
            reading_time=reading_time.astimezone(UTC),
            recorded_at=recorded_at.astimezone(UTC),
        )
        return hour_utc in self.csv_hours

    def apply_csv_hours(self, incoming: dict[datetime, float]) -> int:
        """Merge hourly CSV values, overwriting overlapping hours; return overlap count."""
        overwritten = 0
        for raw_hour, delta in incoming.items():
            hour_utc = floor_to_utc_hour(raw_hour)
            if hour_utc in self.csv_hours:
                overwritten += 1
            self.csv_hours[hour_utc] = round(float(delta), 6)
        return overwritten

    def compile(self) -> CompiledDirectionSeries:
        """Reconcile CSV hourly deltas (higher priority) with manual meter readings."""
        if not self.csv_hours and not self.manual_readings:
            return CompiledDirectionSeries(
                points=[],
                current_value=None,
                current_source="none",
                effective_at=None,
                csv_total_kwh=0.0,
                csv_hours_count=0,
                manual_readings_count=0,
                superseded_manual_readings_count=0,
                last_manual_value=None,
                last_manual_at=None,
                peak_hourly_kwh=None,
                peak_hourly_at=None,
            )

        effective_deltas: dict[datetime, float] = {
            hour: round(delta, 6) for hour, delta in self.csv_hours.items()
        }

        sorted_manuals = [
            self.manual_readings[hour] for hour in sorted(self.manual_readings)
        ]
        superseded_count = sum(
            1 for record in sorted_manuals if record.hour_utc in self.csv_hours
        )

        # Drop manual readings inside CSV hours whenever an earlier active manual
        # reading is connected to them by an unbroken chain of CSV hours. That way
        # superseded mid-month manual readings never skew post-CSV residuals or offsets,
        # while still preserving anchors after uncovered gaps.
        active_manuals: list[ManualReadingRecord] = []
        for record in sorted_manuals:
            if record.hour_utc in self.csv_hours and active_manuals:
                prev_anchor = active_manuals[-1]
                probe = record.hour_utc
                while probe > prev_anchor.hour_utc and probe in self.csv_hours:
                    probe -= timedelta(hours=1)
                if probe == prev_anchor.hour_utc:
                    continue
            active_manuals.append(record)

        if active_manuals:
            first_hour = active_manuals[0].hour_utc
            if first_hour not in self.csv_hours:
                effective_deltas.setdefault(first_hour, 0.0)

            for prev_rec, curr_rec in zip(
                active_manuals, active_manuals[1:], strict=False
            ):
                meter_advance = max(0.0, round(curr_rec.value - prev_rec.value, 6))
                csv_covered = sum(
                    delta
                    for hour, delta in self.csv_hours.items()
                    if prev_rec.hour_utc < hour <= curr_rec.hour_utc
                )
                residual = max(0.0, round(meter_advance - csv_covered, 6))

                # Walk back from curr_rec.hour_utc to find the latest uncovered hour
                # inside (prev_rec.hour_utc, curr_rec.hour_utc].
                candidate = curr_rec.hour_utc
                while candidate > prev_rec.hour_utc and candidate in self.csv_hours:
                    candidate -= timedelta(hours=1)

                if candidate > prev_rec.hour_utc:
                    effective_deltas[candidate] = round(
                        effective_deltas.get(candidate, 0.0) + residual, 6
                    )
                    if curr_rec.hour_utc not in self.csv_hours:
                        effective_deltas.setdefault(curr_rec.hour_utc, 0.0)

        sorted_hours = sorted(effective_deltas)
        running_sum = 0.0
        sums_by_hour: dict[datetime, float] = {}
        for hour in sorted_hours:
            running_sum = round(running_sum + effective_deltas[hour], 6)
            sums_by_hour[hour] = running_sum

        if active_manuals:
            ref_record = active_manuals[-1]
            sum_at_ref = sums_by_hour[ref_record.hour_utc]
            state_offset = round(ref_record.value - sum_at_ref, 6)
        else:
            state_offset = 0.0

        points = [
            CompiledStatisticPoint(
                start=hour,
                state=round(state_offset + sums_by_hour[hour], 6),
                sum=sums_by_hour[hour],
            )
            for hour in sorted_hours
        ]

        last_csv_hour = max(self.csv_hours) if self.csv_hours else None
        last_manual = sorted_manuals[-1] if sorted_manuals else None

        if last_csv_hour is not None and (
            last_manual is None or last_csv_hour >= last_manual.hour_utc
        ):
            current_source = "csv_import"
            effective_at = last_csv_hour + timedelta(hours=1)
        elif last_manual is not None:
            current_source = "manual_reading"
            effective_at = last_manual.reading_time
        else:
            current_source = "none"
            effective_at = None

        peak_hourly_kwh: float | None = None
        peak_hourly_at: datetime | None = None
        if self.csv_hours:
            peak_hourly_at, peak_hourly_kwh = max(
                self.csv_hours.items(), key=lambda item: (item[1], item[0])
            )

        return CompiledDirectionSeries(
            points=points,
            current_value=points[-1].state if points else None,
            current_source=current_source,
            effective_at=effective_at,
            csv_total_kwh=round(sum(self.csv_hours.values()), 6),
            csv_hours_count=len(self.csv_hours),
            manual_readings_count=len(sorted_manuals),
            superseded_manual_readings_count=superseded_count,
            last_manual_value=last_manual.value if last_manual else None,
            last_manual_at=last_manual.reading_time if last_manual else None,
            peak_hourly_kwh=peak_hourly_kwh,
            peak_hourly_at=peak_hourly_at,
        )

    def as_dict(self) -> dict[str, Any]:
        """Serialize to JSON-compatible dict."""
        return {
            "csv_hours": {
                hour.isoformat(): delta
                for hour, delta in sorted(self.csv_hours.items())
            },
            "manual_readings": {
                hour.isoformat(): record.as_dict()
                for hour, record in sorted(self.manual_readings.items())
            },
            "synced_hours": [hour.isoformat() for hour in sorted(self.synced_hours)],
            "synced_statistic_id": self.synced_statistic_id,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any] | None) -> DirectionLedger:
        """Deserialize from persisted JSON dict."""
        if not data:
            return cls()
        csv_hours = {
            floor_to_utc_hour(datetime.fromisoformat(hour_iso)): round(float(val), 6)
            for hour_iso, val in data.get("csv_hours", {}).items()
        }
        manual_readings = {
            floor_to_utc_hour(datetime.fromisoformat(hour_iso)): (
                ManualReadingRecord.from_dict(hour_iso, rec_data)
            )
            for hour_iso, rec_data in data.get("manual_readings", {}).items()
        }
        synced_hours = {
            floor_to_utc_hour(datetime.fromisoformat(hour_iso))
            for hour_iso in data.get("synced_hours", [])
        }
        synced_stat_id = data.get("synced_statistic_id")
        return cls(
            csv_hours=csv_hours,
            manual_readings=manual_readings,
            synced_hours=synced_hours,
            synced_statistic_id=str(synced_stat_id) if synced_stat_id else None,
        )


def compile_balanced_points(
    imported_points: list[CompiledStatisticPoint],
    exported_points: list[CompiledStatisticPoint],
) -> list[CompiledStatisticPoint]:
    """Build hourly net balanced (imported - exported) statistic points."""
    imp_by_hour = {pt.start: pt for pt in imported_points}
    exp_by_hour = {pt.start: pt for pt in exported_points}
    all_hours = sorted(set(imp_by_hour) | set(exp_by_hour))
    if not all_hours:
        return []

    cur_imp_state = 0.0
    cur_imp_sum = 0.0
    cur_exp_state = 0.0
    cur_exp_sum = 0.0
    result: list[CompiledStatisticPoint] = []
    for hour in all_hours:
        if imp_pt := imp_by_hour.get(hour):
            cur_imp_state = imp_pt.state
            cur_imp_sum = imp_pt.sum
        if exp_pt := exp_by_hour.get(hour):
            cur_exp_state = exp_pt.state
            cur_exp_sum = exp_pt.sum
        result.append(
            CompiledStatisticPoint(
                start=hour,
                state=round(cur_imp_state - cur_exp_state, 6),
                sum=round(cur_imp_sum - cur_exp_sum, 6),
            )
        )
    return result


@dataclass(slots=True)
class MeteringPointLedger:
    """Full state and analytics for a single KodPP metering point."""

    kod_pp: str
    imported: DirectionLedger = field(default_factory=DirectionLedger)
    exported: DirectionLedger = field(default_factory=DirectionLedger)
    balanced_csv_hours: dict[datetime, float] = field(default_factory=dict)
    balanced_synced_statistic_id: str | None = None
    last_csv_import: dict[str, Any] | None = None

    def record_manual_reading(
        self,
        *,
        reading_time: datetime,
        imported_kwh: float | None,
        exported_kwh: float | None,
        recorded_at: datetime,
    ) -> dict[str, Any]:
        """Validate and record manual meter reading(s) atomically."""
        if imported_kwh is None and exported_kwh is None:
            raise LedgerValidationError("missing_reading_values")

        hour_utc = floor_to_utc_hour(reading_time)
        if imported_kwh is not None:
            self.imported.validate_manual_reading(hour_utc, imported_kwh)
        if exported_kwh is not None:
            self.exported.validate_manual_reading(hour_utc, exported_kwh)

        imported_superseded = False
        exported_superseded = False
        if imported_kwh is not None:
            imported_superseded = self.imported.record_manual(
                reading_time=reading_time,
                value=imported_kwh,
                recorded_at=recorded_at,
            )
        if exported_kwh is not None:
            exported_superseded = self.exported.record_manual(
                reading_time=reading_time,
                value=exported_kwh,
                recorded_at=recorded_at,
            )

        return {
            "kod_pp": self.kod_pp,
            "hour_utc": hour_utc.isoformat(),
            "imported_superseded_by_csv": imported_superseded,
            "exported_superseded_by_csv": exported_superseded,
        }

    def apply_csv(
        self,
        parsed: ParsedCsvData,
        *,
        imported_at: datetime,
        source_name: str,
    ) -> dict[str, Any]:
        """Merge a validated CSV export, prioritizing CSV over manual readings."""
        overwritten_imported = self.imported.apply_csv_hours(parsed.imported_hours)
        overwritten_exported = self.exported.apply_csv_hours(parsed.exported_hours)
        for raw_hour, val in parsed.balanced_hours.items():
            self.balanced_csv_hours[floor_to_utc_hour(raw_hour)] = round(float(val), 6)

        superseded_imported = sum(
            1 for hour in self.imported.manual_readings if hour in self.imported.csv_hours
        )
        superseded_exported = sum(
            1 for hour in self.exported.manual_readings if hour in self.exported.csv_hours
        )

        summary = {
            "imported_at": imported_at.astimezone(UTC).isoformat(),
            "source": source_name,
            "date_from": parsed.date_from.isoformat(),
            "date_to": parsed.date_to.isoformat(),
            "days_count": parsed.days_count,
            "imported_kwh": round(parsed.total_imported_kwh, 3),
            "exported_kwh": round(parsed.total_exported_kwh, 3),
            "net_balanced_kwh": round(parsed.total_net_balanced_kwh, 3),
            "overwritten_imported_hours": overwritten_imported,
            "overwritten_exported_hours": overwritten_exported,
            "superseded_imported_manual_readings": superseded_imported,
            "superseded_exported_manual_readings": superseded_exported,
        }
        self.last_csv_import = summary
        return summary

    def csv_coverage_bounds(self) -> tuple[datetime | None, datetime | None, int]:
        """Return (first_hour_utc, last_hour_end_utc, distinct_utc_hours_count)."""
        all_hours = set(self.imported.csv_hours) | set(self.exported.csv_hours)
        if not all_hours:
            return None, None, 0
        return (
            min(all_hours),
            max(all_hours) + timedelta(hours=1),
            len(all_hours),
        )

    def net_export_hours_count(self) -> int:
        """Count CSV hours where hourly exported energy exceeded imported energy."""
        return sum(1 for val in self.balanced_csv_hours.values() if val < -_EPSILON)

    def as_dict(self) -> dict[str, Any]:
        """Serialize to JSON-compatible dict."""
        return {
            "kod_pp": self.kod_pp,
            "imported": self.imported.as_dict(),
            "exported": self.exported.as_dict(),
            "balanced_csv_hours": {
                hour.isoformat(): val
                for hour, val in sorted(self.balanced_csv_hours.items())
            },
            "balanced_synced_statistic_id": self.balanced_synced_statistic_id,
            "last_csv_import": self.last_csv_import,
        }

    @classmethod
    def from_dict(cls, kod_pp: str, data: dict[str, Any] | None) -> MeteringPointLedger:
        """Deserialize from persisted JSON dict."""
        if not data:
            return cls(kod_pp=kod_pp)
        balanced = {
            floor_to_utc_hour(datetime.fromisoformat(hour_iso)): round(float(val), 6)
            for hour_iso, val in data.get("balanced_csv_hours", {}).items()
        }
        bal_stat = data.get("balanced_synced_statistic_id")
        return cls(
            kod_pp=kod_pp,
            imported=DirectionLedger.from_dict(data.get("imported")),
            exported=DirectionLedger.from_dict(data.get("exported")),
            balanced_csv_hours=balanced,
            balanced_synced_statistic_id=str(bal_stat) if bal_stat else None,
            last_csv_import=data.get("last_csv_import"),
        )
