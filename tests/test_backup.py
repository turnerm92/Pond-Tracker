from __future__ import annotations

import sqlite3
import time
from pathlib import Path

from app.backup import create_snapshot, get_latest_snapshot


def test_wal_snapshot_and_retention(tmp_path: Path) -> None:
    db_path = tmp_path / "pond.db"
    backup_dir = tmp_path / "synced_backups"

    # Open a live WAL connection to simulate the running NiceGUI app
    live_conn = sqlite3.connect(db_path)
    live_conn.execute("PRAGMA journal_mode = WAL;")
    live_conn.execute("CREATE TABLE ponds (id INTEGER PRIMARY KEY, name TEXT);")
    live_conn.execute("INSERT INTO ponds (name) VALUES ('Main Koi Pond');")
    live_conn.commit()

    try:
        # Take 3 snapshots with retention=2
        for _ in range(3):
            result = create_snapshot(db_path=db_path, backup_dir=backup_dir, retention=2)
            assert result.path.exists()
            time.sleep(1.05)

        snapshots = list(backup_dir.glob("pond_*.db"))
        assert len(snapshots) == 2

        latest = get_latest_snapshot(backup_dir)
        assert latest is not None

        # Verify snapshot integrity and committed data independently
        verify_conn = sqlite3.connect(latest)
        try:
            assert verify_conn.execute("PRAGMA integrity_check;").fetchone()[0] == "ok"
            row = verify_conn.execute("SELECT name FROM ponds;").fetchone()
            assert row == ("Main Koi Pond",)
        finally:
            verify_conn.close()
    finally:
        live_conn.close()
