"""Parser and validator for Polish OSD / PGE hourly energy CSV exports."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta, tzinfo
import math
from pathlib import Path
import re

from .const import (
    DIRECTION_BALANCED,
    DIRECTION_EXPORTED,
    DIRECTION_IMPORTED,
    EXPECTED_CSV_HEADER_EXAMPLE,
    MAX_CSV_BYTES,
)

_BASE_COLUMNS = ["KodPP", "DataOdczytu", "Kierunek"]
_HOURS_24 = [f"H{hour:02d}" for hour in range(1, 25)]
_HOURS_25_H02A = ["H01", "H02", "H02A", *[f"H{hour:02d}" for hour in range(3, 25)]]
_HOURS_25_H25 = [f"H{hour:02d}" for hour in range(1, 26)]

_DECIMAL_PATTERN = re.compile(r"^[+-]?(?:\d+(?:,\d+)?|,\d+)$")
_DATE_PATTERN = re.compile(r"^\d{8}$")

_DIRECTION_MAP: dict[str, str] = {
    "en.czynnapobrana": DIRECTION_IMPORTED,
    "en.czynnaoddana": DIRECTION_EXPORTED,
    "en.czynnazbilansowana": DIRECTION_BALANCED,
}


class CsvFormatError(ValueError):
    """Raised when a CSV file does not match the supported OSD export format."""

    def __init__(
        self,
        error_key: str,
        placeholders: dict[str, str] | None = None,
    ) -> None:
        """Initialize a translatable CSV format error."""
        self.error_key = error_key
        self.placeholders = placeholders or {}
        detail = ", ".join(f"{k}={v}" for k, v in self.placeholders.items())
        super().__init__(f"{error_key} ({detail})" if detail else error_key)


@dataclass(slots=True, frozen=True)
class ParsedCsvData:
    """Validated hourly energy series extracted for a single KodPP."""

    kod_pp: str
    imported_hours: dict[datetime, float]
    exported_hours: dict[datetime, float]
    balanced_hours: dict[datetime, float]
    date_from: date
    date_to: date
    days_count: int
    total_imported_kwh: float
    total_exported_kwh: float
    total_net_balanced_kwh: float


def read_csv_file_text(file_path: Path) -> str:
    """Read and decode a CSV file with strict size and encoding checks."""
    if not file_path.exists() or not file_path.is_file():
        raise CsvFormatError("file_not_found", {"file_path": str(file_path)})

    size = file_path.stat().st_size
    if size == 0:
        raise CsvFormatError("empty_csv_file", {"file_path": str(file_path)})
    if size > MAX_CSV_BYTES:
        raise CsvFormatError(
            "csv_file_too_large",
            {"max_mb": str(MAX_CSV_BYTES // (1024 * 1024))},
        )

    raw_bytes = file_path.read_bytes()
    if b"\x00" in raw_bytes:
        raise CsvFormatError(
            "invalid_csv_encoding",
            {"expected_header": EXPECTED_CSV_HEADER_EXAMPLE},
        )

    for encoding in ("utf-8-sig", "cp1250", "iso-8859-2"):
        try:
            return raw_bytes.decode(encoding)
        except UnicodeDecodeError:
            continue

    raise CsvFormatError(
        "invalid_csv_encoding",
        {"expected_header": EXPECTED_CSV_HEADER_EXAMPLE},
    )


def _normalize_direction(raw_direction: str, line_number: int) -> str:
    """Map raw Polish direction labels to internal direction keys."""
    compact = re.sub(r"\s+", "", raw_direction).lower()
    if mapped := _DIRECTION_MAP.get(compact):
        return mapped
    raise CsvFormatError(
        "unsupported_csv_direction",
        {
            "direction": raw_direction.strip(),
            "line": str(line_number),
        },
    )


def _parse_polish_decimal(
    raw_value: str,
    *,
    allow_empty_zero: bool,
    line_number: int,
    column_name: str,
) -> float:
    """Parse a comma-decimal number such as ',550', '1,450', or '-,060'."""
    cleaned = raw_value.strip()
    if not cleaned:
        if allow_empty_zero:
            return 0.0
        raise CsvFormatError(
            "invalid_csv_number",
            {
                "value": "<empty>",
                "column": column_name,
                "line": str(line_number),
            },
        )

    if not _DECIMAL_PATTERN.match(cleaned):
        raise CsvFormatError(
            "invalid_csv_number",
            {"value": cleaned, "column": column_name, "line": str(line_number)},
        )

    value = float(cleaned.replace(",", "."))
    if not math.isfinite(value):
        raise CsvFormatError(
            "invalid_csv_number",
            {"value": cleaned, "column": column_name, "line": str(line_number)},
        )
    return round(value, 6)


def _validate_header(raw_header_line: str) -> list[str]:
    """Validate the semicolon-separated header row."""
    columns = [col.strip() for col in raw_header_line.split(";")]
    if columns and columns[-1] == "":
        columns.pop()

    if len(columns) < 27 or columns[:3] != _BASE_COLUMNS:
        raise CsvFormatError(
            "invalid_csv_header",
            {"expected_header": EXPECTED_CSV_HEADER_EXAMPLE},
        )

    hour_columns = columns[3:]
    if hour_columns not in (_HOURS_24, _HOURS_25_H02A, _HOURS_25_H25):
        raise CsvFormatError(
            "invalid_csv_header",
            {"expected_header": EXPECTED_CSV_HEADER_EXAMPLE},
        )
    return hour_columns


def _map_day_hours_to_utc(
    reading_day: date,
    hour_columns: list[str],
    raw_cells: list[str],
    *,
    direction: str,
    raw_direction: str,
    line_number: int,
    local_tz: tzinfo,
) -> dict[datetime, float]:
    """Map one day's hourly columns to UTC top-of-hour timestamps."""
    start_local = datetime(
        reading_day.year, reading_day.month, reading_day.day, 0, 0, tzinfo=local_tz
    )
    next_day = reading_day + timedelta(days=1)
    end_local = datetime(
        next_day.year, next_day.month, next_day.day, 0, 0, tzinfo=local_tz
    )
    start_utc = start_local.astimezone(UTC)
    end_utc = end_local.astimezone(UTC)
    real_hours = round((end_utc - start_utc).total_seconds() / 3600)

    values: dict[str, float] = {}
    for col_name, raw_val in zip(hour_columns, raw_cells, strict=True):
        is_optional_dst_slot = (
            (real_hours == 23 and col_name in ("H02", "H02A", "H03", "H25"))
            or (real_hours == 24 and col_name in ("H02A", "H25"))
        )
        parsed_val = _parse_polish_decimal(
            raw_val,
            allow_empty_zero=is_optional_dst_slot,
            line_number=line_number,
            column_name=col_name,
        )
        if direction in (DIRECTION_IMPORTED, DIRECTION_EXPORTED) and parsed_val < 0:
            raise CsvFormatError(
                "negative_energy_value",
                {
                    "direction": raw_direction.strip(),
                    "date": reading_day.isoformat(),
                    "column": col_name,
                    "value": raw_val.strip(),
                },
            )
        values[col_name] = parsed_val

    mapped: dict[datetime, float] = {}
    if real_hours == 24:
        extra = values.get("H02A", 0.0) + values.get("H25", 0.0)
        for idx, col_name in enumerate(_HOURS_24):
            val = values[col_name]
            if idx == 1 and "H02A" in values:
                val = round(val + values["H02A"], 6)
            elif idx == 23 and "H25" in values:
                val = round(val + values["H25"], 6)
            mapped[start_utc + timedelta(hours=idx)] = val
        _ = extra
    elif real_hours == 23:
        # Spring DST transition: local 02:00-03:00 does not exist (23 UTC hours).
        # PGE leaves H02 empty (putting 01:00-02:00 CET in H03); other OSDs leave H03 empty.
        mapped[start_utc] = values["H01"]
        mapped[start_utc + timedelta(hours=1)] = round(
            values["H02"] + values["H03"] + values.get("H02A", 0.0), 6
        )
        for hour_num in range(4, 25):
            utc_offset = hour_num - 2
            val = values[f"H{hour_num:02d}"]
            if hour_num == 24 and "H25" in values:
                val = round(val + values["H25"], 6)
            mapped[start_utc + timedelta(hours=utc_offset)] = val
    elif real_hours == 25:
        # Autumn DST transition: local 02:00-03:00 repeats (25 UTC hours).
        if hour_columns == _HOURS_25_H02A:
            for idx, col_name in enumerate(_HOURS_25_H02A):
                mapped[start_utc + timedelta(hours=idx)] = values[col_name]
        elif hour_columns == _HOURS_25_H25:
            for idx, col_name in enumerate(_HOURS_25_H25):
                mapped[start_utc + timedelta(hours=idx)] = values[col_name]
        else:
            mapped[start_utc] = values["H01"]
            mapped[start_utc + timedelta(hours=1)] = values["H02"]
            mapped[start_utc + timedelta(hours=2)] = values["H03"]
            mapped[start_utc + timedelta(hours=3)] = 0.0
            for hour_num in range(4, 25):
                mapped[start_utc + timedelta(hours=hour_num)] = values[
                    f"H{hour_num:02d}"
                ]
    else:
        raise CsvFormatError(
            "invalid_csv_date",
            {"date": reading_day.isoformat(), "line": str(line_number)},
        )

    return mapped


def parse_osd_csv(
    csv_text: str,
    *,
    expected_kod_pp: str,
    local_tz: tzinfo,
) -> ParsedCsvData:
    """Parse and strictly validate a semicolon-separated OSD CSV string."""
    lines = [
        (idx, line.strip("\r"))
        for idx, line in enumerate(csv_text.splitlines(), start=1)
        if line.strip()
    ]
    if not lines:
        raise CsvFormatError("empty_csv_file")

    _, header_line = lines[0]
    hour_columns = _validate_header(header_line)
    expected_columns_count = 3 + len(hour_columns)

    if len(lines) < 2:
        raise CsvFormatError(
            "empty_csv_data",
            {"expected_kod_pp": expected_kod_pp},
        )

    seen_kod_pps: set[str] = set()
    matched_days: set[date] = set()
    imported_hours: dict[datetime, float] = {}
    exported_hours: dict[datetime, float] = {}
    balanced_hours: dict[datetime, float] = {}

    for line_number, raw_line in lines[1:]:
        cells = raw_line.split(";")
        if len(cells) == expected_columns_count + 1 and cells[-1].strip() == "":
            cells.pop()
        if len(cells) != expected_columns_count:
            raise CsvFormatError(
                "invalid_csv_row_length",
                {
                    "line": str(line_number),
                    "expected": str(expected_columns_count),
                    "actual": str(len(cells)),
                },
            )

        row_kod_pp = cells[0].strip()
        if not row_kod_pp:
            raise CsvFormatError("missing_kod_pp", {"line": str(line_number)})
        seen_kod_pps.add(row_kod_pp)
        if row_kod_pp != expected_kod_pp:
            continue

        raw_date = cells[1].strip()
        if not _DATE_PATTERN.match(raw_date):
            raise CsvFormatError(
                "invalid_csv_date",
                {"date": raw_date, "line": str(line_number)},
            )
        try:
            reading_day = datetime.strptime(raw_date, "%Y%m%d").date()
        except ValueError as err:
            raise CsvFormatError(
                "invalid_csv_date",
                {"date": raw_date, "line": str(line_number)},
            ) from err

        raw_direction = cells[2]
        direction = _normalize_direction(raw_direction, line_number)
        day_map = _map_day_hours_to_utc(
            reading_day,
            hour_columns,
            cells[3:],
            direction=direction,
            raw_direction=raw_direction,
            line_number=line_number,
            local_tz=local_tz,
        )
        matched_days.add(reading_day)

        if direction == DIRECTION_IMPORTED:
            imported_hours.update(day_map)
        elif direction == DIRECTION_EXPORTED:
            exported_hours.update(day_map)
        elif direction == DIRECTION_BALANCED:
            balanced_hours.update(day_map)

    if not matched_days:
        if seen_kod_pps:
            raise CsvFormatError(
                "kod_pp_mismatch",
                {
                    "expected_kod_pp": expected_kod_pp,
                    "found_kod_pp": ", ".join(sorted(seen_kod_pps)),
                },
            )
        raise CsvFormatError(
            "empty_csv_data",
            {"expected_kod_pp": expected_kod_pp},
        )

    if not imported_hours and not exported_hours:
        raise CsvFormatError(
            "missing_energy_directions",
            {"expected_kod_pp": expected_kod_pp},
        )

    if not balanced_hours:
        all_hours = sorted(set(imported_hours) | set(exported_hours))
        balanced_hours = {
            hour: round(
                imported_hours.get(hour, 0.0) - exported_hours.get(hour, 0.0), 6
            )
            for hour in all_hours
        }

    total_imported = round(sum(imported_hours.values()), 6)
    total_exported = round(sum(exported_hours.values()), 6)
    total_balanced = round(sum(balanced_hours.values()), 6)

    return ParsedCsvData(
        kod_pp=expected_kod_pp,
        imported_hours=imported_hours,
        exported_hours=exported_hours,
        balanced_hours=balanced_hours,
        date_from=min(matched_days),
        date_to=max(matched_days),
        days_count=len(matched_days),
        total_imported_kwh=total_imported,
        total_exported_kwh=total_exported,
        total_net_balanced_kwh=total_balanced,
    )
