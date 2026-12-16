# Grid Energy Meter

[![Open your Home Assistant instance and open the Grid Energy Meter repository in the Marketplace.](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=Santanachia&repository=home-assistant-grid-energy-meter&category=integration)
[![HACS validation](https://github.com/Santanachia/home-assistant-grid-energy-meter/actions/workflows/validate.yaml/badge.svg)](https://github.com/Santanachia/home-assistant-grid-energy-meter/actions/workflows/validate.yaml)
[![Hassfest validation](https://github.com/Santanachia/home-assistant-grid-energy-meter/actions/workflows/hassfest.yaml/badge.svg)](https://github.com/Santanachia/home-assistant-grid-energy-meter/actions/workflows/hassfest.yaml)

Grid Energy Meter is a custom Home Assistant integration for Polish electricity
metering points (`KodPP`). It imports hourly OSD/PGE CSV exports and accepts
manual cumulative meter readings, then publishes the data as accurate
Recorder statistics for the Energy Dashboard.

## Features

- Manage multiple `KodPP` metering points under one utility service.
- Import semicolon-separated OSD/PGE hourly CSV exports directly from the
  browser.
- Record cumulative imported and exported meter readings manually.
- Prefer CSV data over manual readings in overlapping periods.
- Rebuild imported, exported, and net-balanced hourly statistics safely after
  overlapping imports.
- Expose diagnostic entities for the latest reading and CSV import.
- Configure meter names, add metering points, and remove unused points from the
  integration options flow.

## Supported CSV format

The integration accepts OSD/PGE hourly exports with:

- a `KodPP` column;
- `YYYYMMDD` values in `DataOdczytu`;
- semicolon-separated columns from `H01` through `H24`, with optional `H02A`
  or `H25` on the autumn daylight-saving transition;
- comma decimal separators, for example `,550` or `1,450`;
- the directions `En.Czynna pobrana`, `En.Czynna oddana`, and optionally
  `En. Czynna zbilansowana`.

## Installation

### Marketplace or HACS

1. Use the badge above to open the repository in Home Assistant Marketplace,
   or add `Santanachia/home-assistant-grid-energy-meter` as a custom HACS
   integration repository.
2. Download the latest released version.
3. Restart Home Assistant.
4. Open **Settings > Devices & services > Add integration** and search for
   **Grid Energy Meter**.

### Manual

1. Copy `custom_components/grid_energy_meter` into your Home Assistant
   `/config/custom_components/` directory.
2. Restart Home Assistant.
3. Add the integration from **Settings > Devices & services**.

## Setup

1. Enter a utility service name, for example `Licznik PGE`.
2. Enter the first metering point code (`KodPP`).
3. Optionally provide a display name for the metering point.
4. After setup, open **Configure** on the Grid Energy Meter service to import a
   CSV file, record a manual reading, or manage additional metering points.

## Energy Dashboard

1. Open **Settings > Dashboards > Energy**.
2. Under **Electricity grid**, select **Add consumption** and choose the
   metering point's **Imported energy** sensor.
3. Select **Add return** and choose the metering point's **Exported energy**
   sensor.

## Actions

### `grid_energy_meter.record_reading`

Records a cumulative imported and/or exported meter reading for a selected
`KodPP` device. Later CSV imports automatically take priority for covered
hours.

### `grid_energy_meter.import_csv`

Imports an OSD/PGE CSV from a browser upload, a path inside `/config`, or raw
CSV text. Exactly one input source must be provided.

## Privacy and data storage

The integration is local. It does not contact PGE or OSD, does not require
cloud credentials, and does not send meter data outside Home Assistant.
Imported data is stored in Home Assistant's storage and Recorder database.

## Troubleshooting

- Confirm that the CSV is the semicolon-separated OSD/PGE format documented
  above.
- Confirm that the selected `KodPP` occurs in the CSV.
- Use **Settings > System > Logs** for validation errors.
- File an issue with the Home Assistant version, integration version, and
  redacted diagnostics for import or statistics problems.

## Support

Report defects and request features in the
[issue tracker](https://github.com/Santanachia/home-assistant-grid-energy-meter/issues).
