from __future__ import annotations

import csv
from datetime import datetime
import io
from typing import Any

from nicegui import ui

from app.charts import PARAMETER_META, build_water_trend_figure
from app.components.layout import page_shell
from app.db import list_maintenance_logs, list_water_tests

RANGE_OPTIONS: dict[str, tuple[str, int | None]] = {
    "30d": ("30d", 30),
    "90d": ("90d", 90),
    "1y": ("1y", 365),
    "all": ("All", None),
}

QUICK_PARAMS = [
    "nh3_toxic_mg_l",
    "tan_mg_l",
    "kh_dkh",
    "ph",
    "temp_c",
    "nitrite_mg_l",
]


def _build_csv(rows: list[dict[str, Any]]) -> str:
    columns = [
        "tested_at",
        "time_of_day",
        "temp_c",
        "ph",
        "kh_dkh",
        "gh_dgh",
        "tan_mg_l",
        "nh3_toxic_mg_l",
        "nitrite_mg_l",
        "nitrate_mg_l",
        "salt_pct",
        "tds_ppm",
        "do_mg_l",
        "test_kit",
        "notes",
    ]
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=columns, extrasaction="ignore")
    writer.writeheader()
    for row in rows:
        writer.writerow(row)
    return buf.getvalue()


@ui.page("/trends")
def trends_page() -> None:
    with page_shell("/trends", "Water Quality Trends") as pond:
        if pond is None:
            ui.label("Create or seed a pond to view water chemistry trends.").classes(
                "text-sm text-slate-600"
            )
            return

        pond_id = int(pond["id"])
        pond_slug = pond["name"].lower().replace(" ", "_")

        state: dict[str, Any] = {
            "range_key": "90d",
            "parameter": "nh3_toxic_mg_l",
            "show_events": True,
        }

        param_select_options = {k: v["label"] for k, v in PARAMETER_META.items()}

        # Controls card
        with ui.card().props("flat bordered").classes(
            "w-full p-4 bg-white border-slate-200 rounded-xl gap-3"
        ):
            with ui.row().classes("w-full items-center justify-between flex-wrap gap-3"):
                # Date-range selector
                @ui.refreshable
                def render_range_buttons() -> None:
                    with ui.row().classes("gap-1.5 flex-wrap"):
                        for key, (label, _days) in RANGE_OPTIONS.items():
                            active = state["range_key"] == key
                            cls = (
                                "min-h-[44px] min-w-[56px] px-3 rounded-lg font-bold bg-teal-700 text-white"
                                if active
                                else "min-h-[44px] min-w-[56px] px-3 rounded-lg bg-slate-100 text-slate-700"
                            )

                            def _pick_range(k: str = key) -> None:
                                state["range_key"] = k
                                render_range_buttons.refresh()
                                render_chart_area.refresh()

                            ui.button(label, on_click=_pick_range).props("flat no-caps").classes(cls)

                render_range_buttons()

                def _export_csv() -> None:
                    days = RANGE_OPTIONS[state["range_key"]][1]
                    rows = list_water_tests(pond_id, days=days, ascending=False)
                    csv_text = _build_csv(rows)
                    fname = f"{pond_slug}_water_tests_{state['range_key']}_{datetime.now():%Y%m%d}.csv"
                    ui.download.content(csv_text, filename=fname, media_type="text/csv")
                    ui.notify(f"Exported {len(rows)} rows to {fname}", type="positive", position="top")

                ui.button(
                    "Export CSV",
                    icon="download",
                    on_click=_export_csv,
                ).props("outline color=primary").classes("min-h-[44px] px-4 rounded-lg")

            # Quick parameter chips + full selector
            with ui.row().classes("w-full items-center justify-between flex-wrap gap-3"):
                @ui.refreshable
                def render_param_chips() -> None:
                    with ui.row().classes("gap-1.5 flex-wrap"):
                        for pkey in QUICK_PARAMS:
                            active = state["parameter"] == pkey
                            cls = (
                                "min-h-[44px] px-3 rounded-lg font-semibold bg-slate-900 text-white text-xs"
                                if active
                                else "min-h-[44px] px-3 rounded-lg bg-slate-100 text-slate-700 text-xs"
                            )

                            def _pick_param(k: str = pkey) -> None:
                                state["parameter"] = k
                                param_dropdown.value = k
                                render_param_chips.refresh()
                                render_chart_area.refresh()

                            ui.button(
                                PARAMETER_META[pkey]["short"],
                                on_click=_pick_param,
                            ).props("flat no-caps").classes(cls)

                render_param_chips()

                def _on_dropdown(e: Any) -> None:
                    if e.value and e.value != state["parameter"]:
                        state["parameter"] = e.value
                        render_param_chips.refresh()
                        render_chart_area.refresh()

                param_dropdown = ui.select(
                    options=param_select_options,
                    value=state["parameter"],
                    label="Parameter",
                    on_change=_on_dropdown,
                ).props("outlined dense").classes("w-full sm:w-64")

            ui.switch(
                "Overlay Water Change & Filter Clean markers",
                value=state["show_events"],
                on_change=lambda e: (
                    state.__setitem__("show_events", bool(e.value)),
                    render_chart_area.refresh(),
                ),
            ).classes("text-xs text-slate-600")

        # Interactive Plotly Chart & Summary Stats
        @ui.refreshable
        def render_chart_area() -> None:
            days = RANGE_OPTIONS[state["range_key"]][1]
            param = state["parameter"]
            meta = PARAMETER_META[param]

            tests = list_water_tests(pond_id, days=days, ascending=True)
            logs = list_maintenance_logs(
                pond_id, days=days, categories=["water_change", "filter"]
            )
            fig = build_water_trend_figure(
                tests,
                param,
                maintenance_logs=logs,
                show_events=state["show_events"],
            )

            with ui.card().props("flat bordered").classes(
                "w-full p-2 sm:p-4 bg-white border-slate-200 rounded-xl overflow-hidden"
            ):
                ui.plotly(fig).classes("w-full")

            # Summary statistics strip
            vals = [float(t[param]) for t in tests if t.get(param) is not None]
            fmt = "{:.4f}" if param == "nh3_toxic_mg_l" else "{:.2f}"
            unit_suffix = f" {meta['unit']}" if meta["unit"] != meta["short"] else ""

            with ui.element("div").classes(
                "grid grid-cols-2 sm:grid-cols-4 gap-3 w-full"
            ):
                stats = [
                    ("Latest", fmt.format(vals[-1]) + unit_suffix if vals else "—"),
                    ("Min", fmt.format(min(vals)) + unit_suffix if vals else "—"),
                    ("Average", fmt.format(sum(vals) / len(vals)) + unit_suffix if vals else "—"),
                    ("Max", fmt.format(max(vals)) + unit_suffix if vals else "—"),
                ]
                for lbl, val_str in stats:
                    with ui.card().props("flat bordered").classes(
                        "w-full p-3 bg-white border-slate-200 rounded-xl gap-0.5"
                    ):
                        ui.label(lbl).classes(
                            "text-[11px] font-semibold uppercase tracking-wide text-slate-500"
                        )
                        ui.label(val_str).classes("text-lg font-bold text-slate-900")

            # Recent tests table (internally scrollable on narrow screens)
            with ui.card().props("flat bordered").classes(
                "w-full p-4 bg-white border-slate-200 rounded-xl gap-2"
            ):
                ui.label(f"Readings in Range ({len(tests)})").classes(
                    "text-sm font-bold text-slate-900"
                )
                if not tests:
                    ui.label("No water tests found for this range.").classes(
                        "text-xs text-slate-500"
                    )
                else:
                    recent_rows = list(reversed(tests))[:15]
                    columns = [
                        {"name": "tested_at", "label": "Date", "field": "tested_at", "align": "left"},
                        {"name": "tod", "label": "AM/PM", "field": "tod", "align": "center"},
                        {"name": "temp_c", "label": "Temp °C", "field": "temp_c", "align": "right"},
                        {"name": "ph", "label": "pH", "field": "ph", "align": "right"},
                        {"name": "kh_dkh", "label": "KH", "field": "kh_dkh", "align": "right"},
                        {"name": "tan_mg_l", "label": "TAN", "field": "tan_mg_l", "align": "right"},
                        {"name": "nh3", "label": "NH3", "field": "nh3", "align": "right"},
                        {"name": "nitrite", "label": "NO2", "field": "nitrite", "align": "right"},
                    ]
                    table_rows = [
                        {
                            "tested_at": str(r["tested_at"])[:16].replace("T", " "),
                            "tod": r.get("time_of_day", ""),
                            "temp_c": f"{float(r['temp_c']):.1f}" if r.get("temp_c") is not None else "—",
                            "ph": f"{float(r['ph']):.1f}" if r.get("ph") is not None else "—",
                            "kh_dkh": f"{float(r['kh_dkh']):.1f}" if r.get("kh_dkh") is not None else "—",
                            "tan_mg_l": f"{float(r['tan_mg_l']):.2f}" if r.get("tan_mg_l") is not None else "—",
                            "nh3": f"{float(r['nh3_toxic_mg_l']):.4f}" if r.get("nh3_toxic_mg_l") is not None else "—",
                            "nitrite": f"{float(r['nitrite_mg_l']):.2f}" if r.get("nitrite_mg_l") is not None else "—",
                        }
                        for r in recent_rows
                    ]
                    with ui.element("div").classes("w-full overflow-x-auto"):
                        ui.table(columns=columns, rows=table_rows).props(
                            "flat dense bordered"
                        ).classes("w-full")

        render_chart_area()
