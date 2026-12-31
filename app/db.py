from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime, timedelta
from pathlib import Path
import sqlite3
from typing import Any, Iterator

from app.chemistry import calculate_nh3
from app.config import DB_PATH, DEFAULT_TEST_KIT, SCHEMA_PATH


def _resolve_db_path(db_path: Path | None) -> Path:
    return Path(db_path) if db_path is not None else DB_PATH


def get_connection(db_path: Path | None = None) -> sqlite3.Connection:
    """Open a SQLite connection with foreign_keys=ON and journal_mode=WAL."""
    path = _resolve_db_path(db_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path, timeout=10.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.execute("PRAGMA journal_mode = WAL;")
    return conn


@contextmanager
def db_session(db_path: Path | None = None) -> Iterator[sqlite3.Connection]:
    """Transactional SQLite session context manager."""
    conn = get_connection(db_path)
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def _ensure_migrations(conn: sqlite3.Connection) -> None:
    """Apply idempotent schema migrations for existing SQLite databases."""
    columns = {
        row["name"]
        for row in conn.execute("PRAGMA table_info(water_tests)").fetchall()
    }
    if "phosphate_mg_l" not in columns:
        conn.execute(
            """
            ALTER TABLE water_tests
            ADD COLUMN phosphate_mg_l REAL CHECK (phosphate_mg_l IS NULL OR phosphate_mg_l >= 0)
            """
        )


def init_db(db_path: Path | None = None) -> Path:
    """Initialize SQLite schema from db/schema.sql if not already present."""
    path = _resolve_db_path(db_path)
    schema_sql = SCHEMA_PATH.read_text(encoding="utf-8")
    conn = get_connection(path)
    try:
        conn.executescript(schema_sql)
        _ensure_migrations(conn)
        conn.execute("PRAGMA foreign_keys = ON;")
        conn.execute("PRAGMA journal_mode = WAL;")
        conn.commit()
    finally:
        conn.close()
    return path


def _rows_to_dicts(rows: list[sqlite3.Row]) -> list[dict[str, Any]]:
    return [dict(r) for r in rows]


# ---------------------------------------------------------------------------
# Ponds
# ---------------------------------------------------------------------------

def list_ponds(db_path: Path | None = None) -> list[dict[str, Any]]:
    with db_session(db_path) as conn:
        rows = conn.execute(
            """
            SELECT * FROM ponds
            ORDER BY is_default DESC, id ASC
            """
        ).fetchall()
    return _rows_to_dicts(rows)


def get_pond(pond_id: int, db_path: Path | None = None) -> dict[str, Any] | None:
    with db_session(db_path) as conn:
        row = conn.execute("SELECT * FROM ponds WHERE id = ?", (pond_id,)).fetchone()
    return dict(row) if row else None


def get_pond_by_name(name: str, db_path: Path | None = None) -> dict[str, Any] | None:
    with db_session(db_path) as conn:
        row = conn.execute("SELECT * FROM ponds WHERE name = ?", (name,)).fetchone()
    return dict(row) if row else None


def get_default_pond(db_path: Path | None = None) -> dict[str, Any] | None:
    with db_session(db_path) as conn:
        row = conn.execute(
            "SELECT * FROM ponds ORDER BY is_default DESC, id ASC LIMIT 1"
        ).fetchone()
    return dict(row) if row else None


def create_pond(
    name: str,
    volume_litres: int,
    surface_area_m2: float | None = None,
    max_depth_m: float | None = None,
    filter_system: str | None = None,
    is_default: bool = False,
    notes: str | None = None,
    db_path: Path | None = None,
) -> int:
    with db_session(db_path) as conn:
        if is_default:
            conn.execute("UPDATE ponds SET is_default = 0 WHERE is_default = 1")
        cur = conn.execute(
            """
            INSERT INTO ponds (
                name, volume_litres, surface_area_m2, max_depth_m,
                filter_system, is_default, notes
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                name,
                volume_litres,
                surface_area_m2,
                max_depth_m,
                filter_system,
                1 if is_default else 0,
                notes,
            ),
        )
        return int(cur.lastrowid)


def update_pond(
    pond_id: int,
    *,
    name: str,
    volume_litres: int,
    surface_area_m2: float | None = None,
    max_depth_m: float | None = None,
    filter_system: str | None = None,
    is_default: bool = False,
    notes: str | None = None,
    db_path: Path | None = None,
) -> None:
    with db_session(db_path) as conn:
        if is_default:
            conn.execute(
                "UPDATE ponds SET is_default = 0 WHERE is_default = 1 AND id != ?",
                (pond_id,),
            )
        conn.execute(
            """
            UPDATE ponds
            SET name = ?,
                volume_litres = ?,
                surface_area_m2 = ?,
                max_depth_m = ?,
                filter_system = ?,
                is_default = ?,
                notes = ?
            WHERE id = ?
            """,
            (
                name,
                volume_litres,
                surface_area_m2,
                max_depth_m,
                filter_system,
                1 if is_default else 0,
                notes,
                pond_id,
            ),
        )


def delete_pond(pond_id: int, db_path: Path | None = None) -> None:
    with db_session(db_path) as conn:
        conn.execute("DELETE FROM ponds WHERE id = ?", (pond_id,))


# ---------------------------------------------------------------------------
# Water Tests
# ---------------------------------------------------------------------------

def add_water_test(
    pond_id: int,
    *,
    tested_at: str | None = None,
    time_of_day: str = "OTHER",
    temp_c: float | None = None,
    ph: float | None = None,
    kh_dkh: float | None = None,
    gh_dgh: float | None = None,
    tan_mg_l: float | None = None,
    nh3_toxic_mg_l: float | None = None,
    nitrite_mg_l: float | None = None,
    nitrate_mg_l: float | None = None,
    phosphate_mg_l: float | None = None,
    salt_pct: float | None = None,
    tds_ppm: float | None = None,
    do_mg_l: float | None = None,
    test_kit: str = DEFAULT_TEST_KIT,
    notes: str | None = None,
    db_path: Path | None = None,
) -> int:
    if (
        nh3_toxic_mg_l is None
        and tan_mg_l is not None
        and ph is not None
        and temp_c is not None
    ):
        nh3_toxic_mg_l = round(calculate_nh3(tan_mg_l, ph, temp_c).nh3_toxic_mg_l, 6)

    ts = tested_at or datetime.now().strftime("%Y-%m-%dT%H:%M:%S")

    with db_session(db_path) as conn:
        cur = conn.execute(
            """
            INSERT INTO water_tests (
                pond_id, tested_at, time_of_day, temp_c, ph, kh_dkh, gh_dgh,
                tan_mg_l, nh3_toxic_mg_l, nitrite_mg_l, nitrate_mg_l,
                phosphate_mg_l, salt_pct, tds_ppm, do_mg_l, test_kit, notes
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                pond_id,
                ts,
                time_of_day,
                temp_c,
                ph,
                kh_dkh,
                gh_dgh,
                tan_mg_l,
                nh3_toxic_mg_l,
                nitrite_mg_l,
                nitrate_mg_l,
                phosphate_mg_l,
                salt_pct,
                tds_ppm,
                do_mg_l,
                test_kit,
                notes,
            ),
        )
        return int(cur.lastrowid)


def list_water_tests(
    pond_id: int,
    *,
    days: int | None = None,
    limit: int | None = None,
    ascending: bool = False,
    db_path: Path | None = None,
) -> list[dict[str, Any]]:
    order = "ASC" if ascending else "DESC"
    params: list[Any] = [pond_id]
    where_clauses = ["pond_id = ?"]

    if days is not None:
        cutoff = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%S")
        where_clauses.append("tested_at >= ?")
        params.append(cutoff)

    sql = f"SELECT * FROM water_tests WHERE {' AND '.join(where_clauses)} ORDER BY tested_at {order}, id {order}"
    if limit is not None:
        sql += " LIMIT ?"
        params.append(limit)

    with db_session(db_path) as conn:
        rows = conn.execute(sql, tuple(params)).fetchall()
    return _rows_to_dicts(rows)


def get_latest_water_test(
    pond_id: int, db_path: Path | None = None
) -> dict[str, Any] | None:
    rows = list_water_tests(pond_id, limit=1, ascending=False, db_path=db_path)
    return rows[0] if rows else None


def get_same_day_water_tests(
    pond_id: int, date_prefix: str, db_path: Path | None = None
) -> list[dict[str, Any]]:
    """Fetch all water tests for a pond on a YYYY-MM-DD calendar date."""
    with db_session(db_path) as conn:
        rows = conn.execute(
            """
            SELECT * FROM water_tests
            WHERE pond_id = ? AND substr(tested_at, 1, 10) = ?
            ORDER BY tested_at ASC, id ASC
            """,
            (pond_id, date_prefix[:10]),
        ).fetchall()
    return _rows_to_dicts(rows)


def delete_water_test(test_id: int, db_path: Path | None = None) -> bool:
    """Delete a single water test reading by ID. Returns True if a row was removed."""
    with db_session(db_path) as conn:
        cur = conn.execute("DELETE FROM water_tests WHERE id = ?", (test_id,))
        return cur.rowcount > 0


# ---------------------------------------------------------------------------
# Maintenance Tasks & Logs
# ---------------------------------------------------------------------------

def list_maintenance_due(
    pond_id: int | None = None,
    *,
    limit: int | None = None,
    db_path: Path | None = None,
) -> list[dict[str, Any]]:
    params: list[Any] = []
    sql = "SELECT * FROM v_maintenance_due"
    if pond_id is not None:
        sql += " WHERE pond_id = ?"
        params.append(pond_id)
    if limit is not None:
        sql += " LIMIT ?"
        params.append(limit)

    with db_session(db_path) as conn:
        rows = conn.execute(sql, tuple(params)).fetchall()
    return _rows_to_dicts(rows)


def create_maintenance_task(
    pond_id: int,
    name: str,
    category: str,
    interval_days: int,
    *,
    last_done_at: str | None = None,
    next_due_at: str | None = None,
    is_active: bool = True,
    notes: str | None = None,
    db_path: Path | None = None,
) -> int:
    if next_due_at is None:
        next_due_at = (datetime.now() + timedelta(days=interval_days)).strftime("%Y-%m-%d")

    with db_session(db_path) as conn:
        cur = conn.execute(
            """
            INSERT INTO maintenance_tasks (
                pond_id, name, category, interval_days,
                last_done_at, next_due_at, is_active, notes
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                pond_id,
                name,
                category,
                interval_days,
                last_done_at,
                next_due_at,
                1 if is_active else 0,
                notes,
            ),
        )
        return int(cur.lastrowid)


def complete_maintenance_task(
    task_id: int,
    *,
    notes: str | None = None,
    water_change_pct: float | None = None,
    dechlorinator_ml: float | None = None,
    logged_at: str | None = None,
    db_path: Path | None = None,
) -> dict[str, Any]:
    """Insert a maintenance_logs entry and advance maintenance_tasks.next_due_at."""
    done_dt = (
        datetime.fromisoformat(logged_at) if logged_at else datetime.now()
    )
    done_str = done_dt.strftime("%Y-%m-%dT%H:%M:%S")

    with db_session(db_path) as conn:
        task = conn.execute(
            "SELECT * FROM maintenance_tasks WHERE id = ?", (task_id,)
        ).fetchone()
        if task is None:
            raise ValueError(f"Maintenance task {task_id} not found")

        next_due_str = (
            done_dt + timedelta(days=int(task["interval_days"]))
        ).strftime("%Y-%m-%d")

        log_notes = notes if notes is not None else f"Completed: {task['name']}"
        cur = conn.execute(
            """
            INSERT INTO maintenance_logs (
                pond_id, task_id, logged_at, category,
                water_change_pct, dechlorinator_ml, notes
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                task["pond_id"],
                task_id,
                done_str,
                task["category"],
                water_change_pct,
                dechlorinator_ml,
                log_notes,
            ),
        )
        conn.execute(
            """
            UPDATE maintenance_tasks
            SET last_done_at = ?, next_due_at = ?
            WHERE id = ?
            """,
            (done_str, next_due_str, task_id),
        )
        return {
            "log_id": int(cur.lastrowid),
            "task_id": task_id,
            "last_done_at": done_str,
            "next_due_at": next_due_str,
        }


def log_maintenance_event(
    pond_id: int,
    category: str,
    *,
    task_id: int | None = None,
    logged_at: str | None = None,
    water_change_pct: float | None = None,
    dechlorinator_ml: float | None = None,
    notes: str | None = None,
    db_path: Path | None = None,
) -> int:
    ts = logged_at or datetime.now().strftime("%Y-%m-%dT%H:%M:%S")
    with db_session(db_path) as conn:
        cur = conn.execute(
            """
            INSERT INTO maintenance_logs (
                pond_id, task_id, logged_at, category,
                water_change_pct, dechlorinator_ml, notes
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                pond_id,
                task_id,
                ts,
                category,
                water_change_pct,
                dechlorinator_ml,
                notes,
            ),
        )
        return int(cur.lastrowid)


def list_maintenance_logs(
    pond_id: int,
    *,
    days: int | None = None,
    categories: list[str] | None = None,
    limit: int | None = None,
    db_path: Path | None = None,
) -> list[dict[str, Any]]:
    params: list[Any] = [pond_id]
    where_clauses = ["pond_id = ?"]

    if days is not None:
        cutoff = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%S")
        where_clauses.append("logged_at >= ?")
        params.append(cutoff)

    if categories:
        placeholders = ",".join("?" for _ in categories)
        where_clauses.append(f"category IN ({placeholders})")
        params.extend(categories)

    sql = f"SELECT * FROM maintenance_logs WHERE {' AND '.join(where_clauses)} ORDER BY logged_at DESC, id DESC"
    if limit is not None:
        sql += " LIMIT ?"
        params.append(limit)

    with db_session(db_path) as conn:
        rows = conn.execute(sql, tuple(params)).fetchall()
    return _rows_to_dicts(rows)


def get_maintenance_task(
    task_id: int, db_path: Path | None = None
) -> dict[str, Any] | None:
    with db_session(db_path) as conn:
        row = conn.execute(
            "SELECT * FROM maintenance_tasks WHERE id = ?", (task_id,)
        ).fetchone()
    return dict(row) if row else None


def update_maintenance_task(
    task_id: int,
    *,
    name: str,
    category: str,
    interval_days: int,
    next_due_at: str | None = None,
    notes: str | None = None,
    db_path: Path | None = None,
) -> None:
    with db_session(db_path) as conn:
        conn.execute(
            """
            UPDATE maintenance_tasks
            SET name = ?,
                category = ?,
                interval_days = ?,
                next_due_at = ?,
                notes = ?
            WHERE id = ?
            """,
            (name, category, interval_days, next_due_at, notes, task_id),
        )


def delete_maintenance_task(task_id: int, db_path: Path | None = None) -> None:
    with db_session(db_path) as conn:
        conn.execute("DELETE FROM maintenance_tasks WHERE id = ?", (task_id,))


# ---------------------------------------------------------------------------
# Koi Roster & Growth Measurements
# ---------------------------------------------------------------------------

def list_koi(
    pond_id: int | None = None,
    *,
    status: str | None = None,
    db_path: Path | None = None,
) -> list[dict[str, Any]]:
    params: list[Any] = []
    where_clauses: list[str] = []
    if pond_id is not None:
        where_clauses.append("k.pond_id = ?")
        params.append(pond_id)
    if status is not None:
        where_clauses.append("k.status = ?")
        params.append(status)

    where_sql = f"WHERE {' AND '.join(where_clauses)}" if where_clauses else ""
    sql = f"""
        SELECT
            k.*,
            p.name AS pond_name,
            (
                SELECT m.length_cm FROM koi_measurements m
                WHERE m.koi_id = k.id AND m.length_cm IS NOT NULL
                ORDER BY m.measured_at DESC, m.id DESC LIMIT 1
            ) AS latest_length_cm,
            (
                SELECT m.weight_g FROM koi_measurements m
                WHERE m.koi_id = k.id AND m.weight_g IS NOT NULL
                ORDER BY m.measured_at DESC, m.id DESC LIMIT 1
            ) AS latest_weight_g,
            (
                SELECT m.photo_path FROM koi_measurements m
                WHERE m.koi_id = k.id AND m.photo_path IS NOT NULL AND m.photo_path != ''
                ORDER BY m.measured_at DESC, m.id DESC LIMIT 1
            ) AS latest_photo_path,
            (
                SELECT m.measured_at FROM koi_measurements m
                WHERE m.koi_id = k.id
                ORDER BY m.measured_at DESC, m.id DESC LIMIT 1
            ) AS latest_measured_at
        FROM koi k
        JOIN ponds p ON p.id = k.pond_id
        {where_sql}
        ORDER BY CASE k.status WHEN 'active' THEN 0 WHEN 'quarantine' THEN 1 ELSE 2 END, k.name ASC
    """
    with db_session(db_path) as conn:
        rows = conn.execute(sql, tuple(params)).fetchall()
    return _rows_to_dicts(rows)


def get_koi(koi_id: int, db_path: Path | None = None) -> dict[str, Any] | None:
    with db_session(db_path) as conn:
        row = conn.execute(
            """
            SELECT k.*, p.name AS pond_name
            FROM koi k
            JOIN ponds p ON p.id = k.pond_id
            WHERE k.id = ?
            """,
            (koi_id,),
        ).fetchone()
    return dict(row) if row else None


def create_koi(
    pond_id: int,
    name: str,
    variety: str,
    *,
    breeder: str | None = None,
    acquired_date: str | None = None,
    purchase_size_cm: float | None = None,
    status: str = "active",
    notes: str | None = None,
    db_path: Path | None = None,
) -> int:
    with db_session(db_path) as conn:
        cur = conn.execute(
            """
            INSERT INTO koi (
                pond_id, name, variety, breeder, acquired_date,
                purchase_size_cm, status, notes
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                pond_id,
                name,
                variety,
                breeder,
                acquired_date,
                purchase_size_cm,
                status,
                notes,
            ),
        )
        return int(cur.lastrowid)


def update_koi_status(
    koi_id: int, status: str, db_path: Path | None = None
) -> None:
    with db_session(db_path) as conn:
        conn.execute("UPDATE koi SET status = ? WHERE id = ?", (status, koi_id))


def update_koi(
    koi_id: int,
    *,
    pond_id: int,
    name: str,
    variety: str,
    breeder: str | None = None,
    acquired_date: str | None = None,
    purchase_size_cm: float | None = None,
    status: str = "active",
    notes: str | None = None,
    db_path: Path | None = None,
) -> None:
    with db_session(db_path) as conn:
        conn.execute(
            """
            UPDATE koi
            SET pond_id = ?,
                name = ?,
                variety = ?,
                breeder = ?,
                acquired_date = ?,
                purchase_size_cm = ?,
                status = ?,
                notes = ?
            WHERE id = ?
            """,
            (
                pond_id,
                name,
                variety,
                breeder,
                acquired_date,
                purchase_size_cm,
                status,
                notes,
                koi_id,
            ),
        )


def delete_koi(koi_id: int, db_path: Path | None = None) -> None:
    with db_session(db_path) as conn:
        conn.execute("DELETE FROM koi WHERE id = ?", (koi_id,))


def add_koi_measurement(
    koi_id: int,
    *,
    measured_at: str | None = None,
    length_cm: float | None = None,
    weight_g: float | None = None,
    photo_path: str | None = None,
    notes: str | None = None,
    db_path: Path | None = None,
) -> int:
    ts = measured_at or datetime.now().strftime("%Y-%m-%d")
    with db_session(db_path) as conn:
        cur = conn.execute(
            """
            INSERT INTO koi_measurements (
                koi_id, measured_at, length_cm, weight_g, photo_path, notes
            ) VALUES (?, ?, ?, ?, ?, ?)
            """,
            (koi_id, ts, length_cm, weight_g, photo_path, notes),
        )
        return int(cur.lastrowid)


def update_koi_measurement(
    measurement_id: int,
    *,
    measured_at: str | None = None,
    length_cm: float | None = None,
    weight_g: float | None = None,
    notes: str | None = None,
    db_path: Path | None = None,
) -> None:
    """Update date, length, weight, and notes on an existing koi measurement row."""
    ts = measured_at or datetime.now().strftime("%Y-%m-%d")
    with db_session(db_path) as conn:
        conn.execute(
            """
            UPDATE koi_measurements
            SET measured_at = ?,
                length_cm = ?,
                weight_g = ?,
                notes = ?
            WHERE id = ?
            """,
            (ts, length_cm, weight_g, notes, measurement_id),
        )


def list_koi_measurements(
    koi_id: int, db_path: Path | None = None
) -> list[dict[str, Any]]:
    with db_session(db_path) as conn:
        rows = conn.execute(
            """
            SELECT * FROM koi_measurements
            WHERE koi_id = ?
            ORDER BY measured_at ASC, id ASC
            """,
            (koi_id,),
        ).fetchall()
    return _rows_to_dicts(rows)


# ---------------------------------------------------------------------------
# Health Treatments
# ---------------------------------------------------------------------------

def add_treatment(
    pond_id: int,
    diagnosis_or_notes: str,
    *,
    koi_id: int | None = None,
    started_at: str | None = None,
    ended_at: str | None = None,
    treatment_name: str | None = None,
    dosage_per_1000l: float | None = None,
    total_dose_applied: float | None = None,
    dose_unit: str | None = None,
    db_path: Path | None = None,
) -> int:
    ts = started_at or datetime.now().strftime("%Y-%m-%dT%H:%M:%S")
    with db_session(db_path) as conn:
        cur = conn.execute(
            """
            INSERT INTO health_treatments (
                pond_id, koi_id, started_at, ended_at, diagnosis_or_notes,
                treatment_name, dosage_per_1000l, total_dose_applied, dose_unit
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                pond_id,
                koi_id,
                ts,
                ended_at,
                diagnosis_or_notes,
                treatment_name,
                dosage_per_1000l,
                total_dose_applied,
                dose_unit,
            ),
        )
        return int(cur.lastrowid)


def list_treatments(
    pond_id: int | None = None,
    *,
    koi_id: int | None = None,
    db_path: Path | None = None,
) -> list[dict[str, Any]]:
    params: list[Any] = []
    where_clauses: list[str] = []
    if pond_id is not None:
        where_clauses.append("t.pond_id = ?")
        params.append(pond_id)
    if koi_id is not None:
        where_clauses.append("t.koi_id = ?")
        params.append(koi_id)

    where_sql = f"WHERE {' AND '.join(where_clauses)}" if where_clauses else ""
    sql = f"""
        SELECT t.*, p.name AS pond_name, k.name AS koi_name
        FROM health_treatments t
        JOIN ponds p ON p.id = t.pond_id
        LEFT JOIN koi k ON k.id = t.koi_id
        {where_sql}
        ORDER BY t.started_at DESC, t.id DESC
    """
    with db_session(db_path) as conn:
        rows = conn.execute(sql, tuple(params)).fetchall()
    return _rows_to_dicts(rows)


DEMO_SVG_FILENAMES = (
    "kohaku_sakura.svg",
    "showa_kurogane.svg",
    "sanke_akane.svg",
    "ogon_kogane.svg",
    "chagoi_mochi.svg",
    "tancho_hinomaru.svg",
)


def reset_to_fresh_pond(
    pond_name: str,
    volume_litres: int,
    *,
    include_starter_tasks: bool = True,
    clean_demo_svgs: bool = True,
    media_dir: Path | None = None,
    db_path: Path | None = None,
) -> int:
    """Clear all existing records and initialize a clean starting pond."""
    if not pond_name.strip():
        raise ValueError("pond_name is required")
    if volume_litres <= 0:
        raise ValueError("volume_litres must be > 0")

    now = datetime.now()
    with db_session(db_path) as conn:
        conn.execute("DELETE FROM feeding_logs")
        conn.execute("DELETE FROM health_treatments")
        conn.execute("DELETE FROM koi_measurements")
        conn.execute("DELETE FROM koi")
        conn.execute("DELETE FROM maintenance_logs")
        conn.execute("DELETE FROM maintenance_tasks")
        conn.execute("DELETE FROM water_tests")
        conn.execute("DELETE FROM ponds")

        cur = conn.execute(
            """
            INSERT INTO ponds (name, volume_litres, is_default)
            VALUES (?, ?, 1)
            """,
            (pond_name.strip(), int(volume_litres)),
        )
        new_pond_id = int(cur.lastrowid)

        if include_starter_tasks:
            starter_tasks = [
                ("Weekly 10% Water Change", "water_change", 7, 7),
                ("Filter Backwash & Media Rinse", "filter", 7, 7),
                ("Test Kit Reagent Expiry Check", "test_kit", 90, 90),
                ("Annual UV-C Bulb Replacement", "uv_bulb", 365, 365),
            ]
            for t_name, t_cat, interval_days, offset_days in starter_tasks:
                due_date = (now + timedelta(days=offset_days)).strftime("%Y-%m-%d")
                conn.execute(
                    """
                    INSERT INTO maintenance_tasks (
                        pond_id, name, category, interval_days, next_due_at, is_active
                    ) VALUES (?, ?, ?, ?, ?, 1)
                    """,
                    (new_pond_id, t_name, t_cat, interval_days, due_date),
                )

    if clean_demo_svgs and media_dir is not None and media_dir.exists():
        for fname in DEMO_SVG_FILENAMES:
            (media_dir / fname).unlink(missing_ok=True)

    return new_pond_id
