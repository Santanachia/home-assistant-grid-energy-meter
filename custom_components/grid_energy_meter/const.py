"""Constants for the Grid Energy Meter integration."""

from __future__ import annotations

import re
from typing import Final

DOMAIN: Final = "grid_energy_meter"
STORAGE_VERSION: Final = 1

SUBENTRY_TYPE_METERING_POINT: Final = "metering_point"

CONF_SERVICE_NAME: Final = "service_name"
CONF_KOD_PP: Final = "kod_pp"
CONF_POINT_NAME: Final = "point_name"
CONF_METERING_POINTS: Final = "metering_points"
CONF_REMOVE_POINT: Final = "remove_point"

SERVICE_RECORD_READING: Final = "record_reading"
SERVICE_IMPORT_CSV: Final = "import_csv"

ATTR_DEVICE_ID: Final = "device_id"
ATTR_READING_TIME: Final = "reading_time"
ATTR_IMPORTED_ENERGY: Final = "imported_energy"
ATTR_EXPORTED_ENERGY: Final = "exported_energy"
ATTR_UPLOADED_FILE_ID: Final = "uploaded_file_id"
ATTR_FILE_PATH: Final = "file_path"
ATTR_CSV_CONTENT: Final = "csv_content"

DIRECTION_IMPORTED: Final = "imported"
DIRECTION_EXPORTED: Final = "exported"
DIRECTION_BALANCED: Final = "balanced"

MAX_CSV_BYTES: Final = 25 * 1024 * 1024

KOD_PP_PATTERN: Final = re.compile(r"^[A-Za-z0-9_-]{3,64}$")

EXPECTED_CSV_HEADER_EXAMPLE: Final = (
    "KodPP;DataOdczytu;Kierunek;H01;H02;H03;H04;H05;H06;H07;H08;H09;H10;H11;H12;"
    "H13;H14;H15;H16;H17;H18;H19;H20;H21;H22;H23;H24"
)
