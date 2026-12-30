# Koi Pond Tracker

A **local-only, mobile-first** web application for tracking koi pond water chemistry, maintenance schedules, koi growth, health treatments, and verified SQLite backups — built with **Python 3.12+**, **NiceGUI**, **Plotly**, and **SQLite** with zero cloud accounts or external databases.

Uses **metric / UK koi-keeping defaults** throughout (`°C`, litres, `cm`, `mg/L`, `dKH`, `dGH`, `ml`/`g`).

---

## Features

- **Dashboard (`/`):**
  - Traffic-light KPI cards for latest **Temperature**, **pH**, **KH**, **Un-Ionized Toxic NH3**, and **Nitrite**.
  - Active safety alert banners (Toxic NH3, low KH pH-crash risk, elevated nitrite, same-day AM vs PM pH swing).
  - Temperature-driven **Seasonal Feeding Guidance** banner.
  - Top 3 upcoming/overdue maintenance chores with one-tap **Log Done**.
- **Pondside Quick Water Test (`/test`):**
  - Designed for damp hands with `>= 44px` tap-to-select colour-matched pills tailored to **JBL PROAQUATEST** charts (`NH4`, `pH 7.4–9.0` & `3.0–10.0` toggle, `KH` drop-count, `NO2`, `NO3`).
  - **Built-in Colour Chart Calibrator:** Match your physical laminated JBL cards using either a **daylight photo eyedropper** (5×5 pixel average) or direct colour pickers, persisted locally to `data/swatch_calibration.json`.
  - `AM` / `PM` / `OTHER` time-of-day tagging, manual numeric override (plus optional `GH`, `Salt %`, `TDS`, `DO`), and a **live Emerson (1975) Toxic NH3 risk badge** before saving.
- **Water Quality Trends (`/trends`):**
  - Interactive Plotly charts with `30d` / `90d` / `1y` / `All` ranges, parameter selector, shaded ideal & warning background bands, vertical dashed markers for water changes and filter cleans, summary stats, and one-tap **CSV export**.
- **Maintenance & Safe Backups (`/maintenance`):**
  - Recurring task list with overdue badges, one-tap **Log Done** (logs history and advances `next_due_at`), and an **Edit** dialog with calendar picker to customise starting due dates and intervals.
  - **Quick Water Change Logger** (`%` presets auto-calculating exact litres from your pond volume).
  - **Online WAL SQLite Backups (`Backup Now`):** Uses `sqlite3.Connection.backup()`, verifies snapshots with `PRAGMA integrity_check`, writes atomically to your synced backup folder (e.g., OneDrive/NAS), and prunes old snapshots by retention count.
  - **Start Fresh / Clear Demo Data:** Clears sample data and creates your real starting pond while keeping your calibrated JBL colours.
- **Koi Roster & Health (`/koi`):**
  - Responsive koi card grid with local thumbnails served from `media/koi/`.
  - Per-koi detail dialog with a Plotly growth curve (`length_cm` over time), measurement logging, and local photo uploads saved to `media/koi/`.
  - Health & treatment logger with a **live dosage calculator** (`volume_litres / 1000 * dosage_per_1000l`).
- **Pond Settings (`⚙` in Header) & Guide (`/help`):**
  - Edit pond name, volume (litres), surface area, depth, and filter system — or add extra ponds / quarantine vats — directly in the browser.
  - Built-in pondside reference guide (`/help`) covering chemistry targets, seasonal feeding brackets, and emergency action playbooks.

---

## Water Chemistry Rules

### Un-Ionized Toxic Ammonia (NH3) — Emerson et al. (1975)
Calculated automatically from Total Ammonia (`TAN`), `pH`, and water temperature (`temp_c`):

```text
pKa = 0.09018 + 2729.92 / (temp_c + 273.15)
fraction = 1 / (1 + 10 ** (pKa - ph))
nh3_toxic_mg_l = tan_mg_l * fraction
```

| Risk Tier | Toxic NH3 (`mg/L`) |
| --- | --- |
| **Safe** | `< 0.02` |
| **Caution** | `0.02 – 0.05` |
| **Danger** | `0.05 – 0.20` |
| **Lethal** | `>= 0.20` |

### Additional Safety Alerts
- **Low KH (pH Crash Risk):** `kh_dkh < 4.0 dKH`
- **Elevated Nitrite:** `nitrite_mg_l >= 0.25 mg/L`
- **Diurnal pH Swing:** Same-day AM vs PM pH difference `>= 0.4`

### Seasonal Feeding Brackets
- **`< 8°C`:** Winter Dormancy — do not feed
- **`8 – 13.9°C`:** Wheatgerm / low-protein mode (light feeds)
- **`14 – 24°C`:** Staple / growth mode
- **`> 24°C`:** High-temp caution — check dissolved oxygen & increase aeration

---

## Quick Start

### Prerequisites
- Python `3.12+`
- [`uv`](https://docs.astral.sh/uv/) package manager (on Windows PowerShell: `powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"`)

### Run on Windows (One-Click)
Double-click **`start_pond_tracker.bat`** — it automatically runs `uv sync` on first launch and starts the local server on `http://localhost:8080`.

### Run from the Terminal
```powershell
# 1. Install dependencies
uv sync

# 2. (Optional) Seed a realistic 60-day demo dataset (idempotent)
uv run python db/seed_demo.py

# 3. Start the web app
uv run python -m app.main
```

Open **`http://localhost:8080`** on your PC.

### Phone Access on Home Wi-Fi
Because NiceGUI binds to `0.0.0.0:8080`, allow port `8080` on your **Private** home network firewall, then open `http://<your-pc-local-ip>:8080` on your phone and add it to your Home Screen for one-tap pondside logging.

---

## Configuration (Optional Environment Variables)

Defaults live in `app/config.py` and can be overridden with environment variables:

| Variable | Default | Purpose |
| --- | --- | --- |
| `POND_DB_PATH` | `data/pond.db` | SQLite database file path |
| `POND_APP_HOST` | `0.0.0.0` | Server bind address |
| `POND_APP_PORT` | `8080` | Server port |
| `POND_BACKUP_DIR` | `~/OneDrive/Backups/KoiPondTracker` | Synced local backup folder |
| `POND_BACKUP_RETENTION` | `14` | Number of rolling snapshots retained |
| `POND_STORAGE_SECRET` | Local default | NiceGUI user-storage cookie secret |

---

## Project Structure

```text
Pond-Tracker/
├── app/
│   ├── main.py                  # NiceGUI entry point & /media/koi static mount
│   ├── config.py                # Defaults, JBL scales, thresholds, env vars
│   ├── db.py                    # SQLite WAL/FK layer & parameterised queries
│   ├── chemistry.py             # Emerson 1975 NH3, alerts, feeding, dosage math
│   ├── calibration.py           # Local JBL colour swatch calibration & auto-contrast
│   ├── charts.py                # Plotly trend & koi growth chart builders
│   ├── backup.py                # Safe WAL online snapshots & integrity checks
│   ├── components/
│   │   ├── layout.py            # Shared shell, pond selector, Pond Settings dialog
│   │   ├── backup_button.py     # Non-blocking Backup Now control
│   │   └── calibrate_dialog.py  # Daylight photo eyedropper & swatch calibrator
│   └── pages/
│       ├── dashboard.py         # /
│       ├── water_test.py        # /test
│       ├── trends.py            # /trends
│       ├── maintenance.py       # /maintenance
│       ├── koi.py               # /koi
│       └── help.py              # /help
├── db/
│   ├── schema.sql               # SQLite tables, CHECK constraints, v_maintenance_due
│   └── seed_demo.py             # Idempotent 60-day demo data seeder
├── data/                        # Local pond.db (gitignored) & swatch_calibration.json
├── media/koi/                   # Local koi photos (gitignored)
├── tests/                       # pytest suite (backup, calibration, chemistry, db)
├── start_pond_tracker.bat       # One-click Windows launcher
└── pyproject.toml               # Python dependencies & pytest config
```

---

## Migrating to Another PC

All personal data stays inside `data/pond.db`, `data/swatch_calibration.json`, and `media/koi/`:

1. Stop the running app so SQLite flushes its WAL journal (or use a verified `.db` file from **Backup Now**).
2. Clone this repo (or copy the folder without `.venv`) onto the new PC.
3. Copy `data/pond.db`, `data/swatch_calibration.json` (if customised locally), and `media/koi/` into the new folder.
4. Double-click **`start_pond_tracker.bat`** (or run `uv sync && uv run python -m app.main`).

---

## Running Tests

```powershell
uv run pytest -v
```
