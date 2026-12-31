from __future__ import annotations

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
MEDIA_KOI_DIR = BASE_DIR / "media" / "koi"
SCHEMA_PATH = BASE_DIR / "db" / "schema.sql"
DB_PATH = Path(os.getenv("POND_DB_PATH", str(DATA_DIR / "pond.db")))

# Local server settings (0.0.0.0 enables phone access over home Wi-Fi)
APP_HOST = os.getenv("POND_APP_HOST", "0.0.0.0")
APP_PORT = int(os.getenv("POND_APP_PORT", "8080"))

# Synced backup destination (OneDrive, Google Drive, Dropbox, or local NAS)
DEFAULT_BACKUP_DIR = Path.home() / "OneDrive" / "Backups" / "KoiPondTracker"
BACKUP_DIR = Path(os.getenv("POND_BACKUP_DIR", str(DEFAULT_BACKUP_DIR)))
BACKUP_RETENTION_COUNT = int(os.getenv("POND_BACKUP_RETENTION", "14"))

# Default pond configuration used by seed_demo.py (adjust to your own pond)
DEFAULT_POND_NAME = "Main Koi Pond"
DEFAULT_POND_VOLUME_LITRES = 10000
DEFAULT_TEST_KIT = "JBL PROAQUATEST"

# Discrete JBL PROAQUATEST colour-chart increments for pondside tap-to-select UI
# (0.0 represents the lowest "<0.05" / "<0.01" / "<0.5" / "<0.1" / "<0.2" undetectable comparator swatch)
TEST_KIT_SCALES: dict[str, list[float]] = {
    "tan_mg_l": [0.0, 0.1, 0.2, 0.4, 0.6, 1.0, 1.5, 3.0, 5.0],
    "nitrite_mg_l": [0.0, 0.025, 0.05, 0.1, 0.2, 0.4, 0.6, 0.8, 1.0],
    "nitrate_mg_l": [0.0, 1.0, 5.0, 10.0, 20.0, 40.0, 80.0, 120.0, 240.0],
    "phosphate_mg_l": [0.0, 0.25, 0.5, 1.0, 1.5, 2.0, 3.0, 5.0, 10.0],
    "do_mg_l": [0.0, 1.0, 2.0, 4.0, 6.0, 8.0, 10.0],
    "ph": [7.4, 7.6, 7.8, 8.0, 8.2, 8.4, 8.6, 8.8, 9.0],
    "kh_dkh": [
        1.0,
        2.0,
        3.0,
        4.0,
        5.0,
        6.0,
        7.0,
        8.0,
        9.0,
        10.0,
        11.0,
        12.0,
        13.0,
        14.0,
        15.0,
    ],
}

# Water-chemistry alert thresholds (metric / UK koi-keeping defaults)
NH3_SAFE_MAX = 0.02
NH3_CAUTION_MAX = 0.05
NH3_DANGER_MAX = 0.20
KH_MIN_SAFE = 4.0
NITRITE_ALERT_MIN = 0.25
PHOSPHATE_CAUTION_MIN = 0.5
PHOSPHATE_ALERT_MIN = 1.0
DO_MIN_SAFE = 6.0
DO_CRITICAL_MAX = 4.0
PH_DAILY_SWING_ALERT = 0.4
