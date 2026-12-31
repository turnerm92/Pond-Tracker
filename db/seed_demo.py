from __future__ import annotations

from datetime import datetime, timedelta
from pathlib import Path
import sys

# Ensure project root is importable when invoked as `python db/seed_demo.py`
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.chemistry import calculate_dosage
from app.config import (
    DB_PATH,
    DEFAULT_POND_NAME,
    DEFAULT_POND_VOLUME_LITRES,
    DEFAULT_TEST_KIT,
    MEDIA_KOI_DIR,
)
from app.db import (
    add_koi_measurement,
    add_treatment,
    add_water_test,
    create_koi,
    create_maintenance_task,
    create_pond,
    db_session,
    get_pond_by_name,
    init_db,
    list_koi,
    list_maintenance_logs,
    list_treatments,
    list_water_tests,
    log_maintenance_event,
)

QUARANTINE_POND_NAME = "Quarantine Vat"
QUARANTINE_VOLUME_LITRES = 1000


def _ensure_koi_svg(
    filename: str,
    body_color: str,
    accent_color: str,
    accent_color_2: str | None = None,
    label: str = "",
) -> str:
    """Create a crisp local SVG koi thumbnail under media/koi/ if missing."""
    MEDIA_KOI_DIR.mkdir(parents=True, exist_ok=True)
    target = MEDIA_KOI_DIR / filename
    if not target.exists():
        spot_2 = (
            f'<ellipse cx="145" cy="86" rx="18" ry="12" fill="{accent_color_2}" opacity="0.92"/>'
            f'<ellipse cx="220" cy="96" rx="14" ry="10" fill="{accent_color_2}" opacity="0.92"/>'
            if accent_color_2
            else ""
        )
        svg = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 320 180">
  <defs>
    <linearGradient id="water" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#0f3d4c"/>
      <stop offset="100%" stop-color="#134e4a"/>
    </linearGradient>
  </defs>
  <rect width="320" height="180" rx="12" fill="url(#water)"/>
  <circle cx="65" cy="40" r="24" fill="none" stroke="#2dd4bf" stroke-opacity="0.16" stroke-width="2"/>
  <circle cx="255" cy="142" r="32" fill="none" stroke="#2dd4bf" stroke-opacity="0.14" stroke-width="2"/>
  <!-- Tail fin -->
  <path d="M238 90 C268 62, 294 64, 296 90 C294 116, 268 118, 238 90 Z" fill="{body_color}" opacity="0.88"/>
  <!-- Pectoral fins -->
  <ellipse cx="122" cy="54" rx="22" ry="11" transform="rotate(-24 122 54)" fill="{body_color}" opacity="0.85"/>
  <ellipse cx="122" cy="126" rx="22" ry="11" transform="rotate(24 122 126)" fill="{body_color}" opacity="0.85"/>
  <!-- Koi body -->
  <path d="M56 90 C70 54, 178 48, 246 90 C178 132, 70 126, 56 90 Z" fill="{body_color}"/>
  <!-- Variety pattern -->
  <ellipse cx="118" cy="88" rx="28" ry="18" fill="{accent_color}" opacity="0.94"/>
  <ellipse cx="186" cy="92" rx="24" ry="15" fill="{accent_color}" opacity="0.94"/>
  {spot_2}
  <!-- Eyes -->
  <circle cx="78" cy="79" r="3.2" fill="#0f172a"/>
  <circle cx="78" cy="101" r="3.2" fill="#0f172a"/>
</svg>
"""
        target.write_text(svg, encoding="utf-8")
    return filename


def seed_demo_data(db_path: Path | None = None) -> dict[str, int]:
    """Populate a realistic 60-day demo dataset idempotently."""
    target_db = init_db(db_path)
    now = datetime.now()

    # 1. Ponds
    main_pond = get_pond_by_name(DEFAULT_POND_NAME, db_path=target_db)
    if main_pond is None:
        main_id = create_pond(
            name=DEFAULT_POND_NAME,
            volume_litres=DEFAULT_POND_VOLUME_LITRES,
            surface_area_m2=12.5,
            max_depth_m=1.5,
            filter_system="Nexus 220 + 55W Evo UV-C + 60L/min Air Pump",
            is_default=True,
            notes="Primary raised koi pond with bottom drain and skimmer line.",
            db_path=target_db,
        )
    else:
        main_id = int(main_pond["id"])

    qt_pond = get_pond_by_name(QUARANTINE_POND_NAME, db_path=target_db)
    if qt_pond is None:
        qt_id = create_pond(
            name=QUARANTINE_POND_NAME,
            volume_litres=QUARANTINE_VOLUME_LITRES,
            surface_area_m2=1.8,
            max_depth_m=0.8,
            filter_system="Moving Bed K1 Biofilter + 1kW Inline Heater",
            is_default=False,
            notes="Heated isolation vat for new arrivals and health treatments.",
            db_path=target_db,
        )
    else:
        qt_id = int(qt_pond["id"])

    # 2. 20 Water Tests across 60 days for Main Koi Pond
    #    Includes an intentional mild TAN bump (day -24) and KH dip < 4.0 dKH (latest test)
    if not list_water_tests(main_id, limit=1, db_path=target_db):
        # Tuple: (days_ago, tod, temp_c, ph, kh, gh, tan, nitrite, nitrate, phosphate, do_mg_l, notes)
        main_tests = [
            (58, "AM", 12.8, 7.6, 5.5, 7.5, 0.0, 0.0, 15.0, 0.0, 9.6, "Early spring check"),
            (55, "PM", 13.4, 7.8, 5.5, 7.5, 0.0, 0.0, 15.0, 0.0, 9.4, None),
            (52, "AM", 13.6, 7.7, 5.0, 7.5, 0.0, 0.0, 20.0, 0.25, 9.3, None),
            (49, "PM", 14.2, 7.8, 5.0, 7.5, 0.0, 0.0, 20.0, 0.25, 9.1, "Switched to staple pellets"),
            (46, "AM", 14.8, 7.7, 5.0, 7.0, 0.0, 0.0, 20.0, 0.25, 9.0, None),
            (43, "PM", 15.3, 7.9, 5.0, 7.0, 0.0, 0.0, 20.0, 0.25, 8.9, None),
            (40, "AM", 15.6, 7.8, 4.5, 7.0, 0.0, 0.0, 25.0, 0.5, 8.8, None),
            (37, "PM", 16.2, 7.9, 5.0, 7.5, 0.0, 0.0, 20.0, 0.25, 8.7, "Post water change check"),
            (34, "AM", 16.8, 7.8, 5.0, 7.5, 0.0, 0.0, 20.0, 0.25, 8.6, None),
            (31, "PM", 17.5, 8.0, 4.5, 7.5, 0.0, 0.0, 25.0, 0.5, 8.4, None),
            (28, "AM", 18.2, 7.9, 4.5, 7.5, 0.25, 0.0, 25.0, 0.5, 8.3, "Heavy growth feed started"),
            # Intentional mild TAN bump -> pH 8.2, 19.5C, TAN 0.5 -> NH3 ~0.035 mg/L (Caution)
            (24, "PM", 19.5, 8.2, 4.5, 7.0, 0.5, 0.25, 30.0, 1.0, 8.0, "Mild TAN bump after heavy feeding"),
            (22, "AM", 19.0, 7.9, 5.0, 7.5, 0.25, 0.0, 20.0, 0.5, 8.3, "Recovering after 15% water change"),
            (19, "PM", 18.6, 7.9, 5.0, 7.5, 0.0, 0.0, 20.0, 0.25, 8.4, "Ammonia back to zero"),
            (16, "AM", 18.0, 7.8, 5.0, 7.5, 0.0, 0.0, 20.0, 0.25, 8.5, None),
            (13, "PM", 17.8, 7.9, 4.5, 7.0, 0.0, 0.0, 25.0, 0.5, 8.5, None),
            (10, "AM", 17.2, 7.7, 4.5, 7.0, 0.0, 0.0, 25.0, 0.5, 8.6, "Morning baseline"),
            (10, "PM", 17.6, 7.9, 4.5, 7.0, 0.0, 0.0, 25.0, 0.5, 8.5, "Evening pH stability check"),
            (5, "AM", 17.0, 7.8, 4.0, 7.0, 0.0, 0.0, 20.0, 0.25, 8.6, "KH trending down after rain"),
            # Intentional KH dip below 4.0 dKH on latest reading so Dashboard alert triggers
            (1, "PM", 16.8, 7.8, 3.5, 7.0, 0.0, 0.0, 20.0, 0.25, 8.6, "KH dipped to 3.5 dKH after heavy rainfall"),
        ]
        for days_ago, tod, temp_c, ph, kh, gh, tan, nitrite, nitrate, phosphate, do_val, note in main_tests:
            hour = 8 if tod == "AM" else (18 if tod == "PM" else 13)
            ts = (now - timedelta(days=days_ago)).replace(
                hour=hour, minute=15, second=0, microsecond=0
            )
            add_water_test(
                main_id,
                tested_at=ts.strftime("%Y-%m-%dT%H:%M:%S"),
                time_of_day=tod,
                temp_c=temp_c,
                ph=ph,
                kh_dkh=kh,
                gh_dgh=gh,
                tan_mg_l=tan,
                nitrite_mg_l=nitrite,
                nitrate_mg_l=nitrate,
                phosphate_mg_l=phosphate,
                do_mg_l=do_val,
                test_kit=DEFAULT_TEST_KIT,
                notes=note,
                db_path=target_db,
            )

    # Baseline readings for Quarantine Vat
    if not list_water_tests(qt_id, limit=1, db_path=target_db):
        qt_tests = [
            (14, "AM", 20.5, 7.7, 5.0, 7.5, 0.0, 0.0, 10.0, 0.0, 8.2, "Quarantine vat stabilised"),
            (7, "PM", 21.0, 7.8, 5.0, 7.5, 0.0, 0.0, 15.0, 0.25, 8.1, "Salt bath monitoring"),
            (1, "AM", 20.8, 7.8, 5.0, 7.5, 0.0, 0.0, 10.0, 0.0, 8.2, "Healthy quarantine readings"),
        ]
        for days_ago, tod, temp_c, ph, kh, gh, tan, nitrite, nitrate, phosphate, do_val, note in qt_tests:
            ts = (now - timedelta(days=days_ago)).replace(
                hour=9 if tod == "AM" else 17, minute=0, second=0, microsecond=0
            )
            add_water_test(
                qt_id,
                tested_at=ts.strftime("%Y-%m-%dT%H:%M:%S"),
                time_of_day=tod,
                temp_c=temp_c,
                ph=ph,
                kh_dkh=kh,
                gh_dgh=gh,
                tan_mg_l=tan,
                nitrite_mg_l=nitrite,
                nitrate_mg_l=nitrate,
                phosphate_mg_l=phosphate,
                salt_pct=0.3,
                do_mg_l=do_val,
                test_kit=DEFAULT_TEST_KIT,
                notes=note,
                db_path=target_db,
            )

    # 3. Recurring Maintenance Tasks
    with db_session(target_db) as conn:
        existing_tasks = conn.execute(
            "SELECT COUNT(*) FROM maintenance_tasks"
        ).fetchone()[0]

    task_ids: dict[str, int] = {}
    if existing_tasks == 0:
        task_ids["wc_main"] = create_maintenance_task(
            main_id,
            "Weekly 10% Water Change",
            "water_change",
            interval_days=7,
            last_done_at=(now - timedelta(days=8)).strftime("%Y-%m-%dT10:00:00"),
            next_due_at=(now - timedelta(days=1)).strftime("%Y-%m-%d"),
            notes="1,000 L trickle refill with dechlorinator.",
            db_path=target_db,
        )
        task_ids["filter_main"] = create_maintenance_task(
            main_id,
            "Filter Backwash & Nexus Boil",
            "filter",
            interval_days=7,
            last_done_at=(now - timedelta(days=5)).strftime("%Y-%m-%dT11:30:00"),
            next_due_at=(now + timedelta(days=2)).strftime("%Y-%m-%d"),
            notes="Purge Eazy chamber and flush bottom drain line.",
            db_path=target_db,
        )
        task_ids["reagent_main"] = create_maintenance_task(
            main_id,
            "Test Kit Reagent Expiry Check",
            "test_kit",
            interval_days=90,
            last_done_at=(now - timedelta(days=76)).strftime("%Y-%m-%dT09:00:00"),
            next_due_at=(now + timedelta(days=14)).strftime("%Y-%m-%d"),
            notes="Check NT Labs NH3, NO2, pH, and KH expiry dates.",
            db_path=target_db,
        )
        task_ids["uv_main"] = create_maintenance_task(
            main_id,
            "Annual UV-C Bulb Replacement",
            "uv_bulb",
            interval_days=365,
            last_done_at=(now - timedelta(days=303)).strftime("%Y-%m-%dT14:00:00"),
            next_due_at=(now + timedelta(days=62)).strftime("%Y-%m-%d"),
            notes="Replace 55W Evo UV-C lamp and clean quartz sleeve.",
            db_path=target_db,
        )
        task_ids["wc_qt"] = create_maintenance_task(
            qt_id,
            "Quarantine 20% Water Change",
            "water_change",
            interval_days=3,
            last_done_at=(now - timedelta(days=3)).strftime("%Y-%m-%dT09:30:00"),
            next_due_at=now.strftime("%Y-%m-%d"),
            notes="200 L dechlorinated change matched to vat temperature.",
            db_path=target_db,
        )

    # 4. Completed Maintenance Logs (for Plotly event markers)
    if not list_maintenance_logs(main_id, limit=1, db_path=target_db):
        main_logs = [
            (50, "water_change", 10.0, 20.0, "Routine 10% water change"),
            (42, "filter", None, None, "Nexus boil & waste purge"),
            (38, "water_change", 10.0, 20.0, "Weekly 10% water change"),
            (29, "filter", None, None, "Filter backwash & skimmer basket clean"),
            (23, "water_change", 15.0, 30.0, "15% water change after mild TAN bump"),
            (15, "water_change", 10.0, 20.0, "Weekly 10% water change"),
            (8, "water_change", 10.0, 20.0, "Weekly 10% water change"),
            (5, "filter", None, None, "Nexus boil & bottom drain flush"),
        ]
        for days_ago, category, wc_pct, dechlor_ml, note in main_logs:
            ts = (now - timedelta(days=days_ago)).replace(
                hour=10, minute=30, second=0, microsecond=0
            )
            log_maintenance_event(
                main_id,
                category,
                task_id=task_ids.get("wc_main")
                if category == "water_change"
                else task_ids.get("filter_main"),
                logged_at=ts.strftime("%Y-%m-%dT%H:%M:%S"),
                water_change_pct=wc_pct,
                dechlorinator_ml=dechlor_ml,
                notes=note,
                db_path=target_db,
            )

    if not list_maintenance_logs(qt_id, limit=1, db_path=target_db):
        for days_ago in (10, 6, 3):
            ts = (now - timedelta(days=days_ago)).replace(
                hour=9, minute=30, second=0, microsecond=0
            )
            log_maintenance_event(
                qt_id,
                "water_change",
                task_id=task_ids.get("wc_qt"),
                logged_at=ts.strftime("%Y-%m-%dT%H:%M:%S"),
                water_change_pct=20.0,
                dechlorinator_ml=5.0,
                notes="20% heated quarantine water change",
                db_path=target_db,
            )

    # 5. Koi Roster (6 koi) + Growth Measurements + Local Thumbnails
    if not list_koi(db_path=target_db):
        koi_specs = [
            {
                "pond_id": main_id,
                "name": "Sakura",
                "variety": "Kohaku",
                "breeder": "Sakai Fish Farm",
                "acquired_date": (now - timedelta(days=520)).strftime("%Y-%m-%d"),
                "purchase_size_cm": 34.0,
                "status": "active",
                "notes": "Clean three-step hi pattern with bright shiroji.",
                "svg": ("kohaku_sakura.svg", "#f8fafc", "#dc2626", None, "Sakura · Kohaku"),
                "measurements": [
                    (500, 34.5, 620.0, "Arrival bowl photo"),
                    (320, 44.0, 1380.0, "Autumn harvest measure"),
                    (150, 51.5, 2240.0, "Spring health check"),
                    (12, 56.0, 2890.0, "Strong summer frame growth"),
                ],
            },
            {
                "pond_id": main_id,
                "name": "Kurogane",
                "variety": "Showa",
                "breeder": "Dainichi",
                "acquired_date": (now - timedelta(days=460)).strftime("%Y-%m-%d"),
                "purchase_size_cm": 32.0,
                "status": "active",
                "notes": "Bold motoguro and wrap-around sumi.",
                "svg": ("showa_kurogane.svg", "#1e293b", "#ef4444", "#f8fafc", "Kurogane · Showa"),
                "measurements": [
                    (440, 32.5, 540.0, "Introduced from quarantine"),
                    (260, 41.5, 1190.0, "Sumi deepening nicely"),
                    (90, 48.0, 1880.0, "Good body conformation"),
                    (12, 51.5, 2320.0, "Recent bowl check"),
                ],
            },
            {
                "pond_id": main_id,
                "name": "Akane",
                "variety": "Taisho Sanke",
                "breeder": "Marudo",
                "acquired_date": (now - timedelta(days=610)).strftime("%Y-%m-%d"),
                "purchase_size_cm": 38.0,
                "status": "active",
                "notes": "Balanced stepping-stone tsubo sumi.",
                "svg": ("sanke_akane.svg", "#f8fafc", "#e11d48", "#0f172a", "Akane · Sanke"),
                "measurements": [
                    (590, 38.5, 890.0, "Baseline measurement"),
                    (360, 47.0, 1750.0, "Year 1 update"),
                    (180, 54.0, 2680.0, "Spring check"),
                    (12, 58.5, 3350.0, "Approaching 60 cm"),
                ],
            },
            {
                "pond_id": main_id,
                "name": "Kogane",
                "variety": "Yamabuki Ogon",
                "breeder": "Izumiya",
                "acquired_date": (now - timedelta(days=400)).strftime("%Y-%m-%d"),
                "purchase_size_cm": 36.0,
                "status": "active",
                "notes": "Friendly hand-feeder with crisp metallic fukurin.",
                "svg": ("ogon_kogane.svg", "#facc15", "#eab308", "#fef08a", "Kogane · Yamabuki"),
                "measurements": [
                    (385, 36.5, 760.0, "First bowl check"),
                    (210, 46.5, 1690.0, "Rapid summer growth"),
                    (12, 55.0, 2810.0, "Great appetite"),
                ],
            },
            {
                "pond_id": main_id,
                "name": "Mochi",
                "variety": "Chagoi",
                "breeder": "Hirasawa",
                "acquired_date": (now - timedelta(days=700)).strftime("%Y-%m-%d"),
                "purchase_size_cm": 40.0,
                "status": "active",
                "notes": "Pond leader; calms the rest of the shoal at feeding time.",
                "svg": ("chagoi_mochi.svg", "#a16207", "#854d0e", "#ca8a04", "Mochi · Chagoi"),
                "measurements": [
                    (680, 41.0, 1120.0, "Initial record"),
                    (420, 53.0, 2550.0, "Big frame developing"),
                    (190, 61.0, 3920.0, "Spring weigh-in"),
                    (12, 65.5, 4850.0, "Jumbo growth milestone"),
                ],
            },
            {
                "pond_id": qt_id,
                "name": "Hinomaru",
                "variety": "Tancho Kohaku",
                "breeder": "Torazo",
                "acquired_date": (now - timedelta(days=18)).strftime("%Y-%m-%d"),
                "purchase_size_cm": 28.0,
                "status": "quarantine",
                "notes": "New tosai arrival completing 4-week heated quarantine.",
                "svg": ("tancho_hinomaru.svg", "#ffffff", "#dc2626", None, "Hinomaru · Tancho"),
                "measurements": [
                    (18, 28.0, 340.0, "Arrival quarantine measure"),
                    (3, 29.2, 385.0, "Eating well in quarantine"),
                ],
            },
        ]

        created_koi_ids: dict[str, int] = {}
        for spec in koi_specs:
            photo_file = _ensure_koi_svg(*spec["svg"])
            kid = create_koi(
                pond_id=spec["pond_id"],
                name=spec["name"],
                variety=spec["variety"],
                breeder=spec["breeder"],
                acquired_date=spec["acquired_date"],
                purchase_size_cm=spec["purchase_size_cm"],
                status=spec["status"],
                notes=spec["notes"],
                db_path=target_db,
            )
            created_koi_ids[spec["name"]] = kid
            for idx, (days_ago, length_cm, weight_g, note) in enumerate(spec["measurements"]):
                add_koi_measurement(
                    kid,
                    measured_at=(now - timedelta(days=days_ago)).strftime("%Y-%m-%d"),
                    length_cm=length_cm,
                    weight_g=weight_g,
                    photo_path=photo_file if idx == len(spec["measurements"]) - 1 else None,
                    notes=note,
                    db_path=target_db,
                )

        # 6. Two Health Treatments
        if not list_treatments(db_path=target_db):
            add_treatment(
                main_id,
                diagnosis_or_notes="Preventative spring gill fluke scrape showed minor Gyrodactylus.",
                koi_id=None,
                started_at=(now - timedelta(days=45)).strftime("%Y-%m-%dT11:00:00"),
                ended_at=(now - timedelta(days=38)).strftime("%Y-%m-%dT11:00:00"),
                treatment_name="Kusuri Fluke-M",
                dosage_per_1000l=2.6,
                total_dose_applied=calculate_dosage(DEFAULT_POND_VOLUME_LITRES, 2.6),
                dose_unit="g",
                db_path=target_db,
            )
            add_treatment(
                qt_id,
                diagnosis_or_notes="Prophylactic 0.3% tonic salt bath during new arrival quarantine.",
                koi_id=created_koi_ids.get("Hinomaru"),
                started_at=(now - timedelta(days=12)).strftime("%Y-%m-%dT10:00:00"),
                ended_at=None,
                treatment_name="PDV Pond Salt (0.3%)",
                dosage_per_1000l=3000.0,
                total_dose_applied=calculate_dosage(QUARANTINE_VOLUME_LITRES, 3000.0),
                dose_unit="g",
                db_path=target_db,
            )

    with db_session(target_db) as conn:
        counts = {
            "ponds": conn.execute("SELECT COUNT(*) FROM ponds").fetchone()[0],
            "water_tests": conn.execute("SELECT COUNT(*) FROM water_tests").fetchone()[0],
            "maintenance_tasks": conn.execute("SELECT COUNT(*) FROM maintenance_tasks").fetchone()[0],
            "maintenance_logs": conn.execute("SELECT COUNT(*) FROM maintenance_logs").fetchone()[0],
            "koi": conn.execute("SELECT COUNT(*) FROM koi").fetchone()[0],
            "koi_measurements": conn.execute("SELECT COUNT(*) FROM koi_measurements").fetchone()[0],
            "health_treatments": conn.execute("SELECT COUNT(*) FROM health_treatments").fetchone()[0],
        }
    return counts


if __name__ == "__main__":
    summary = seed_demo_data(DB_PATH)
    print(f"Seeded demo database at {DB_PATH}:")
    for table, count in summary.items():
        print(f"  - {table}: {count}")
