from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
import shutil
import sqlite3
import tempfile

from app.config import BACKUP_DIR, BACKUP_RETENTION_COUNT, DB_PATH

SNAPSHOT_PREFIX = "pond_"
SNAPSHOT_SUFFIX = ".db"


@dataclass(frozen=True)
class BackupResult:
    path: Path
    size_kb: float
    created_at: datetime
    pruned_count: int


def create_snapshot(
    db_path: Path = DB_PATH,
    backup_dir: Path = BACKUP_DIR,
    retention: int = BACKUP_RETENTION_COUNT,
) -> BackupResult:
    """Safely snapshot a WAL-mode SQLite DB into a synced local folder."""
    if not db_path.exists():
        raise FileNotFoundError(f"Database not found: {db_path}")

    backup_dir.mkdir(parents=True, exist_ok=True)
    now = datetime.now()
    filename = f"{SNAPSHOT_PREFIX}{now:%Y%m%d_%H%M%S}{SNAPSHOT_SUFFIX}"
    final_path = backup_dir / filename

    # Stage outside the synced folder so cloud sync clients never lock SQLite
    with tempfile.TemporaryDirectory(prefix="pond_backup_") as tmp_dir:
        staged_path = Path(tmp_dir) / filename

        src = sqlite3.connect(db_path, timeout=10.0)
        dst = sqlite3.connect(staged_path)
        try:
            # Chunked copy yields briefly between batches so NiceGUI stays responsive
            src.backup(dst, pages=100, sleep=0.05)

            # Verify the snapshot is a clean, self-contained database
            check = dst.execute("PRAGMA integrity_check;").fetchone()
            if not check or check[0] != "ok":
                raise RuntimeError(f"Backup integrity check failed: {check}")
        finally:
            dst.close()
            src.close()

        # Copy staged file into the synced folder via an atomic replace
        temp_target = backup_dir / f".{filename}.part"
        try:
            shutil.copy2(staged_path, temp_target)
            temp_target.replace(final_path)
        except Exception:
            temp_target.unlink(missing_ok=True)
            raise

    pruned = prune_old_snapshots(backup_dir, retention)
    size_kb = round(final_path.stat().st_size / 1024, 1)
    return BackupResult(
        path=final_path,
        size_kb=size_kb,
        created_at=now,
        pruned_count=pruned,
    )


def prune_old_snapshots(backup_dir: Path, retention: int) -> int:
    """Delete oldest snapshots beyond the retention limit."""
    if retention < 1 or not backup_dir.exists():
        return 0

    snapshots = sorted(
        backup_dir.glob(f"{SNAPSHOT_PREFIX}*{SNAPSHOT_SUFFIX}"),
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )
    removed = 0
    for old_file in snapshots[retention:]:
        old_file.unlink(missing_ok=True)
        removed += 1
    return removed


def get_latest_snapshot(backup_dir: Path = BACKUP_DIR) -> Path | None:
    """Return the most recent snapshot path, or None if none exist."""
    if not backup_dir.exists():
        return None
    snapshots = sorted(
        backup_dir.glob(f"{SNAPSHOT_PREFIX}*{SNAPSHOT_SUFFIX}"),
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )
    return snapshots[0] if snapshots else None
