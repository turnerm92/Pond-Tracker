# Google Antigravity Kickoff Prompt

Open the `koi-pond-tracker/` folder in Google Antigravity, start a new conversation, and paste the prompt below.

---

```text
/plan
Build the local-only Python + NiceGUI + SQLite Koi Pond Tracker in this workspace, strictly following `AGENTS.md`, `.agents/rules/koi-pond-tracker.md`, and the starter files already present (`pyproject.toml`, `db/schema.sql`, `app/config.py`, `app/backup.py`, `app/components/backup_button.py`, and `tests/test_backup.py`).

Do not overwrite the existing backup module or schema constraints—integrate and build around them.

### 1. Environment, Database Layer & Demo Data
- Sync the environment with `uv sync` using `pyproject.toml`.
- Build `app/db.py` to auto-initialize `data/pond.db` from `db/schema.sql` on startup, always enabling `PRAGMA foreign_keys = ON` and `PRAGMA journal_mode = WAL`, with clean repository functions using parameterised queries only.
- Build `db/seed_demo.py` to populate a realistic 60-day history (idempotent so re-running does not duplicate records):
  - Main pond (10,000 L, default) and Quarantine vat (1,000 L).
  - 20 water tests including one intentional mild TAN bump and one KH dip below 4 dKH so alerts and chart zones visibly trigger.
  - 6 koi with sample measurements and 2 treatments.
  - Recurring maintenance tasks (weekly 10% water change, filter backwash, annual UV-C bulb change, reagent expiry check) and several completed maintenance logs so Plotly event markers render.

### 2. Water Chemistry Engine (`app/chemistry.py`)
- Implement Emerson et al. (1975) un-ionized toxic ammonia calculation (`nh3_toxic_mg_l`) from `tan_mg_l`, `ph`, and `temp_c`, returning risk tiers:
  - Safe: `< 0.02 mg/L`
  - Caution: `0.02 – 0.05 mg/L`
  - Danger: `0.05 – 0.20 mg/L`
  - Lethal: `>= 0.20 mg/L`
- Implement alert evaluation:
  - `kh_dkh < 4.0` (pH crash risk)
  - `nitrite_mg_l >= 0.25`
  - Same-day AM vs PM pH swing `>= 0.4`
- Implement temperature-driven seasonal feeding guidance based on latest `temp_c`:
  - `< 8°C`: Winter Dormancy — do not feed
  - `8–13.9°C`: Wheatgerm / low-protein mode (light feeds)
  - `14–24°C`: Staple / growth mode
  - `> 24°C`: High-temp caution — check dissolved oxygen & increase aeration
- Implement a treatment dosage calculator using `ponds.volume_litres` and `dosage_per_1000l`.

### 3. Charts & Mobile-First NiceGUI Pages (`app/charts.py`, `app/main.py`, `app/pages/`)
- Bind NiceGUI to `APP_HOST` (`0.0.0.0`) and `APP_PORT` (`8080`) from `app/config.py`, serving `media/koi/` locally for koi thumbnails.
- Shared Layout: Slate/teal pond aesthetic, pond selector dropdown in the header, fixed bottom navigation bar on mobile (`< md`), and left navigation drawer on desktop.
- **Dashboard (`/`):** Latest Temp, pH, KH, Toxic NH3, and Nitrite KPI cards with traffic-light badges; seasonal feeding banner; active alerts banner; and top 3 upcoming/overdue maintenance chores with one-tap "Log Done".
- **Quick Water Test (`/test`):** Designed for damp hands pondside using `TEST_KIT_SCALES` from `app/config.py` as large (`>=44px`) tap-to-select colour-matched pill buttons plus a manual numeric override toggle, time-of-day toggle (`AM`/`PM`/`OTHER`), and a live calculated Toxic NH3 risk badge before saving.
- **Trends (`/trends`):** Interactive `ui.plotly` charts with date-range selector (`30d` / `90d` / `1y` / `All`), parameter selector, shaded ideal/warning background zones, vertical dashed event markers for water changes and filter cleans, and CSV export.
- **Maintenance (`/maintenance`):** Recurring task list with overdue indicators, one-tap "Log Done" (inserts into `maintenance_logs` and advances `next_due_at`), quick Water Change logger (% replaced + auto-calculated litres), task creator, and mount `render_backup_control()` from `app/components/backup_button.py` at the bottom.
- **Koi Roster (`/koi`):** Responsive fish card grid with photo thumbnails, detail dialog/drawer with a Plotly growth curve (`length_cm` over time), local photo upload saved to `media/koi/`, and treatment log with live dosage calculation.

### 4. Tests & Built-In Browser Verification
- Write `tests/test_chemistry.py` (including Emerson 1975 reference points, e.g., pH 8.0 at 25°C -> ~5.38% un-ionized fraction) and `tests/test_db.py` (schema constraints, `v_maintenance_due`, cascading deletes).
- Run `uv run pytest` and confirm all tests (including existing `tests/test_backup.py`) pass.
- Seed demo data (`uv run python db/seed_demo.py`), launch the app locally, and use `/browser` to verify:
  1. Load `http://localhost:8080` at both `390x844` (mobile) and `1280x800` (desktop) with zero console errors and zero horizontal overflow.
  2. Navigate across `/`, `/test`, `/trends`, `/maintenance`, and `/koi`.
  3. On `/test`, submit a new water reading using the tap buttons, confirm the live NH3 preview updates, and verify persistence on `/`.
  4. On `/trends`, verify Plotly charts and maintenance event markers render cleanly.
  5. On `/maintenance`, click "Backup Now" (with `POND_BACKUP_DIR` pointed to a temporary test folder during QA) and confirm the positive toast notification and updated timestamp.
  6. Provide screenshots and a concise walkthrough summary.
```
