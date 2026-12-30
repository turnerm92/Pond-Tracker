from __future__ import annotations

from datetime import datetime, timedelta
from pathlib import Path
import sqlite3

import pytest

from app.db import (
    add_koi_measurement,
    add_treatment,
    add_water_test,
    complete_maintenance_task,
    create_koi,
    create_maintenance_task,
    create_pond,
    delete_koi,
    delete_maintenance_task,
    delete_pond,
    get_connection,
    get_maintenance_task,
    get_pond,
    init_db,
    list_koi,
    list_koi_measurements,
    list_maintenance_due,
    list_maintenance_logs,
    list_treatments,
    list_water_tests,
    reset_to_fresh_pond,
    update_maintenance_task,
    update_pond,
)
from db.seed_demo import seed_demo_data


def test_init_db_pragmas_and_schema(tmp_path: Path) -> None:
    db_path = tmp_path / "pond.db"
    init_db(db_path)

    conn = get_connection(db_path)
    try:
        fk = conn.execute("PRAGMA foreign_keys;").fetchone()[0]
        jm = conn.execute("PRAGMA journal_mode;").fetchone()[0]
        assert fk == 1
        assert str(jm).lower() == "wal"

        tables = {
            row[0]
            for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type IN ('table', 'view')"
            ).fetchall()
        }
        expected = {
            "ponds",
            "water_tests",
            "maintenance_tasks",
            "maintenance_logs",
            "koi",
            "koi_measurements",
            "health_treatments",
            "feeding_logs",
            "v_maintenance_due",
        }
        assert expected.issubset(tables)
    finally:
        conn.close()


def test_schema_check_constraints(tmp_path: Path) -> None:
    db_path = tmp_path / "pond.db"
    init_db(db_path)

    # Invalid pond volume <= 0
    with pytest.raises(sqlite3.IntegrityError):
        create_pond("Bad Pond", volume_litres=0, db_path=db_path)

    pond_id = create_pond("Valid Pond", volume_litres=8000, is_default=True, db_path=db_path)

    # Invalid time_of_day
    with pytest.raises(sqlite3.IntegrityError):
        add_water_test(pond_id, time_of_day="MIDNIGHT", ph=7.5, db_path=db_path)

    # Invalid pH outside 4.0..11.0
    with pytest.raises(sqlite3.IntegrityError):
        add_water_test(pond_id, ph=12.5, db_path=db_path)

    # Invalid maintenance category
    with pytest.raises(sqlite3.IntegrityError):
        create_maintenance_task(
            pond_id, "Invalid Task", "invalid_category", interval_days=7, db_path=db_path
        )

    # Invalid interval_days <= 0
    with pytest.raises(sqlite3.IntegrityError):
        create_maintenance_task(
            pond_id, "Zero Interval", "filter", interval_days=0, db_path=db_path
        )

    # Invalid koi status
    with pytest.raises(sqlite3.IntegrityError):
        create_koi(pond_id, "Nemo", "Kohaku", status="escaped", db_path=db_path)


def test_v_maintenance_due_and_complete_task(tmp_path: Path) -> None:
    db_path = tmp_path / "pond.db"
    init_db(db_path)
    pond_id = create_pond("Main Koi Pond", volume_litres=10000, is_default=True, db_path=db_path)

    today = datetime.now()
    overdue_date = (today - timedelta(days=3)).strftime("%Y-%m-%d")
    upcoming_date = (today + timedelta(days=10)).strftime("%Y-%m-%d")

    t_upcoming = create_maintenance_task(
        pond_id, "UV Bulb", "uv_bulb", interval_days=365, next_due_at=upcoming_date, db_path=db_path
    )
    t_overdue = create_maintenance_task(
        pond_id, "Weekly Water Change", "water_change", interval_days=7, next_due_at=overdue_date, db_path=db_path
    )
    # Inactive task should not appear in v_maintenance_due
    create_maintenance_task(
        pond_id, "Archived Task", "equipment", interval_days=30, next_due_at=overdue_date, is_active=False, db_path=db_path
    )

    due = list_maintenance_due(pond_id=pond_id, db_path=db_path)
    assert [row["id"] for row in due] == [t_overdue, t_upcoming]
    assert due[0]["days_until_due"] < 0
    assert due[1]["days_until_due"] > 0

    # Complete overdue task -> logs entry & advances next_due_at by 7 days
    result = complete_maintenance_task(t_overdue, water_change_pct=10.0, db_path=db_path)
    expected_next = (datetime.now() + timedelta(days=7)).strftime("%Y-%m-%d")
    assert result["next_due_at"] == expected_next

    logs = list_maintenance_logs(pond_id, db_path=db_path)
    assert len(logs) == 1
    assert logs[0]["task_id"] == t_overdue
    assert logs[0]["water_change_pct"] == 10.0

    due_after = list_maintenance_due(pond_id=pond_id, db_path=db_path)
    by_id = {row["id"]: row for row in due_after}
    assert by_id[t_overdue]["next_due_at"] == expected_next
    assert by_id[t_overdue]["last_done_at"] is not None


def test_cascading_deletes_and_set_null(tmp_path: Path) -> None:
    db_path = tmp_path / "pond.db"
    init_db(db_path)
    pond_id = create_pond("Cascade Pond", volume_litres=5000, db_path=db_path)

    add_water_test(pond_id, temp_c=18.0, ph=7.8, tan_mg_l=0.25, db_path=db_path)
    task_id = create_maintenance_task(pond_id, "Backwash", "filter", interval_days=7, db_path=db_path)
    complete_maintenance_task(task_id, db_path=db_path)

    koi_id = create_koi(pond_id, "Yuki", "Kohaku", db_path=db_path)
    add_koi_measurement(koi_id, length_cm=42.0, weight_g=1200.0, db_path=db_path)
    add_treatment(
        pond_id,
        "Mild fin fray",
        koi_id=koi_id,
        treatment_name="Salt",
        dosage_per_1000l=3000.0,
        total_dose_applied=15000.0,
        dose_unit="g",
        db_path=db_path,
    )

    # Deleting maintenance task sets maintenance_logs.task_id -> NULL
    delete_maintenance_task(task_id, db_path=db_path)
    logs = list_maintenance_logs(pond_id, db_path=db_path)
    assert len(logs) == 1
    assert logs[0]["task_id"] is None

    # Deleting koi cascades koi_measurements and sets health_treatments.koi_id -> NULL
    delete_koi(koi_id, db_path=db_path)
    assert list_koi_measurements(koi_id, db_path=db_path) == []
    treatments = list_treatments(pond_id=pond_id, db_path=db_path)
    assert len(treatments) == 1
    assert treatments[0]["koi_id"] is None

    # Deleting pond cascades water_tests, maintenance_logs, health_treatments
    delete_pond(pond_id, db_path=db_path)
    assert list_water_tests(pond_id, db_path=db_path) == []
    assert list_maintenance_logs(pond_id, db_path=db_path) == []
    assert list_treatments(pond_id=pond_id, db_path=db_path) == []
    assert list_koi(pond_id=pond_id, db_path=db_path) == []


def test_update_pond_volume_and_details(tmp_path: Path) -> None:
    db_path = tmp_path / "pond.db"
    init_db(db_path)
    pond_id = create_pond("Main Koi Pond", volume_litres=10000, is_default=True, db_path=db_path)

    update_pond(
        pond_id,
        name="Main Koi Pond",
        volume_litres=14500,
        surface_area_m2=15.0,
        max_depth_m=1.8,
        filter_system="Drum + Moving Bed",
        is_default=True,
        notes="Expanded pond volume",
        db_path=db_path,
    )
    updated = get_pond(pond_id, db_path=db_path)
    assert updated is not None
    assert updated["volume_litres"] == 14500
    assert updated["max_depth_m"] == 1.8
    assert updated["filter_system"] == "Drum + Moving Bed"

    with pytest.raises(sqlite3.IntegrityError):
        update_pond(pond_id, name="Main Koi Pond", volume_litres=0, db_path=db_path)


def test_update_maintenance_task_next_due_date(tmp_path: Path) -> None:
    db_path = tmp_path / "pond.db"
    init_db(db_path)
    pond_id = create_pond("Main Koi Pond", volume_litres=10000, is_default=True, db_path=db_path)

    task_id = create_maintenance_task(
        pond_id,
        "Annual UV-C Bulb Replacement",
        "uv_bulb",
        interval_days=365,
        next_due_at="2027-03-01",
        db_path=db_path,
    )
    update_maintenance_task(
        task_id,
        name="Annual UV-C Bulb Replacement",
        category="uv_bulb",
        interval_days=365,
        next_due_at="2027-05-15",
        notes="Installed fresh 55W lamp in May",
        db_path=db_path,
    )
    updated = get_maintenance_task(task_id, db_path=db_path)
    assert updated is not None
    assert updated["next_due_at"] == "2027-05-15"
    assert updated["notes"] == "Installed fresh 55W lamp in May"


def test_reset_to_fresh_pond(tmp_path: Path) -> None:
    db_path = tmp_path / "demo.db"
    media_dir = tmp_path / "media_koi"
    media_dir.mkdir()
    demo_svg = media_dir / "kohaku_sakura.svg"
    user_photo = media_dir / "koi_1_custom.jpg"
    demo_svg.write_text("<svg/>", encoding="utf-8")
    user_photo.write_bytes(b"fake-jpg")

    seed_demo_data(db_path)
    new_pid = reset_to_fresh_pond(
        "My Garden Koi Pond",
        12500,
        include_starter_tasks=True,
        clean_demo_svgs=True,
        media_dir=media_dir,
        db_path=db_path,
    )

    pond = get_pond(new_pid, db_path=db_path)
    assert pond is not None
    assert pond["name"] == "My Garden Koi Pond"
    assert pond["volume_litres"] == 12500
    assert list_water_tests(new_pid, db_path=db_path) == []
    assert list_koi(db_path=db_path) == []
    assert list_treatments(db_path=db_path) == []
    assert len(list_maintenance_due(new_pid, db_path=db_path)) == 4
    assert not demo_svg.exists()
    assert user_photo.exists()


def test_seed_demo_is_idempotent(tmp_path: Path) -> None:
    db_path = tmp_path / "demo.db"
    first = seed_demo_data(db_path)
    second = seed_demo_data(db_path)

    assert first == second
    assert first["ponds"] == 2
    assert first["water_tests"] >= 20
    assert first["koi"] == 6
    assert first["health_treatments"] == 2
    assert first["maintenance_tasks"] >= 4
    assert first["maintenance_logs"] >= 8
