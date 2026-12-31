from __future__ import annotations

import pytest

from app.chemistry import (
    calculate_dosage,
    calculate_nh3,
    evaluate_alerts,
    get_do_status,
    get_feeding_guidance,
    get_phosphate_status,
)


def test_emerson_1975_reference_points() -> None:
    # Emerson et al. (1975) reference: pH 8.0 at 25°C -> ~5.38% un-ionized NH3
    res_25 = calculate_nh3(tan_mg_l=1.0, ph=8.0, temp_c=25.0)
    assert res_25.unionized_fraction == pytest.approx(0.0537, abs=0.001)
    assert res_25.nh3_toxic_mg_l == pytest.approx(0.0537, abs=0.001)
    assert res_25.tier == "Danger"

    # pH 7.0 at 20°C -> ~0.40% un-ionized NH3
    res_20_ph7 = calculate_nh3(tan_mg_l=1.0, ph=7.0, temp_c=20.0)
    assert res_20_ph7.unionized_fraction == pytest.approx(0.00397, abs=0.0005)
    assert res_20_ph7.tier == "Safe"

    # pH 8.5 at 20°C -> ~11.16% un-ionized NH3
    res_20_ph85 = calculate_nh3(tan_mg_l=1.0, ph=8.5, temp_c=20.0)
    assert res_20_ph85.unionized_fraction == pytest.approx(0.1116, abs=0.002)

    # Zero TAN -> zero toxic NH3
    res_zero = calculate_nh3(tan_mg_l=0.0, ph=8.5, temp_c=25.0)
    assert res_zero.nh3_toxic_mg_l == 0.0
    assert res_zero.tier == "Safe"


def test_nh3_risk_tiers() -> None:
    # Safe: < 0.02 mg/L
    safe = calculate_nh3(tan_mg_l=0.25, ph=7.8, temp_c=18.0)
    assert safe.nh3_toxic_mg_l < 0.02
    assert safe.tier == "Safe"

    # Caution: 0.02 - 0.05 mg/L
    caution = calculate_nh3(tan_mg_l=0.5, ph=8.2, temp_c=19.5)
    assert 0.02 <= caution.nh3_toxic_mg_l < 0.05
    assert caution.tier == "Caution"

    # Danger: 0.05 - 0.20 mg/L
    danger = calculate_nh3(tan_mg_l=1.5, ph=8.2, temp_c=22.0)
    assert 0.05 <= danger.nh3_toxic_mg_l < 0.20
    assert danger.tier == "Danger"

    # Lethal: >= 0.20 mg/L
    lethal = calculate_nh3(tan_mg_l=2.0, ph=8.6, temp_c=25.0)
    assert lethal.nh3_toxic_mg_l >= 0.20
    assert lethal.tier == "Lethal"

    with pytest.raises(ValueError):
        calculate_nh3(tan_mg_l=-0.1, ph=7.8, temp_c=18.0)


def test_evaluate_alerts_kh_nitrite_and_nh3() -> None:
    # Safe reading produces zero alerts
    safe_test = {
        "tested_at": "2026-06-15T09:00:00",
        "time_of_day": "AM",
        "temp_c": 18.0,
        "ph": 7.8,
        "kh_dkh": 5.0,
        "tan_mg_l": 0.0,
        "nh3_toxic_mg_l": 0.0,
        "nitrite_mg_l": 0.0,
    }
    assert evaluate_alerts(safe_test) == []

    # Low KH (< 4.0), high nitrite (>= 0.25), high phosphate (>= 1.0), and Caution NH3
    risky_test = {
        "tested_at": "2026-06-15T18:00:00",
        "time_of_day": "PM",
        "temp_c": 20.0,
        "ph": 8.2,
        "kh_dkh": 3.5,
        "tan_mg_l": 0.5,
        "nh3_toxic_mg_l": 0.036,
        "nitrite_mg_l": 0.25,
        "phosphate_mg_l": 1.5,
    }
    alerts = evaluate_alerts(risky_test)
    codes = {a.code for a in alerts}
    assert "kh_low" in codes
    assert "nitrite_high" in codes
    assert "nh3_caution" in codes
    assert "phosphate_high" in codes
    po4_alert = next(a for a in alerts if a.code == "phosphate_high")
    assert po4_alert.severity == "warning"

    # Phosphate below 1.0 mg/L does not trigger an alert
    moderate_po4 = dict(safe_test, phosphate_mg_l=0.5)
    assert evaluate_alerts(moderate_po4) == []


def test_phosphate_kpi_status() -> None:
    assert get_phosphate_status(None).label == "No data"
    assert get_phosphate_status(0.0).label == "Ideal"
    assert get_phosphate_status(0.0).color == "emerald"
    assert get_phosphate_status(0.25).label == "Ideal"
    assert get_phosphate_status(0.5).label == "Watch"
    assert get_phosphate_status(0.5).color == "amber"
    assert get_phosphate_status(1.0).label == "High"
    assert get_phosphate_status(1.0).color == "orange"
    assert get_phosphate_status(5.0).label == "High"


def test_oxygen_alerts_and_kpi_status() -> None:
    assert get_do_status(None).label == "No data"
    assert get_do_status(8.0).label == "Healthy"
    assert get_do_status(8.0).color == "emerald"
    assert get_do_status(6.0).label == "Healthy"
    assert get_do_status(5.0).label == "Low"
    assert get_do_status(5.0).color == "amber"
    assert get_do_status(4.0).label == "Critical"
    assert get_do_status(4.0).color == "red"
    assert get_do_status(2.0).label == "Critical"
    assert get_do_status(0.0).label == "Critical"

    base = {
        "tested_at": "2026-06-15T18:00:00",
        "time_of_day": "PM",
        "temp_c": 22.0,
        "ph": 7.8,
        "kh_dkh": 5.0,
        "tan_mg_l": 0.0,
        "nh3_toxic_mg_l": 0.0,
        "nitrite_mg_l": 0.0,
    }
    assert evaluate_alerts(dict(base, do_mg_l=8.0)) == []

    low_alerts = evaluate_alerts(dict(base, do_mg_l=5.0))
    assert len(low_alerts) == 1
    assert low_alerts[0].code == "do_low"
    assert low_alerts[0].severity == "warning"

    crit_alerts = evaluate_alerts(dict(base, do_mg_l=4.0))
    assert len(crit_alerts) == 1
    assert crit_alerts[0].code == "do_critical"
    assert crit_alerts[0].severity == "critical"

    zero_alerts = evaluate_alerts(dict(base, do_mg_l=0.0))
    assert len(zero_alerts) == 1
    assert "<0.2 mg/L" in zero_alerts[0].title


def test_evaluate_alerts_same_day_ph_swing() -> None:
    latest = {
        "tested_at": "2026-06-15T18:00:00",
        "time_of_day": "PM",
        "temp_c": 19.0,
        "ph": 8.1,
        "kh_dkh": 5.0,
        "tan_mg_l": 0.0,
        "nh3_toxic_mg_l": 0.0,
        "nitrite_mg_l": 0.0,
    }
    # 0.5 swing on same day -> alert
    same_day_big = [
        {"tested_at": "2026-06-15T07:30:00", "time_of_day": "AM", "ph": 7.6},
        latest,
    ]
    alerts_big = evaluate_alerts(latest, same_day_big)
    assert any(a.code == "ph_swing" for a in alerts_big)

    # 0.3 swing on same day -> no alert
    same_day_small = [
        {"tested_at": "2026-06-15T07:30:00", "time_of_day": "AM", "ph": 7.8},
        latest,
    ]
    alerts_small = evaluate_alerts(latest, same_day_small)
    assert not any(a.code == "ph_swing" for a in alerts_small)

    # Different dates -> no same-day swing alert
    diff_day = [
        {"tested_at": "2026-06-14T07:30:00", "time_of_day": "AM", "ph": 7.2},
        latest,
    ]
    alerts_diff = evaluate_alerts(latest, diff_day)
    assert not any(a.code == "ph_swing" for a in alerts_diff)


def test_seasonal_feeding_guidance() -> None:
    assert "No Temperature" in get_feeding_guidance(None).mode
    assert "Winter Dormancy" in get_feeding_guidance(6.5).mode
    assert "Wheatgerm" in get_feeding_guidance(8.0).mode
    assert "Wheatgerm" in get_feeding_guidance(13.9).mode
    assert "Staple / Growth" in get_feeding_guidance(14.0).mode
    assert "Staple / Growth" in get_feeding_guidance(24.0).mode
    assert "High-Temp Caution" in get_feeding_guidance(25.2).mode


def test_calculate_dosage() -> None:
    assert calculate_dosage(10000, 2.6) == 26.0
    assert calculate_dosage(1000, 15.0) == 15.0
    assert calculate_dosage(5500, 10.0) == 55.0
    assert calculate_dosage(10000, 0.0) == 0.0

    with pytest.raises(ValueError):
        calculate_dosage(0, 10.0)
    with pytest.raises(ValueError):
        calculate_dosage(10000, -1.0)
