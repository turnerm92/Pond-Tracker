from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping, Sequence

from app.config import (
    DO_CRITICAL_MAX,
    DO_MIN_SAFE,
    KH_MIN_SAFE,
    NH3_CAUTION_MAX,
    NH3_DANGER_MAX,
    NH3_SAFE_MAX,
    NITRITE_ALERT_MIN,
    PHOSPHATE_ALERT_MIN,
    PHOSPHATE_CAUTION_MIN,
    PH_DAILY_SWING_ALERT,
)


@dataclass(frozen=True)
class NH3Result:
    nh3_toxic_mg_l: float
    unionized_fraction: float
    pka: float
    tier: str  # "Safe", "Caution", "Danger", "Lethal"
    color: str  # Quasar / Tailwind semantic colour name
    message: str


@dataclass(frozen=True)
class Alert:
    code: str
    severity: str  # "warning" | "critical"
    title: str
    detail: str


@dataclass(frozen=True)
class FeedingGuidance:
    mode: str
    summary: str
    detail: str
    badge_color: str
    icon: str


@dataclass(frozen=True)
class KPIStatus:
    label: str
    color: str  # "emerald" | "amber" | "red" | "sky" | "slate"


def _get(record: Mapping[str, Any] | Any, key: str, default: Any = None) -> Any:
    if record is None:
        return default
    if isinstance(record, Mapping):
        return record.get(key, default)
    try:
        return record[key]
    except (KeyError, IndexError, TypeError):
        return getattr(record, key, default)


def calculate_nh3(tan_mg_l: float, ph: float, temp_c: float) -> NH3Result:
    """Compute un-ionized toxic ammonia (NH3) via Emerson et al. (1975).

    Formula:
        pKa = 0.09018 + 2729.92 / (temp_c + 273.15)
        fraction = 1 / (1 + 10 ** (pKa - ph))
        nh3_toxic_mg_l = tan_mg_l * fraction
    """
    if tan_mg_l < 0:
        raise ValueError("tan_mg_l must be >= 0")

    pka = 0.09018 + 2729.92 / (temp_c + 273.15)
    fraction = 1.0 / (1.0 + 10.0 ** (pka - ph))
    nh3_toxic = max(0.0, tan_mg_l * fraction)

    if nh3_toxic < NH3_SAFE_MAX:
        tier = "Safe"
        color = "emerald"
        message = "Un-ionized NH3 is within safe koi levels (< 0.02 mg/L)."
    elif nh3_toxic < NH3_CAUTION_MAX:
        tier = "Caution"
        color = "amber"
        message = "Elevated NH3 (0.02–0.05 mg/L): reduce feeding and prepare a partial water change."
    elif nh3_toxic < NH3_DANGER_MAX:
        tier = "Danger"
        color = "orange"
        message = "Dangerous NH3 (0.05–0.20 mg/L): stop feeding, perform water change, bind ammonia."
    else:
        tier = "Lethal"
        color = "red"
        message = "Lethal NH3 (>= 0.20 mg/L): emergency water change and ammonia binder required now."

    return NH3Result(
        nh3_toxic_mg_l=nh3_toxic,
        unionized_fraction=fraction,
        pka=pka,
        tier=tier,
        color=color,
        message=message,
    )


def evaluate_alerts(
    latest_test: Mapping[str, Any] | Any | None,
    same_day_tests: Sequence[Mapping[str, Any] | Any] | None = None,
) -> list[Alert]:
    """Evaluate active water-chemistry safety alerts for a pond."""
    alerts: list[Alert] = []
    if latest_test is None:
        return alerts

    nh3 = _get(latest_test, "nh3_toxic_mg_l")
    tan = _get(latest_test, "tan_mg_l")
    ph = _get(latest_test, "ph")
    temp_c = _get(latest_test, "temp_c")

    if nh3 is None and tan is not None and ph is not None and temp_c is not None:
        nh3 = calculate_nh3(float(tan), float(ph), float(temp_c)).nh3_toxic_mg_l

    if nh3 is not None and float(nh3) >= NH3_SAFE_MAX:
        nh3_val = float(nh3)
        if nh3_val >= NH3_DANGER_MAX:
            alerts.append(
                Alert(
                    code="nh3_lethal",
                    severity="critical",
                    title=f"Lethal Toxic NH3 ({nh3_val:.3f} mg/L)",
                    detail="Un-ionized ammonia is >= 0.20 mg/L. Perform an immediate dechlorinated water change and dose an ammonia binder.",
                )
            )
        elif nh3_val >= NH3_CAUTION_MAX:
            alerts.append(
                Alert(
                    code="nh3_danger",
                    severity="critical",
                    title=f"Danger: Toxic NH3 ({nh3_val:.3f} mg/L)",
                    detail="Un-ionized ammonia is 0.05–0.20 mg/L. Halt feeding, check biofilter, and carry out a 20–25% water change.",
                )
            )
        else:
            alerts.append(
                Alert(
                    code="nh3_caution",
                    severity="warning",
                    title=f"Caution: Elevated Toxic NH3 ({nh3_val:.3f} mg/L)",
                    detail="Un-ionized ammonia is 0.02–0.05 mg/L. Cut back feeding and schedule a 10–15% water change.",
                )
            )

    kh = _get(latest_test, "kh_dkh")
    if kh is not None and float(kh) < KH_MIN_SAFE:
        kh_val = float(kh)
        severity = "critical" if kh_val < 2.0 else "warning"
        alerts.append(
            Alert(
                code="kh_low",
                severity=severity,
                title=f"pH Crash Risk: Low KH ({kh_val:.1f} dKH)",
                detail=f"Carbonate hardness is below {KH_MIN_SAFE:.1f} dKH. Buffer gradually with sodium bicarbonate or a water change to stabilise pH.",
            )
        )

    nitrite = _get(latest_test, "nitrite_mg_l")
    if nitrite is not None and float(nitrite) >= NITRITE_ALERT_MIN:
        ni_val = float(nitrite)
        severity = "critical" if ni_val >= 0.5 else "warning"
        alerts.append(
            Alert(
                code="nitrite_high",
                severity=severity,
                title=f"Elevated Nitrite ({ni_val:.2f} mg/L)",
                detail=f"Nitrite is >= {NITRITE_ALERT_MIN:.2f} mg/L. Reduce feeding, check biological filtration, and consider partial water change.",
            )
        )

    phosphate = _get(latest_test, "phosphate_mg_l")
    if phosphate is not None and float(phosphate) >= PHOSPHATE_ALERT_MIN:
        po4_val = float(phosphate)
        alerts.append(
            Alert(
                code="phosphate_high",
                severity="warning",
                title=f"Elevated Phosphate ({po4_val:.2f} mg/L)",
                detail=(
                    f"Phosphate (PO4) is >= {PHOSPHATE_ALERT_MIN:.1f} mg/L, increasing blanket weed and green-water algae risk. "
                    "Remove bottom sludge, check tap-water PO4, increase partial water changes, or run a pond phosphate binder."
                ),
            )
        )

    do_val_raw = _get(latest_test, "do_mg_l")
    if do_val_raw is not None and float(do_val_raw) < DO_MIN_SAFE:
        do_val = float(do_val_raw)
        if do_val <= DO_CRITICAL_MAX:
            do_disp = "<0.2" if abs(do_val) < 1e-9 else f"{do_val:.1f}"
            alerts.append(
                Alert(
                    code="do_critical",
                    severity="critical",
                    title=f"Critical Low Oxygen ({do_disp} mg/L)",
                    detail=(
                        f"Dissolved oxygen is <= {DO_CRITICAL_MAX:.1f} mg/L. "
                        "Maximise aeration immediately, stop feeding, and check air pumps, waterfalls, and pond temperature."
                    ),
                )
            )
        else:
            alerts.append(
                Alert(
                    code="do_low",
                    severity="warning",
                    title=f"Low Dissolved Oxygen ({do_val:.1f} mg/L)",
                    detail=(
                        f"Dissolved oxygen is below {DO_MIN_SAFE:.1f} mg/L. "
                        "Increase aeration, cut back heavy feeding, and check warm-weather or overnight algae oxygen demand."
                    ),
                )
            )

    # Same-day AM vs PM pH swing check
    if same_day_tests:
        by_day: dict[str, dict[str, list[float]]] = {}
        for row in same_day_tests:
            row_ph = _get(row, "ph")
            tested_at = _get(row, "tested_at")
            tod = _get(row, "time_of_day")
            if row_ph is None or not tested_at or tod not in ("AM", "PM"):
                continue
            day_key = str(tested_at)[:10]
            bucket = by_day.setdefault(day_key, {"AM": [], "PM": []})
            bucket[tod].append(float(row_ph))

        # Check most recent date with both AM and PM readings
        for day_key in sorted(by_day.keys(), reverse=True):
            am_vals = by_day[day_key]["AM"]
            pm_vals = by_day[day_key]["PM"]
            if am_vals and pm_vals:
                swing = max(abs(p - a) for a in am_vals for p in pm_vals)
                if swing >= PH_DAILY_SWING_ALERT:
                    alerts.append(
                        Alert(
                            code="ph_swing",
                            severity="warning",
                            title=f"Large Same-Day pH Swing ({swing:.2f} on {day_key})",
                            detail=f"AM vs PM pH shifted by >= {PH_DAILY_SWING_ALERT:.1f}. Check KH buffering and algae photosynthesis.",
                        )
                    )
                break

    return alerts


def get_feeding_guidance(temp_c: float | None) -> FeedingGuidance:
    """Return temperature-driven seasonal feeding guidance for koi."""
    if temp_c is None:
        return FeedingGuidance(
            mode="No Temperature Reading",
            summary="Log water temperature for feeding advice",
            detail="Record today's pond temperature (°C) to unlock seasonal koi feeding guidance.",
            badge_color="slate",
            icon="thermostat",
        )

    if temp_c < 8.0:
        return FeedingGuidance(
            mode="Winter Dormancy — Do Not Feed",
            summary=f"{temp_c:.1f}°C · Stop all feeding",
            detail="Below 8°C koi digestion shuts down. Do not feed; keep an ice-free gas-exchange area open.",
            badge_color="sky",
            icon="ac_unit",
        )
    if temp_c < 14.0:
        return FeedingGuidance(
            mode="Wheatgerm / Low-Protein Mode",
            summary=f"{temp_c:.1f}°C · Light feeds only",
            detail="8–13.9°C: Feed easily digestible wheatgerm pellets once daily in small amounts cleared within 5 minutes.",
            badge_color="teal",
            icon="eco",
        )
    if temp_c <= 24.0:
        return FeedingGuidance(
            mode="Staple / Growth Mode",
            summary=f"{temp_c:.1f}°C · Active metabolism",
            detail="14–24°C: Ideal temperature for staple, colour, or high-protein growth feed (2–4 small feeds/day).",
            badge_color="emerald",
            icon="restaurant",
        )
    return FeedingGuidance(
        mode="High-Temp Caution",
        summary=f"{temp_c:.1f}°C · Check dissolved oxygen & increase aeration",
        detail="Above 24°C dissolved oxygen drops rapidly. Maximise aeration, monitor DO, and cut back heavy feeding.",
        badge_color="amber",
        icon="wb_sunny",
    )


def calculate_dosage(volume_litres: float, dosage_per_1000l: float) -> float:
    """Calculate total pond treatment dose from pond volume and rate per 1,000 L."""
    if volume_litres <= 0:
        raise ValueError("volume_litres must be > 0")
    if dosage_per_1000l < 0:
        raise ValueError("dosage_per_1000l must be >= 0")
    return round((volume_litres / 1000.0) * dosage_per_1000l, 2)


def get_temp_status(temp_c: float | None) -> KPIStatus:
    if temp_c is None:
        return KPIStatus("No data", "slate")
    if temp_c < 8.0:
        return KPIStatus("Dormant", "sky")
    if temp_c < 14.0:
        return KPIStatus("Cool", "teal")
    if temp_c <= 24.0:
        return KPIStatus("Ideal", "emerald")
    return KPIStatus("Warm", "amber")


def get_ph_status(ph: float | None) -> KPIStatus:
    if ph is None:
        return KPIStatus("No data", "slate")
    if 7.0 <= ph <= 8.2:
        return KPIStatus("Ideal", "emerald")
    if 6.5 <= ph <= 8.5:
        return KPIStatus("Caution", "amber")
    return KPIStatus("Alert", "red")


def get_kh_status(kh_dkh: float | None) -> KPIStatus:
    if kh_dkh is None:
        return KPIStatus("No data", "slate")
    if kh_dkh >= KH_MIN_SAFE:
        return KPIStatus("Buffered", "emerald")
    if kh_dkh >= 2.0:
        return KPIStatus("Low KH", "amber")
    return KPIStatus("Crash Risk", "red")


def get_nh3_status(nh3_toxic_mg_l: float | None) -> KPIStatus:
    if nh3_toxic_mg_l is None:
        return KPIStatus("No data", "slate")
    if nh3_toxic_mg_l < NH3_SAFE_MAX:
        return KPIStatus("Safe", "emerald")
    if nh3_toxic_mg_l < NH3_CAUTION_MAX:
        return KPIStatus("Caution", "amber")
    if nh3_toxic_mg_l < NH3_DANGER_MAX:
        return KPIStatus("Danger", "orange")
    return KPIStatus("Lethal", "red")


def get_nitrite_status(nitrite_mg_l: float | None) -> KPIStatus:
    if nitrite_mg_l is None:
        return KPIStatus("No data", "slate")
    if nitrite_mg_l < NITRITE_ALERT_MIN:
        return KPIStatus("Safe", "emerald")
    if nitrite_mg_l < 0.5:
        return KPIStatus("Caution", "amber")
    return KPIStatus("Danger", "red")


def get_phosphate_status(phosphate_mg_l: float | None) -> KPIStatus:
    if phosphate_mg_l is None:
        return KPIStatus("No data", "slate")
    if phosphate_mg_l < PHOSPHATE_CAUTION_MIN:
        return KPIStatus("Ideal", "emerald")
    if phosphate_mg_l < PHOSPHATE_ALERT_MIN:
        return KPIStatus("Watch", "amber")
    return KPIStatus("High", "orange")


def get_do_status(do_mg_l: float | None) -> KPIStatus:
    if do_mg_l is None:
        return KPIStatus("No data", "slate")
    if do_mg_l >= DO_MIN_SAFE:
        return KPIStatus("Healthy", "emerald")
    if do_mg_l > DO_CRITICAL_MAX:
        return KPIStatus("Low", "amber")
    return KPIStatus("Critical", "red")
