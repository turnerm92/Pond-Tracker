from __future__ import annotations

from typing import Any

from nicegui import ui

from app.chemistry import (
    evaluate_alerts,
    get_do_status,
    get_feeding_guidance,
    get_kh_status,
    get_nh3_status,
    get_nitrite_status,
    get_ph_status,
    get_phosphate_status,
    get_temp_status,
)
from app.components.layout import page_shell
from app.db import (
    complete_maintenance_task,
    get_latest_water_test,
    get_same_day_water_tests,
    list_maintenance_due,
)

BADGE_CLASSES = {
    "emerald": "bg-emerald-100 text-emerald-800 border border-emerald-200",
    "teal": "bg-teal-100 text-teal-800 border border-teal-200",
    "sky": "bg-sky-100 text-sky-800 border border-sky-200",
    "amber": "bg-amber-100 text-amber-900 border border-amber-200",
    "orange": "bg-orange-100 text-orange-900 border border-orange-200",
    "red": "bg-red-100 text-red-800 border border-red-200",
    "slate": "bg-slate-100 text-slate-600 border border-slate-200",
}

BANNER_CLASSES = {
    "emerald": "bg-emerald-50 border-emerald-200 text-emerald-950",
    "teal": "bg-teal-50 border-teal-200 text-teal-950",
    "sky": "bg-sky-50 border-sky-200 text-sky-950",
    "amber": "bg-amber-50 border-amber-300 text-amber-950",
    "red": "bg-red-50 border-red-300 text-red-950",
    "slate": "bg-slate-50 border-slate-200 text-slate-800",
}


def _kpi_card(title: str, value: str, unit: str, status_label: str, color: str) -> None:
    badge_cls = BADGE_CLASSES.get(color, BADGE_CLASSES["slate"])
    with ui.card().props("flat bordered").classes(
        "w-full p-3.5 bg-white border-slate-200 rounded-xl gap-2 min-w-0"
    ):
        with ui.row().classes("w-full items-center justify-between gap-1 no-wrap"):
            ui.label(title).classes("text-xs font-semibold uppercase tracking-wide text-slate-500 truncate")
            ui.label(status_label).classes(
                f"text-[11px] font-semibold px-2 py-0.5 rounded-full shrink-0 {badge_cls}"
            )
        with ui.row().classes("items-baseline gap-1"):
            ui.label(value).classes("text-2xl font-bold text-slate-900 leading-none")
            if unit:
                ui.label(unit).classes("text-xs font-medium text-slate-500")


def _due_badge(days_until_due: int | None) -> tuple[str, str]:
    if days_until_due is None:
        return ("Scheduled", BADGE_CLASSES["slate"])
    if days_until_due < 0:
        return (f"Overdue {abs(days_until_due)}d", BADGE_CLASSES["red"])
    if days_until_due == 0:
        return ("Due today", BADGE_CLASSES["amber"])
    if days_until_due <= 3:
        return (f"Due in {days_until_due}d", BADGE_CLASSES["amber"])
    return (f"In {days_until_due}d", BADGE_CLASSES["teal"])


@ui.page("/")
def dashboard_page() -> None:
    with page_shell("/", "Pond Overview") as pond:
        if pond is None:
            with ui.card().classes("w-full p-6 bg-white"):
                ui.label("No ponds configured yet.").classes("text-lg font-semibold")
                ui.label("Run `uv run python db/seed_demo.py` to create demo ponds.").classes(
                    "text-sm text-slate-500"
                )
            return

        pond_id = int(pond["id"])
        latest = get_latest_water_test(pond_id)
        same_day = (
            get_same_day_water_tests(pond_id, latest["tested_at"])
            if latest and latest.get("tested_at")
            else []
        )
        alerts = evaluate_alerts(latest, same_day)
        feeding = get_feeding_guidance(
            float(latest["temp_c"]) if latest and latest.get("temp_c") is not None else None
        )

        # 1. Active Alerts Banner
        if alerts:
            with ui.column().classes("w-full gap-2"):
                for alert in alerts:
                    is_crit = alert.severity == "critical"
                    cls = BANNER_CLASSES["red"] if is_crit else BANNER_CLASSES["amber"]
                    icon_name = "error" if is_crit else "warning"
                    icon_cls = "text-red-600" if is_crit else "text-amber-600"
                    with ui.card().props("flat bordered").classes(
                        f"w-full p-3.5 rounded-xl border {cls}"
                    ):
                        with ui.row().classes("w-full items-start gap-3 no-wrap"):
                            ui.icon(icon_name, size="22px").classes(f"{icon_cls} shrink-0 mt-0.5")
                            with ui.column().classes("gap-0.5 min-w-0"):
                                ui.label(alert.title).classes("text-sm font-bold leading-snug")
                                ui.label(alert.detail).classes("text-xs opacity-90 leading-relaxed")
        elif latest is not None:
            with ui.card().props("flat bordered").classes(
                f"w-full p-3.5 rounded-xl border {BANNER_CLASSES['emerald']}"
            ):
                with ui.row().classes("items-center gap-2.5"):
                    ui.icon("check_circle", size="20px").classes("text-emerald-600 shrink-0")
                    ui.label("All latest water chemistry checks are within safe koi bounds.").classes(
                        "text-sm font-medium"
                    )

        # 2. Seasonal Feeding Guidance Banner
        feed_cls = BANNER_CLASSES.get(feeding.badge_color, BANNER_CLASSES["slate"])
        with ui.card().props("flat bordered").classes(
            f"w-full p-3.5 rounded-xl border {feed_cls}"
        ):
            with ui.row().classes("w-full items-start gap-3 no-wrap"):
                ui.icon(feeding.icon, size="24px").classes("shrink-0 mt-0.5 opacity-80")
                with ui.column().classes("gap-0.5 min-w-0"):
                    with ui.row().classes("items-center gap-2 flex-wrap"):
                        ui.label("Seasonal Feeding:").classes(
                            "text-xs font-semibold uppercase tracking-wide opacity-75"
                        )
                        ui.label(feeding.mode).classes("text-sm font-bold")
                    ui.label(feeding.detail).classes("text-xs opacity-90 leading-relaxed")

        # 3. Latest Water Chemistry KPIs
        with ui.row().classes("w-full items-center justify-between flex-wrap gap-2 mt-1"):
            with ui.column().classes("gap-0"):
                ui.label("Latest Water Parameters").classes("text-base font-bold text-slate-900")
                if latest:
                    ts_display = str(latest["tested_at"])[:16].replace("T", " ")
                    ui.label(
                        f"Last tested {ts_display} ({latest.get('time_of_day', 'OTHER')}) · {latest.get('test_kit') or 'Test Kit'}"
                    ).classes("text-xs text-slate-500")
                else:
                    ui.label("No water tests recorded for this pond yet.").classes(
                        "text-xs text-slate-500"
                    )

            ui.button(
                "Log Water Test",
                icon="science",
                on_click=lambda: ui.navigate.to("/test"),
            ).props("color=primary unelevated").classes("min-h-[44px] px-4 rounded-lg")

        temp_val = float(latest["temp_c"]) if latest and latest.get("temp_c") is not None else None
        ph_val = float(latest["ph"]) if latest and latest.get("ph") is not None else None
        kh_val = float(latest["kh_dkh"]) if latest and latest.get("kh_dkh") is not None else None
        nh3_val = (
            float(latest["nh3_toxic_mg_l"])
            if latest and latest.get("nh3_toxic_mg_l") is not None
            else None
        )
        nitrite_val = (
            float(latest["nitrite_mg_l"])
            if latest and latest.get("nitrite_mg_l") is not None
            else None
        )
        phosphate_val = (
            float(latest["phosphate_mg_l"])
            if latest and latest.get("phosphate_mg_l") is not None
            else None
        )
        do_val = (
            float(latest["do_mg_l"])
            if latest and latest.get("do_mg_l") is not None
            else None
        )

        temp_st = get_temp_status(temp_val)
        ph_st = get_ph_status(ph_val)
        kh_st = get_kh_status(kh_val)
        nh3_st = get_nh3_status(nh3_val)
        ni_st = get_nitrite_status(nitrite_val)
        po4_st = get_phosphate_status(phosphate_val)
        do_st = get_do_status(do_val)

        with ui.element("div").classes(
            "grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-4 gap-3 w-full"
        ):
            _kpi_card(
                "Temp",
                f"{temp_val:.1f}" if temp_val is not None else "—",
                "°C",
                temp_st.label,
                temp_st.color,
            )
            _kpi_card(
                "pH",
                f"{ph_val:.1f}" if ph_val is not None else "—",
                "",
                ph_st.label,
                ph_st.color,
            )
            _kpi_card(
                "KH",
                f"{kh_val:.1f}" if kh_val is not None else "—",
                "dKH",
                kh_st.label,
                kh_st.color,
            )
            _kpi_card(
                "Toxic NH3",
                f"{nh3_val:.4f}" if nh3_val is not None else "—",
                "mg/L",
                nh3_st.label,
                nh3_st.color,
            )
            _kpi_card(
                "Nitrite",
                f"{nitrite_val:.2f}" if nitrite_val is not None else "—",
                "mg/L",
                ni_st.label,
                ni_st.color,
            )
            po4_display = (
                "<0.1"
                if phosphate_val is not None and abs(phosphate_val) < 1e-9
                else (f"{phosphate_val:.2f}" if phosphate_val is not None else "—")
            )
            _kpi_card(
                "Phosphate",
                po4_display,
                "mg/L",
                po4_st.label,
                po4_st.color,
            )
            do_display = (
                "<0.2"
                if do_val is not None and abs(do_val) < 1e-9
                else (f"{do_val:.1f}" if do_val is not None else "—")
            )
            _kpi_card(
                "Oxygen (O2)",
                do_display,
                "mg/L",
                do_st.label,
                do_st.color,
            )

        # 4. Top 3 Upcoming / Overdue Maintenance Chores
        with ui.row().classes("w-full items-center justify-between flex-wrap gap-2 mt-2"):
            ui.label("Upcoming Maintenance").classes("text-base font-bold text-slate-900")
            ui.button(
                "All Chores",
                icon="arrow_forward",
                on_click=lambda: ui.navigate.to("/maintenance"),
            ).props("flat color=primary dense").classes("min-h-[44px] px-3")

        @ui.refreshable
        def render_top_chores() -> None:
            chores = list_maintenance_due(pond_id=pond_id, limit=3)
            if not chores:
                with ui.card().props("flat bordered").classes(
                    "w-full p-4 bg-white border-slate-200 rounded-xl"
                ):
                    ui.label("No active maintenance chores scheduled for this pond.").classes(
                        "text-sm text-slate-500"
                    )
                return

            with ui.column().classes("w-full gap-2.5"):
                for task in chores:
                    badge_text, badge_cls = _due_badge(task.get("days_until_due"))
                    task_id = int(task["id"])
                    task_name = str(task["task_name"])

                    def _make_done_handler(tid: int, tname: str) -> Any:
                        def _done() -> None:
                            res = complete_maintenance_task(tid)
                            ui.notify(
                                f"Logged '{tname}' — next due {res['next_due_at']}",
                                type="positive",
                                position="top",
                            )
                            render_top_chores.refresh()
                        return _done

                    with ui.card().props("flat bordered").classes(
                        "w-full p-3.5 bg-white border-slate-200 rounded-xl"
                    ):
                        with ui.row().classes(
                            "w-full items-center justify-between flex-wrap gap-3"
                        ):
                            with ui.column().classes("gap-1 min-w-0 flex-1"):
                                with ui.row().classes("items-center gap-2 flex-wrap"):
                                    ui.label(task_name).classes(
                                        "text-sm font-semibold text-slate-900"
                                    )
                                    ui.label(badge_text).classes(
                                        f"text-[11px] font-semibold px-2 py-0.5 rounded-full {badge_cls}"
                                    )
                                due_str = task.get("next_due_at") or "Unscheduled"
                                ui.label(
                                    f"Next due: {due_str} · Every {task['interval_days']}d"
                                ).classes("text-xs text-slate-500")

                            ui.button(
                                "Log Done",
                                icon="check",
                                on_click=_make_done_handler(task_id, task_name),
                            ).props("color=primary unelevated").classes(
                                "min-h-[44px] px-4 rounded-lg shrink-0"
                            )

        render_top_chores()
