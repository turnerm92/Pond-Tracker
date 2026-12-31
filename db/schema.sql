PRAGMA foreign_keys = ON;
PRAGMA journal_mode = WAL;

-- 1. Ponds & Quarantine Vats
CREATE TABLE IF NOT EXISTS ponds (
    id              INTEGER PRIMARY KEY,
    name            TEXT NOT NULL UNIQUE,
    volume_litres   INTEGER NOT NULL CHECK (volume_litres > 0),
    surface_area_m2 REAL CHECK (surface_area_m2 IS NULL OR surface_area_m2 > 0),
    max_depth_m     REAL CHECK (max_depth_m IS NULL OR max_depth_m > 0),
    filter_system   TEXT,
    is_default      INTEGER NOT NULL DEFAULT 0 CHECK (is_default IN (0, 1)),
    notes           TEXT,
    created_at      TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%S', 'now'))
);

-- 2. Water Chemistry Logs
CREATE TABLE IF NOT EXISTS water_tests (
    id              INTEGER PRIMARY KEY,
    pond_id         INTEGER NOT NULL REFERENCES ponds(id) ON DELETE CASCADE,
    tested_at       TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%S', 'now')),
    time_of_day     TEXT NOT NULL DEFAULT 'OTHER' CHECK (time_of_day IN ('AM', 'PM', 'OTHER')),
    temp_c          REAL CHECK (temp_c IS NULL OR temp_c BETWEEN -2.0 AND 40.0),
    ph              REAL CHECK (ph IS NULL OR ph BETWEEN 4.0 AND 11.0),
    kh_dkh          REAL CHECK (kh_dkh IS NULL OR kh_dkh >= 0),
    gh_dgh          REAL CHECK (gh_dgh IS NULL OR gh_dgh >= 0),
    tan_mg_l        REAL CHECK (tan_mg_l IS NULL OR tan_mg_l >= 0),
    nh3_toxic_mg_l  REAL CHECK (nh3_toxic_mg_l IS NULL OR nh3_toxic_mg_l >= 0),
    nitrite_mg_l    REAL CHECK (nitrite_mg_l IS NULL OR nitrite_mg_l >= 0),
    nitrate_mg_l    REAL CHECK (nitrate_mg_l IS NULL OR nitrate_mg_l >= 0),
    phosphate_mg_l  REAL CHECK (phosphate_mg_l IS NULL OR phosphate_mg_l >= 0),
    salt_pct        REAL CHECK (salt_pct IS NULL OR salt_pct BETWEEN 0 AND 1.0),
    tds_ppm         REAL CHECK (tds_ppm IS NULL OR tds_ppm >= 0),
    do_mg_l         REAL CHECK (do_mg_l IS NULL OR do_mg_l >= 0),
    test_kit        TEXT DEFAULT 'NT Labs',
    notes           TEXT
);

CREATE INDEX IF NOT EXISTS idx_water_tests_pond_date
    ON water_tests (pond_id, tested_at DESC);

-- 3. Recurring Maintenance Schedules
CREATE TABLE IF NOT EXISTS maintenance_tasks (
    id              INTEGER PRIMARY KEY,
    pond_id         INTEGER NOT NULL REFERENCES ponds(id) ON DELETE CASCADE,
    name            TEXT NOT NULL,
    category        TEXT NOT NULL CHECK (
                        category IN ('water_change', 'filter', 'uv_bulb', 'equipment', 'test_kit', 'seasonal')
                    ),
    interval_days   INTEGER NOT NULL CHECK (interval_days > 0),
    last_done_at    TEXT,
    next_due_at     TEXT,
    is_active       INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1)),
    notes           TEXT
);

-- 4. Completed Maintenance & Event Markers (overlaid on Plotly charts)
CREATE TABLE IF NOT EXISTS maintenance_logs (
    id               INTEGER PRIMARY KEY,
    pond_id          INTEGER NOT NULL REFERENCES ponds(id) ON DELETE CASCADE,
    task_id          INTEGER REFERENCES maintenance_tasks(id) ON DELETE SET NULL,
    logged_at        TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%S', 'now')),
    category         TEXT NOT NULL CHECK (
                         category IN ('water_change', 'filter', 'uv_bulb', 'equipment', 'test_kit', 'seasonal', 'other')
                     ),
    water_change_pct REAL CHECK (water_change_pct IS NULL OR water_change_pct BETWEEN 0 AND 100),
    dechlorinator_ml REAL CHECK (dechlorinator_ml IS NULL OR dechlorinator_ml >= 0),
    notes            TEXT
);

CREATE INDEX IF NOT EXISTS idx_maintenance_logs_pond_date
    ON maintenance_logs (pond_id, logged_at DESC);

-- 5. Individual Koi Roster
CREATE TABLE IF NOT EXISTS koi (
    id               INTEGER PRIMARY KEY,
    pond_id          INTEGER NOT NULL REFERENCES ponds(id) ON DELETE CASCADE,
    name             TEXT NOT NULL,
    variety          TEXT NOT NULL,
    breeder          TEXT,
    acquired_date    TEXT,
    purchase_size_cm REAL CHECK (purchase_size_cm IS NULL OR purchase_size_cm > 0),
    status           TEXT NOT NULL DEFAULT 'active' CHECK (
                         status IN ('active', 'quarantine', 'rehomed', 'deceased')
                     ),
    notes            TEXT,
    created_at       TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%S', 'now'))
);

-- 6. Koi Growth & Photo Timeline
CREATE TABLE IF NOT EXISTS koi_measurements (
    id          INTEGER PRIMARY KEY,
    koi_id      INTEGER NOT NULL REFERENCES koi(id) ON DELETE CASCADE,
    measured_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%d', 'now')),
    length_cm   REAL CHECK (length_cm IS NULL OR length_cm > 0),
    weight_g    REAL CHECK (weight_g IS NULL OR weight_g > 0),
    photo_path  TEXT,
    notes       TEXT
);

CREATE INDEX IF NOT EXISTS idx_koi_measurements_koi_date
    ON koi_measurements (koi_id, measured_at DESC);

-- 7. Health Observations & Pond/Fish Treatments
CREATE TABLE IF NOT EXISTS health_treatments (
    id                 INTEGER PRIMARY KEY,
    pond_id            INTEGER NOT NULL REFERENCES ponds(id) ON DELETE CASCADE,
    koi_id             INTEGER REFERENCES koi(id) ON DELETE SET NULL,
    started_at         TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%S', 'now')),
    ended_at           TEXT,
    diagnosis_or_notes TEXT NOT NULL,
    treatment_name     TEXT,
    dosage_per_1000l   REAL CHECK (dosage_per_1000l IS NULL OR dosage_per_1000l >= 0),
    total_dose_applied REAL CHECK (total_dose_applied IS NULL OR total_dose_applied >= 0),
    dose_unit          TEXT
);

CREATE INDEX IF NOT EXISTS idx_health_treatments_pond_date
    ON health_treatments (pond_id, started_at DESC);

-- 8. Daily Feeding Log
CREATE TABLE IF NOT EXISTS feeding_logs (
    id             INTEGER PRIMARY KEY,
    pond_id        INTEGER NOT NULL REFERENCES ponds(id) ON DELETE CASCADE,
    fed_at         TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%S', 'now')),
    food_type      TEXT NOT NULL CHECK (
                       food_type IN ('wheatgerm', 'staple', 'growth', 'colour', 'medicated', 'treats')
                   ),
    grams          REAL CHECK (grams IS NULL OR grams >= 0),
    water_temp_c   REAL CHECK (water_temp_c IS NULL OR water_temp_c BETWEEN -2.0 AND 40.0),
    appetite_score INTEGER CHECK (appetite_score IS NULL OR appetite_score BETWEEN 1 AND 5),
    notes          TEXT
);

CREATE INDEX IF NOT EXISTS idx_feeding_logs_pond_date
    ON feeding_logs (pond_id, fed_at DESC);

-- View: Active Maintenance Tasks Ordered by Urgency
CREATE VIEW IF NOT EXISTS v_maintenance_due AS
SELECT
    t.id,
    t.pond_id,
    p.name AS pond_name,
    t.name AS task_name,
    t.category,
    t.interval_days,
    t.last_done_at,
    t.next_due_at,
    CAST(julianday(t.next_due_at) - julianday('now', 'localtime') AS INTEGER) AS days_until_due
FROM maintenance_tasks t
JOIN ponds p ON p.id = t.pond_id
WHERE t.is_active = 1
ORDER BY t.next_due_at ASC;
