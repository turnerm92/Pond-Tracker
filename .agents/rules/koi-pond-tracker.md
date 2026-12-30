---
trigger: always_on
description: Core architecture, SQLite safety, UK metric units, and mobile-first UI rules for the Koi Pond Tracker.
---

# Koi Pond Tracker — Workspace Rules

- **Stack:** Python 3.12+, `uv` for environment management, standard-library `sqlite3`, NiceGUI (3.x/4.x, Tailwind + Quasar), Plotly, and `pytest`. Zero cloud services, external databases, or external auth.
- **Units:** Metric/UK defaults everywhere — °C, litres, cm, mg/L (ppm), dKH, dGH, ml/g.
- **Database Safety:** Always enable `PRAGMA foreign_keys = ON` and `PRAGMA journal_mode = WAL` on every connection. Use parameterised queries exclusively; never interpolate user input into SQL.
- **Chemistry Math:** Compute un-ionized toxic ammonia (NH3) using Emerson et al. (1975):
  - `pKa = 0.09018 + 2729.92 / (temp_c + 273.15)`
  - `fraction = 1 / (1 + 10 ** (pKa - ph))`
  - `nh3_toxic_mg_l = tan_mg_l * fraction`
- **Backups:** Always use `app/backup.py` (`sqlite3.Connection.backup()` with `PRAGMA integrity_check`) instead of raw file copies so WAL-mode snapshots remain consistent.
- **Mobile-First UI:** Every primary pondside action (logging a water test, checking alerts, tapping "Log Done", triggering a backup) must work cleanly at a `390x844` phone viewport with `>=44px` tap targets and zero horizontal page scrolling.
- **Verification:** Run `pytest` after backend changes and visually verify UI changes with `/browser` at both `390x844` (mobile) and `1280x800` (desktop).
