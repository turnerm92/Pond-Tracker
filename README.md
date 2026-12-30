# Koi Pond Tracker — Antigravity Starter Pack

Zero-cloud local Python + NiceGUI + SQLite starter workspace for building a mobile-friendly koi pond tracker in Google Antigravity.

## What Is Included
- `AGENTS.md` and `.agents/rules/koi-pond-tracker.md` — Always-on workspace rules for Antigravity (UK metric units, SQLite WAL/FK safety, Emerson 1975 NH3 formula, mobile-first QA).
- `db/schema.sql` — Validated SQLite schema covering ponds, water chemistry, maintenance tasks/logs, koi roster, growth measurements, treatments, feeding logs, and `v_maintenance_due`.
- `app/config.py` — Central configuration for pond defaults, test-kit button increments, alert thresholds, and backup paths.
- `app/backup.py` & `app/components/backup_button.py` — Safe WAL-mode online backup using `sqlite3.Connection.backup()`, `PRAGMA integrity_check`, atomic write to your synced folder, rolling retention pruning, and a non-blocking NiceGUI button.
- `tests/test_backup.py` — Automated pytest verification for live WAL-mode backups and retention pruning.
- `KICKOFF_PROMPT.md` — Copy-and-paste `/plan` prompt for Google Antigravity.

## How to Use with Google Antigravity
1. Unzip `koi-pond-tracker-antigravity-starter.zip` to a local folder.
2. (Optional) Edit `app/config.py` to set your actual `DEFAULT_POND_VOLUME_LITRES`, `TEST_KIT_SCALES`, and `DEFAULT_BACKUP_DIR` (or set the `POND_BACKUP_DIR` environment variable).
3. Open the `koi-pond-tracker` folder in **Google Antigravity**.
4. Open `KICKOFF_PROMPT.md`, copy the prompt block, and paste it into a new Antigravity conversation.
5. Review and approve the Implementation Plan Antigravity generates, then let it build, run `pytest`, and verify the UI with `/browser`.

## Accessing from Your Phone on Home Wi-Fi
Once built, double-click **`start_pond_tracker.bat`** (or run `uv run python -m app.main`). Because NiceGUI binds to `0.0.0.0:8080`, allow port `8080` on your private home network firewall and bookmark `http://<your-pc-local-ip>:8080` on your phone's home screen.

## Migrating to Another PC
All personal data stays inside two folders (`data/pond.db`, `data/swatch_calibration.json`, and `media/koi/`):
1. Stop the app so SQLite flushes its WAL journal (or take a **Backup Now** snapshot).
2. Copy the `Pond-Tracker` folder to the new PC — **skip `.venv`**.
3. Ensure `uv` is installed on the new PC, then double-click **`start_pond_tracker.bat`** (it automatically runs `uv sync` on first run and starts the app).
4. When ready to replace the 60-day demo records with your own pond, open **Maintenance → Clear Demo Data** to start fresh with your real pond name and volume.
