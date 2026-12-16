# Grid Energy Meter

Custom Home Assistant integration for tracking electricity metering points
(`KodPP`) using both manual meter readings and hourly OSD/PGE CSV exports.

## Features

- Configure a utility service name (for example, `Licznik PGE`) and its first
  metering point code (`KodPP`, for example `590543570400032537`).
- Flat 2-level hierarchy: `Licznik PGE` -> `Licznik PGE (590543570400032537)`.
- Open the gear icon (**Configure**) on the service entry in
  **Settings > Devices & services > Grid Energy Meter** to:
  - **Import OSD/PGE CSV file** directly from your computer via browser upload,
  - **Record manual meter reading** with timestamp,
  - **Add metering point (KodPP)** to manage multiple `KodPP` devices under one
    service,
  - **Edit or remove metering point (KodPP)**.
- Each `KodPP` creates one Home Assistant device with:
  - **Imported energy** (`kWh`)
  - **Exported energy** (`kWh`)
  - **Net balanced energy** (`kWh`, with net-export hour count and CSV coverage)
  - **Latest reading timestamp** (diagnostic)
  - **Last CSV import** (diagnostic, with imported date range and overlap summary)
- Writes accurate hourly long-term statistics directly onto the device's
  `sensor.*` entities (`Imported energy`, `Exported energy`, and
  `Net balanced energy` with `state_class: total`) while purging wall-clock
  `states` jump rows so History, Statistics Graph, and Energy Dashboard charts
  display the exact hourly distribution from the CSV files.

## Energy Dashboard setup

1. Open **Settings > Dashboards > Energy**.
2. Under **Electricity grid**:
   - Select **Add consumption** and choose `<Point name> Imported energy`
     (`sensor.<point>_imported_energy`).
   - Select **Add return** and choose `<Point name> Exported energy`
     (`sensor.<point>_exported_energy`).

## Actions

### `grid_energy_meter.record_reading`

Record a manual cumulative meter reading (`imported_energy` and/or
`exported_energy` in `kWh`) together with `reading_time` for a selected `KodPP`
device.

- The first manual reading establishes the zero-delta baseline odometer value
  (so entering `12964.5 kWh` does not create a fake `+12964.5 kWh` jump).
- Subsequent manual readings record the energy difference between readings.
- If a CSV export covering that period is imported later, the CSV hourly values
  automatically take priority over the manual reading in all covered hours.

### `grid_energy_meter.import_csv`

Import hourly energy profiles for a selected `KodPP` device from a browser file
upload (`uploaded_file_id`), `file_path` (inside `/config`, for example
`/config/www/export.csv`), or pasted `csv_content`.

> **Supported CSV format only:**
> Semicolon-separated (`;`) OSD/PGE hourly export with header:
> `KodPP;DataOdczytu;Kierunek;H01;H02;...;H24` (plus optional `H02A`/`H25` on
> 25-hour autumn DST transition days), `YYYYMMDD` dates, comma decimal separator
> (for example `,550`, `1,450`, `-,060`), and `Kierunek` values
> `En.Czynna pobrana`, `En.Czynna oddana`, and optional
> `En. Czynna zbilansowana`. Any other file format or mismatched `KodPP` is
> rejected with a validation error.

- **Overlapping imports:** Overlapping hours from multiple CSV files overwrite
  previously imported values for those hours without duplicating energy.
- **CSV priority:** Imported CSV hours supersede manual readings within covered
  time ranges while preserving manual readings outside CSV coverage.
