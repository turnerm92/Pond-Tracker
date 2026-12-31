from __future__ import annotations

from datetime import datetime
from typing import Any

from nicegui import ui

from app.calibration import (
    JBL_CHART_SPECS,
    format_swatch_label,
    load_calibrated_palettes,
)
from app.chemistry import calculate_nh3
from app.components.calibrate_dialog import build_calibrate_dialog
from app.components.layout import page_shell
from app.config import DEFAULT_TEST_KIT
from app.db import add_water_test, get_latest_water_test

NH3_PREVIEW_STYLES: dict[str, tuple[str, str]] = {
    "Safe": ("bg-emerald-50 border-emerald-300 text-emerald-950", "bg-emerald-600 text-white"),
    "Caution": ("bg-amber-50 border-amber-300 text-amber-950", "bg-amber-500 text-white"),
    "Danger": ("bg-orange-50 border-orange-400 text-orange-950", "bg-orange-600 text-white"),
    "Lethal": ("bg-red-50 border-red-400 text-red-950", "bg-red-600 text-white"),
}


def _default_time_of_day() -> str:
    hour = datetime.now().hour
    if 5 <= hour < 12:
        return "AM"
    if 12 <= hour < 22:
        return "PM"
    return "OTHER"


@ui.page("/test")
def water_test_page() -> None:
    with page_shell("/test", "Quick Water Test") as pond:
        if pond is None:
            ui.label("Create or seed a pond before logging water tests.").classes(
                "text-sm text-slate-600"
            )
            return

        pond_id = int(pond["id"])
        latest = get_latest_water_test(pond_id)

        state: dict[str, Any] = {
            "time_of_day": _default_time_of_day(),
            "temp_c": float(latest["temp_c"]) if latest and latest.get("temp_c") is not None else 16.0,
            "tan_mg_l": 0.0,
            "ph": float(latest["ph"]) if latest and latest.get("ph") is not None else 7.8,
            "kh_dkh": float(latest["kh_dkh"]) if latest and latest.get("kh_dkh") is not None else 5.0,
            "nitrite_mg_l": 0.0,
            "nitrate_mg_l": 20.0,
            "phosphate_mg_l": None,
            "gh_dgh": float(latest["gh_dgh"]) if latest and latest.get("gh_dgh") is not None else None,
            "salt_pct": None,
            "tds_ppm": None,
            "do_mg_l": None,
            "test_kit": DEFAULT_TEST_KIT,
            "notes": "",
            "manual_override": False,
            "ph_scale_mode": "pond",  # "pond" (7.4-9.0) or "wide" (3.0-10.0)
        }

        # Live NH3 Risk Preview Banner
        @ui.refreshable
        def render_nh3_preview() -> None:
            try:
                res = calculate_nh3(
                    float(state["tan_mg_l"]),
                    float(state["ph"]),
                    float(state["temp_c"]),
                )
            except Exception:
                res = None

            if res is None:
                with ui.card().props("flat bordered").classes(
                    "w-full p-4 rounded-xl bg-slate-50 border-slate-200"
                ):
                    ui.label("Enter TAN, pH, and Temperature for live Toxic NH3 calculation.").classes(
                        "text-sm text-slate-600"
                    )
                return

            card_cls, pill_cls = NH3_PREVIEW_STYLES.get(res.tier, NH3_PREVIEW_STYLES["Safe"])
            with ui.card().props("flat bordered").classes(
                f"w-full p-4 rounded-xl border-2 {card_cls}"
            ):
                with ui.row().classes("w-full items-center justify-between flex-wrap gap-2"):
                    with ui.column().classes("gap-0.5"):
                        ui.label("Live Un-Ionized Toxic NH3 (Emerson 1975)").classes(
                            "text-xs font-semibold uppercase tracking-wide opacity-75"
                        )
                        with ui.row().classes("items-baseline gap-2 flex-wrap"):
                            ui.label(f"{res.nh3_toxic_mg_l:.4f} mg/L").classes(
                                "text-2xl font-extrabold leading-tight"
                            )
                            ui.label(
                                f"({res.unionized_fraction * 100:.2f}% un-ionized at pH {float(state['ph']):.1f}, {float(state['temp_c']):.1f}°C)"
                            ).classes("text-xs opacity-80")
                    ui.label(res.tier).classes(
                        f"text-xs font-bold uppercase tracking-wider px-3 py-1 rounded-full {pill_cls}"
                    )
                ui.label(res.message).classes("text-xs mt-1 opacity-90")

        render_nh3_preview()

        # Time of Day & Temperature Row
        with ui.card().props("flat bordered").classes(
            "w-full p-4 bg-white border-slate-200 rounded-xl gap-4"
        ):
            with ui.element("div").classes("grid grid-cols-1 sm:grid-cols-2 gap-4 w-full"):
                # Time of Day Toggle
                with ui.column().classes("w-full gap-1.5"):
                    ui.label("Time of Day").classes("text-xs font-semibold uppercase tracking-wide text-slate-500")

                    @ui.refreshable
                    def render_tod_buttons() -> None:
                        with ui.element("div").classes("grid grid-cols-3 gap-2 w-full"):
                            for opt in ("AM", "PM", "OTHER"):
                                active = state["time_of_day"] == opt
                                cls = (
                                    "min-h-[44px] rounded-lg font-bold bg-teal-700 text-white"
                                    if active
                                    else "min-h-[44px] rounded-lg bg-slate-100 text-slate-700"
                                )

                                def _pick_tod(v: str = opt) -> None:
                                    state["time_of_day"] = v
                                    render_tod_buttons.refresh()

                                ui.button(opt, on_click=_pick_tod).props("flat no-caps").classes(cls)

                    render_tod_buttons()

                # Water Temperature with quick steppers
                with ui.column().classes("w-full gap-1.5"):
                    ui.label("Water Temperature (°C)").classes(
                        "text-xs font-semibold uppercase tracking-wide text-slate-500"
                    )
                    with ui.row().classes("w-full items-center gap-2 no-wrap"):
                        temp_input = ui.number(
                            value=state["temp_c"],
                            min=-2.0,
                            max=40.0,
                            step=0.5,
                            format="%.1f",
                        ).props("outlined dense suffix=°C").classes("flex-1 min-w-0")

                        def _set_temp(val: float) -> None:
                            clamped = round(max(-2.0, min(40.0, val)), 1)
                            state["temp_c"] = clamped
                            temp_input.value = clamped
                            render_nh3_preview.refresh()

                        temp_input.on_value_change(
                            lambda e: (
                                state.__setitem__("temp_c", float(e.value))
                                if e.value is not None
                                else None,
                                render_nh3_preview.refresh(),
                            )
                        )

                        ui.button(
                            "-0.5",
                            on_click=lambda: _set_temp(float(state["temp_c"]) - 0.5),
                        ).props("outline color=primary dense").classes("min-h-[44px] min-w-[48px] shrink-0")
                        ui.button(
                            "+0.5",
                            on_click=lambda: _set_temp(float(state["temp_c"]) + 0.5),
                        ).props("outline color=primary dense").classes("min-h-[44px] min-w-[48px] shrink-0")

        # Pondside Tap-to-Select JBL PROAQUATEST Colour Charts
        @ui.refreshable
        def render_scale_cards() -> None:
            palettes = load_calibrated_palettes()
            with ui.column().classes("w-full gap-3"):
                with ui.row().classes(
                    "w-full items-center justify-between flex-wrap gap-2 px-0.5"
                ):
                    ui.label("JBL PROAQUATEST Colour Charts").classes(
                        "text-sm font-bold text-slate-800"
                    )
                    ui.button(
                        "Calibrate Colours",
                        icon="colorize",
                        on_click=calibrate_dialog.open,
                    ).props("outline color=primary dense no-caps").classes(
                        "min-h-[44px] px-3.5 rounded-lg text-xs font-semibold bg-white"
                    )

                for param_key in (
                    "tan_mg_l",
                    "ph",
                    "kh_dkh",
                    "nitrite_mg_l",
                    "nitrate_mg_l",
                    "phosphate_mg_l",
                    "do_mg_l",
                ):
                    chart_key = (
                        "ph_wide"
                        if param_key == "ph" and state["ph_scale_mode"] == "wide"
                        else param_key
                    )
                    spec = JBL_CHART_SPECS[chart_key]
                    title = "JBL pH" if param_key == "ph" else spec["title"]
                    unit = spec["unit"]
                    subtitle = spec["subtitle"]
                    values = spec["values"]
                    palette = palettes[chart_key]
                    current_val = state[param_key]
                    is_optional_chart = param_key in ("phosphate_mg_l", "do_mg_l")

                    with ui.card().props("flat bordered").classes(
                        "w-full p-4 bg-white border-slate-200 rounded-xl gap-2.5"
                    ):
                        with ui.row().classes("w-full items-start justify-between gap-2 flex-wrap"):
                            with ui.column().classes("gap-0"):
                                ui.label(title).classes("text-sm font-bold text-slate-900")
                                ui.label(subtitle).classes("text-[11px] text-slate-500")
                            with ui.row().classes("items-center gap-1.5"):
                                if param_key == "ph":
                                    for mode_key, mode_lbl in (("pond", "7.4–9.0"), ("wide", "3.0–10.0")):
                                        m_active = state["ph_scale_mode"] == mode_key
                                        m_cls = (
                                            "min-h-[32px] px-2 rounded-md text-[11px] font-bold bg-slate-900 text-white"
                                            if m_active
                                            else "min-h-[32px] px-2 rounded-md text-[11px] bg-slate-100 text-slate-600"
                                        )
                                        ui.button(
                                            mode_lbl,
                                            on_click=lambda mk=mode_key: (
                                                state.__setitem__("ph_scale_mode", mk),
                                                render_scale_cards.refresh(),
                                            ),
                                        ).props("flat dense no-caps").classes(m_cls)

                                if current_val is None:
                                    val_txt = "Optional" if is_optional_chart else "—"
                                    pill_cls = "text-xs font-semibold text-slate-500 bg-slate-100 px-2.5 py-0.5 rounded-full"
                                else:
                                    lbl_only = format_swatch_label(chart_key, float(current_val))
                                    val_txt = f"{lbl_only} {unit}".strip()
                                    pill_cls = "text-sm font-bold text-teal-800 bg-teal-50 px-2.5 py-0.5 rounded-full"
                                ui.label(val_txt).classes(pill_cls)

                                if is_optional_chart and current_val is not None:
                                    def _make_clear(k: str) -> Any:
                                        def _clear() -> None:
                                            state[k] = None
                                            render_scale_cards.refresh()
                                            if state["manual_override"]:
                                                render_manual_section.refresh()
                                        return _clear

                                    ui.button(
                                        "Clear",
                                        on_click=_make_clear(param_key),
                                    ).props("flat dense no-caps").classes(
                                        "min-h-[32px] px-2 rounded-md text-[11px] font-semibold bg-slate-100 text-slate-600"
                                    )

                        with ui.row().classes("w-full flex-wrap gap-2"):
                            for idx, val in enumerate(values):
                                bg_hex, fg_hex = palette[min(idx, len(palette) - 1)]
                                is_selected = (
                                    current_val is not None
                                    and abs(float(current_val) - float(val)) < 1e-6
                                )
                                ring_cls = (
                                    "ring-2 ring-slate-900 ring-offset-2 font-extrabold shadow-sm"
                                    if is_selected
                                    else "opacity-95 font-semibold border border-slate-300/60"
                                )

                                def _make_pick(k: str, v: float, optional: bool) -> Any:
                                    def _pick() -> None:
                                        if (
                                            optional
                                            and state[k] is not None
                                            and abs(float(state[k]) - float(v)) < 1e-6
                                        ):
                                            state[k] = None
                                        else:
                                            state[k] = v
                                        render_scale_cards.refresh()
                                        if k in ("tan_mg_l", "ph"):
                                            render_nh3_preview.refresh()
                                        if state["manual_override"]:
                                            render_manual_section.refresh()
                                    return _pick

                                btn_label = format_swatch_label(chart_key, float(val))
                                text_cls = "text-white" if fg_hex == "#ffffff" else "text-slate-900"
                                ui.button(
                                    btn_label,
                                    on_click=_make_pick(param_key, val, is_optional_chart),
                                    color=None,
                                ).props("unelevated no-caps").style(
                                    f"background-color: {bg_hex} !important; color: {fg_hex} !important;"
                                ).classes(
                                    f"min-h-[44px] min-w-[58px] px-3 rounded-xl text-sm {text_cls} {ring_cls}"
                                )

        calibrate_dialog = build_calibrate_dialog(on_saved=render_scale_cards.refresh)
        render_scale_cards()

        # Manual Numeric Override & Extra Parameters Toggle
        with ui.card().props("flat bordered").classes(
            "w-full p-4 bg-white border-slate-200 rounded-xl gap-3"
        ):
            def _toggle_manual(e: Any) -> None:
                state["manual_override"] = bool(e.value)
                render_manual_section.refresh()

            ui.switch(
                "Manual numeric override & optional readings (GH, Salt, TDS)",
                value=state["manual_override"],
                on_change=_toggle_manual,
            ).classes("text-sm font-medium text-slate-700")

            @ui.refreshable
            def render_manual_section() -> None:
                if not state["manual_override"]:
                    return

                def _bind_num(key: str, val: Any, triggers_nh3: bool = False) -> None:
                    state[key] = float(val) if val is not None else None
                    render_scale_cards.refresh()
                    if triggers_nh3:
                        render_nh3_preview.refresh()

                with ui.element("div").classes(
                    "grid grid-cols-2 sm:grid-cols-3 gap-3 w-full pt-1"
                ):
                    ui.number(
                        label="TAN (mg/L)",
                        value=state["tan_mg_l"],
                        min=0.0,
                        step=0.05,
                        on_change=lambda e: _bind_num("tan_mg_l", e.value, True),
                    ).props("outlined dense")
                    ui.number(
                        label="pH",
                        value=state["ph"],
                        min=4.0,
                        max=11.0,
                        step=0.1,
                        on_change=lambda e: _bind_num("ph", e.value, True),
                    ).props("outlined dense")
                    ui.number(
                        label="KH (dKH)",
                        value=state["kh_dkh"],
                        min=0.0,
                        step=0.5,
                        on_change=lambda e: _bind_num("kh_dkh", e.value),
                    ).props("outlined dense")
                    ui.number(
                        label="Nitrite (mg/L)",
                        value=state["nitrite_mg_l"],
                        min=0.0,
                        step=0.05,
                        on_change=lambda e: _bind_num("nitrite_mg_l", e.value),
                    ).props("outlined dense")
                    ui.number(
                        label="Nitrate (mg/L)",
                        value=state["nitrate_mg_l"],
                        min=0.0,
                        step=5.0,
                        on_change=lambda e: _bind_num("nitrate_mg_l", e.value),
                    ).props("outlined dense")
                    ui.number(
                        label="Phosphate PO4 (mg/L)",
                        value=state["phosphate_mg_l"],
                        min=0.0,
                        step=0.05,
                        on_change=lambda e: _bind_num("phosphate_mg_l", e.value),
                    ).props("outlined dense")
                    ui.number(
                        label="GH (dGH)",
                        value=state["gh_dgh"],
                        min=0.0,
                        step=0.5,
                        on_change=lambda e: state.__setitem__("gh_dgh", float(e.value) if e.value is not None else None),
                    ).props("outlined dense")
                    ui.number(
                        label="Salt (%)",
                        value=state["salt_pct"],
                        min=0.0,
                        max=1.0,
                        step=0.05,
                        on_change=lambda e: state.__setitem__("salt_pct", float(e.value) if e.value is not None else None),
                    ).props("outlined dense")
                    ui.number(
                        label="TDS (ppm)",
                        value=state["tds_ppm"],
                        min=0.0,
                        step=10.0,
                        on_change=lambda e: state.__setitem__("tds_ppm", float(e.value) if e.value is not None else None),
                    ).props("outlined dense")
                    ui.number(
                        label="Oxygen O2 / DO (mg/L)",
                        value=state["do_mg_l"],
                        min=0.0,
                        step=0.2,
                        on_change=lambda e: _bind_num("do_mg_l", e.value),
                    ).props("outlined dense")

                ui.input(
                    label="Test Kit",
                    value=state["test_kit"],
                    on_change=lambda e: state.__setitem__("test_kit", e.value or DEFAULT_TEST_KIT),
                ).props("outlined dense").classes("w-full")

            render_manual_section()

            notes_input = ui.input(
                label="Pondside Notes (optional)",
                placeholder="e.g. Clear water, strong appetite, post-rain check",
            ).props("outlined dense").classes("w-full")

            saved_banner_container = ui.column().classes("w-full")

            def _save_test() -> None:
                try:
                    nh3_res = calculate_nh3(
                        float(state["tan_mg_l"]),
                        float(state["ph"]),
                        float(state["temp_c"]),
                    )
                    add_water_test(
                        pond_id,
                        time_of_day=state["time_of_day"],
                        temp_c=float(state["temp_c"]),
                        ph=float(state["ph"]),
                        kh_dkh=float(state["kh_dkh"]) if state["kh_dkh"] is not None else None,
                        gh_dgh=state["gh_dgh"],
                        tan_mg_l=float(state["tan_mg_l"]),
                        nh3_toxic_mg_l=round(nh3_res.nh3_toxic_mg_l, 6),
                        nitrite_mg_l=float(state["nitrite_mg_l"]) if state["nitrite_mg_l"] is not None else None,
                        nitrate_mg_l=float(state["nitrate_mg_l"]) if state["nitrate_mg_l"] is not None else None,
                        phosphate_mg_l=float(state["phosphate_mg_l"]) if state["phosphate_mg_l"] is not None else None,
                        salt_pct=state["salt_pct"],
                        tds_ppm=state["tds_ppm"],
                        do_mg_l=state["do_mg_l"],
                        test_kit=state["test_kit"],
                        notes=(notes_input.value or "").strip() or None,
                    )
                    ui.notify(
                        f"Water test saved — Toxic NH3: {nh3_res.nh3_toxic_mg_l:.4f} mg/L ({nh3_res.tier})",
                        type="positive",
                        position="top",
                    )
                    notes_input.value = ""
                    saved_banner_container.clear()
                    with saved_banner_container:
                        with ui.row().classes(
                            "w-full items-center justify-between flex-wrap gap-2 p-3 rounded-lg bg-emerald-50 border border-emerald-200"
                        ):
                            ui.label(
                                f"Saved reading for {pond['name']} (NH3 {nh3_res.nh3_toxic_mg_l:.4f} mg/L · {nh3_res.tier})."
                            ).classes("text-xs font-medium text-emerald-900")
                            ui.button(
                                "View Dashboard",
                                icon="dashboard",
                                on_click=lambda: ui.navigate.to("/"),
                            ).props("flat color=primary dense").classes("min-h-[44px] px-3")
                except Exception as exc:
                    ui.notify(f"Could not save test: {exc}", type="negative", position="top")

            ui.button(
                "Save Water Test",
                icon="save",
                on_click=_save_test,
            ).props("color=primary unelevated").classes("w-full min-h-[48px] text-base font-semibold rounded-xl")
