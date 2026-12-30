from __future__ import annotations

from contextlib import contextmanager
from typing import Any, Iterator

from nicegui import app, ui

from app.db import create_pond, get_default_pond, get_pond, list_ponds, update_pond

NAV_ITEMS = [
    ("/", "Dashboard", "Home", "dashboard"),
    ("/test", "Quick Test", "Test", "science"),
    ("/trends", "Trends", "Trends", "show_chart"),
    ("/maintenance", "Maintenance", "Chores", "build_circle"),
    ("/koi", "Koi Roster", "Koi", "set_meal"),
]


def get_active_pond() -> dict[str, Any] | None:
    """Resolve the active pond from user storage, falling back to default pond."""
    ponds = list_ponds()
    if not ponds:
        return None
    stored_id = app.storage.user.get("pond_id")
    if stored_id is not None:
        pond = get_pond(int(stored_id))
        if pond is not None:
            return pond
    default_pond = get_default_pond() or ponds[0]
    app.storage.user["pond_id"] = int(default_pond["id"])
    return default_pond


@contextmanager
def page_shell(active_route: str, page_title: str) -> Iterator[dict[str, Any] | None]:
    """Shared slate/teal layout with header pond selector, desktop drawer & mobile nav."""
    ui.colors(
        primary="#0f766e",
        secondary="#0284c7",
        accent="#14b8a6",
        positive="#059669",
        negative="#dc2626",
        warning="#d97706",
        info="#0284c7",
    )

    ui.add_head_html(
        """
        <style>
          html, body {
            overflow-x: clip;
            background-color: #f1f5f9;
            color: #0f172a;
          }
          .nicegui-content {
            padding: 0 !important;
            width: 100%;
            overflow-x: clip;
          }
          .q-page {
            overflow-x: clip;
          }
          .q-notifications__list--top {
            margin-top: 58px !important;
            z-index: 9999 !important;
          }
        </style>
        """
    )

    ponds = list_ponds()
    active_pond = get_active_pond()
    pond_options = {
        int(p["id"]): f"{p['name']} ({int(p['volume_litres']):,} L)"
        for p in ponds
    }

    # Pond Settings / Add Pond Dialog
    pond_dialog = ui.dialog()
    with pond_dialog:
        with ui.card().classes(
            "w-full max-w-md p-4 sm:p-5 bg-white rounded-2xl gap-3 max-h-[90vh] overflow-y-auto"
        ):
            with ui.row().classes("w-full items-center justify-between no-wrap"):
                ui.label("Pond Settings").classes("text-lg font-bold text-slate-900")
                ui.button(icon="close", on_click=pond_dialog.close).props(
                    "flat round dense"
                ).classes("min-h-[44px] min-w-[44px]")

            with ui.tabs().classes("w-full text-slate-700") as tabs:
                edit_tab = ui.tab("Edit Current")
                add_tab = ui.tab("Add Pond")

            with ui.tab_panels(tabs, value=edit_tab if active_pond else add_tab).classes(
                "w-full p-0"
            ):
                with ui.tab_panel(edit_tab).classes("p-0 pt-3 gap-3 flex flex-col"):
                    if active_pond is not None:
                        edit_name = ui.input(
                            label="Pond Name",
                            value=str(active_pond["name"]),
                        ).props("outlined dense").classes("w-full")
                        edit_vol = ui.number(
                            label="Pond Volume (Litres)",
                            value=int(active_pond["volume_litres"]),
                            min=1,
                            step=100,
                        ).props("outlined dense suffix=L").classes("w-full")
                        ui.label(
                            "Used automatically for Quick Water Change litres and Treatment Dosage calculations."
                        ).classes("text-[11px] text-slate-500 -mt-2")
                        with ui.element("div").classes("grid grid-cols-2 gap-3 w-full"):
                            edit_area = ui.number(
                                label="Surface Area (m²)",
                                value=active_pond.get("surface_area_m2"),
                                min=0.1,
                                step=0.5,
                            ).props("outlined dense")
                            edit_depth = ui.number(
                                label="Max Depth (m)",
                                value=active_pond.get("max_depth_m"),
                                min=0.1,
                                step=0.1,
                            ).props("outlined dense")
                        edit_filter = ui.input(
                            label="Filter System (optional)",
                            value=active_pond.get("filter_system") or "",
                        ).props("outlined dense").classes("w-full")
                        edit_notes = ui.input(
                            label="Notes (optional)",
                            value=active_pond.get("notes") or "",
                        ).props("outlined dense").classes("w-full")
                        edit_default = ui.checkbox(
                            "Default pond on startup",
                            value=bool(active_pond.get("is_default")),
                        ).classes("text-xs text-slate-700")

                        def _save_pond_edits() -> None:
                            name = (edit_name.value or "").strip()
                            vol = edit_vol.value
                            if not name:
                                ui.notify("Pond name is required.", type="warning", position="top")
                                return
                            if vol is None or int(vol) <= 0:
                                ui.notify("Volume must be greater than 0 litres.", type="warning", position="top")
                                return
                            try:
                                update_pond(
                                    int(active_pond["id"]),
                                    name=name,
                                    volume_litres=int(round(float(vol))),
                                    surface_area_m2=float(edit_area.value)
                                    if edit_area.value is not None
                                    else None,
                                    max_depth_m=float(edit_depth.value)
                                    if edit_depth.value is not None
                                    else None,
                                    filter_system=(edit_filter.value or "").strip() or None,
                                    is_default=bool(edit_default.value),
                                    notes=(edit_notes.value or "").strip() or None,
                                )
                                ui.notify(
                                    f"Updated '{name}' ({int(round(float(vol))):,} L)",
                                    type="positive",
                                    position="top",
                                )
                                pond_dialog.close()
                                ui.navigate.to(active_route)
                            except Exception as exc:
                                ui.notify(f"Could not update pond: {exc}", type="negative", position="top")

                        ui.button(
                            "Save Pond Settings",
                            icon="save",
                            on_click=_save_pond_edits,
                        ).props("color=primary unelevated").classes(
                            "w-full min-h-[44px] rounded-lg font-semibold"
                        )
                    else:
                        ui.label("No pond selected yet. Use the 'Add Pond' tab.").classes(
                            "text-sm text-slate-500"
                        )

                with ui.tab_panel(add_tab).classes("p-0 pt-3 gap-3 flex flex-col"):
                    new_name = ui.input(
                        label="Pond Name",
                        placeholder="e.g. Garden Koi Pond",
                    ).props("outlined dense").classes("w-full")
                    new_vol = ui.number(
                        label="Pond Volume (Litres)",
                        value=10000,
                        min=1,
                        step=100,
                    ).props("outlined dense suffix=L").classes("w-full")
                    with ui.element("div").classes("grid grid-cols-2 gap-3 w-full"):
                        new_area = ui.number(
                            label="Surface Area (m²)",
                            value=None,
                            min=0.1,
                            step=0.5,
                        ).props("outlined dense")
                        new_depth = ui.number(
                            label="Max Depth (m)",
                            value=None,
                            min=0.1,
                            step=0.1,
                        ).props("outlined dense")
                    new_filter = ui.input(
                        label="Filter System (optional)",
                        placeholder="e.g. Drum Filter + Moving Bed",
                    ).props("outlined dense").classes("w-full")
                    new_notes = ui.input(
                        label="Notes (optional)",
                    ).props("outlined dense").classes("w-full")
                    new_default = ui.checkbox(
                        "Set as default pond",
                        value=active_pond is None,
                    ).classes("text-xs text-slate-700")

                    def _create_new_pond() -> None:
                        name = (new_name.value or "").strip()
                        vol = new_vol.value
                        if not name:
                            ui.notify("Pond name is required.", type="warning", position="top")
                            return
                        if vol is None or int(vol) <= 0:
                            ui.notify("Volume must be greater than 0 litres.", type="warning", position="top")
                            return
                        try:
                            new_id = create_pond(
                                name=name,
                                volume_litres=int(round(float(vol))),
                                surface_area_m2=float(new_area.value)
                                if new_area.value is not None
                                else None,
                                max_depth_m=float(new_depth.value)
                                if new_depth.value is not None
                                else None,
                                filter_system=(new_filter.value or "").strip() or None,
                                is_default=bool(new_default.value),
                                notes=(new_notes.value or "").strip() or None,
                            )
                            app.storage.user["pond_id"] = new_id
                            ui.notify(
                                f"Added '{name}' ({int(round(float(vol))):,} L)",
                                type="positive",
                                position="top",
                            )
                            pond_dialog.close()
                            ui.navigate.to(active_route)
                        except Exception as exc:
                            ui.notify(f"Could not create pond: {exc}", type="negative", position="top")

                    ui.button(
                        "Create Pond",
                        icon="add",
                        on_click=_create_new_pond,
                    ).props("color=primary unelevated").classes(
                        "w-full min-h-[44px] rounded-lg font-semibold"
                    )

    # Header bar
    with ui.header(elevated=False).classes(
        "bg-slate-900 text-white px-3 sm:px-5 py-2 border-b border-slate-800"
    ):
        with ui.row().classes(
            "w-full items-center justify-between no-wrap gap-1.5 sm:gap-2 min-w-0"
        ):
            with ui.row().classes("items-center gap-2 min-w-0 no-wrap"):
                ui.icon("water", size="26px").classes("text-teal-400 shrink-0")
                with ui.column().classes("gap-0 min-w-0"):
                    ui.label("Koi Pond Tracker").classes(
                        "text-sm sm:text-base font-bold tracking-tight text-white truncate leading-tight"
                    )
                    ui.label(page_title).classes(
                        "text-[11px] text-teal-300/90 leading-tight truncate"
                    )

            with ui.row().classes("items-center gap-1 sm:gap-1.5 shrink-0 no-wrap"):
                if pond_options and active_pond is not None:
                    def _on_pond_select(e: Any) -> None:
                        if e.value is not None:
                            app.storage.user["pond_id"] = int(e.value)
                            ui.navigate.to(active_route)

                    ui.select(
                        options=pond_options,
                        value=int(active_pond["id"]),
                        on_change=_on_pond_select,
                    ).props("dense outlined dark color=teal-4 popup-content-class=bg-slate-800").classes(
                        "w-28 sm:w-56 shrink-0 text-xs sm:text-sm"
                    )

                ui.button(
                    icon="help_outline",
                    on_click=lambda: ui.navigate.to("/help"),
                ).props("flat round dense color=white").tooltip("Guide & Help").classes(
                    "min-h-[44px] min-w-[44px] shrink-0"
                )

                ui.button(
                    icon="settings",
                    on_click=pond_dialog.open,
                ).props("flat round dense color=white").tooltip("Pond Settings & Volume").classes(
                    "min-h-[44px] min-w-[44px] shrink-0"
                )

    # Desktop left navigation drawer (auto-hidden below 768px via Quasar breakpoint)
    with ui.left_drawer(bordered=True).props(
        "breakpoint=768 width=224 show-if-above"
    ).classes("bg-white p-3 flex flex-col justify-between"):
        with ui.column().classes("w-full gap-1"):
            ui.label("NAVIGATION").classes(
                "text-[11px] font-semibold uppercase tracking-wider text-slate-400 px-3 pt-1 pb-2"
            )
            for route, label, _short_label, icon_name in NAV_ITEMS:
                is_active = route == active_route
                btn_cls = (
                    "w-full justify-start rounded-lg min-h-[44px] px-3 font-semibold bg-teal-50 text-teal-800"
                    if is_active
                    else "w-full justify-start rounded-lg min-h-[44px] px-3 text-slate-600 hover:bg-slate-100"
                )
                with ui.link(target=route).classes("w-full no-underline"):
                    with ui.row().classes(f"items-center gap-3 {btn_cls}"):
                        ui.icon(icon_name, size="20px").classes(
                            "text-teal-700" if is_active else "text-slate-400"
                        )
                        ui.label(label).classes("text-sm")

            ui.separator().classes("my-2")
            help_active = active_route == "/help"
            help_cls = (
                "w-full justify-start rounded-lg min-h-[44px] px-3 font-semibold bg-teal-50 text-teal-800"
                if help_active
                else "w-full justify-start rounded-lg min-h-[44px] px-3 text-slate-600 hover:bg-slate-100"
            )
            with ui.link(target="/help").classes("w-full no-underline"):
                with ui.row().classes(f"items-center gap-3 {help_cls}"):
                    ui.icon("help_outline", size="20px").classes(
                        "text-teal-700" if help_active else "text-slate-400"
                    )
                    ui.label("Guide & Help").classes("text-sm")

        if active_pond is not None:
            with ui.card().props("flat bordered").classes(
                "w-full p-3 bg-slate-50 border-slate-200 gap-1"
            ):
                ui.label(active_pond["name"]).classes(
                    "text-xs font-semibold text-slate-700 truncate"
                )
                ui.label(f"{int(active_pond['volume_litres']):,} L").classes(
                    "text-sm font-bold text-teal-700"
                )
                if active_pond.get("filter_system"):
                    ui.label(active_pond["filter_system"]).classes(
                        "text-[11px] text-slate-500 leading-snug"
                    )

    # Mobile fixed bottom navigation bar (< md)
    with ui.footer().classes(
        "md:hidden bg-white border-t border-slate-200 text-slate-700 p-0 shadow-lg z-40"
    ):
        with ui.element("div").classes("grid grid-cols-5 w-full"):
            for route, _label, short_label, icon_name in NAV_ITEMS:
                is_active = route == active_route
                color_cls = (
                    "text-teal-700 bg-teal-50/80 font-semibold"
                    if is_active
                    else "text-slate-500"
                )
                with ui.link(target=route).classes(
                    f"no-underline flex flex-col items-center justify-center min-h-[56px] py-1 px-1 {color_cls}"
                ):
                    ui.icon(icon_name, size="22px")
                    ui.label(short_label).classes("text-[11px] leading-tight mt-0.5")

    # Main content column
    with ui.column().classes(
        "w-full max-w-6xl mx-auto px-3 sm:px-6 pt-4 pb-20 md:pb-8 gap-4 min-w-0"
    ):
        yield active_pond
