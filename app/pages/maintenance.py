from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from nicegui import app, run, ui

from app.backup import create_snapshot
from app.components.backup_button import render_backup_control
from app.components.layout import page_shell
from app.config import MEDIA_KOI_DIR
from app.db import (
    complete_maintenance_task,
    create_maintenance_task,
    delete_maintenance_task,
    get_maintenance_task,
    list_maintenance_due,
    list_maintenance_logs,
    log_maintenance_event,
    reset_to_fresh_pond,
    update_maintenance_task,
)

CATEGORY_OPTIONS = {
    "water_change": "Water Change",
    "filter": "Filter Maintenance",
    "uv_bulb": "UV-C Bulb",
    "equipment": "Equipment / Pumps",
    "test_kit": "Test Kit / Reagents",
    "seasonal": "Seasonal Care",
}

BADGE_CLASSES = {
    "red": "bg-red-100 text-red-800 border border-red-200",
    "amber": "bg-amber-100 text-amber-900 border border-amber-200",
    "teal": "bg-teal-100 text-teal-800 border border-teal-200",
    "slate": "bg-slate-100 text-slate-600 border border-slate-200",
}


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


@ui.page("/maintenance")
def maintenance_page() -> None:
    with page_shell("/maintenance", "Maintenance & Backups") as pond:
        if pond is None:
            ui.label("Create or seed a pond first.").classes("text-sm text-slate-600")
            return

        pond_id = int(pond["id"])
        volume_litres = int(pond["volume_litres"])

        # Edit Maintenance Task Dialog
        edit_task_dialog = ui.dialog()

        def open_edit_task(task_id: int) -> None:
            task = get_maintenance_task(task_id)
            if task is None:
                ui.notify("Task not found.", type="warning", position="top")
                return

            edit_task_dialog.clear()
            with edit_task_dialog:
                with ui.card().classes(
                    "w-full max-w-md p-4 sm:p-5 bg-white rounded-2xl gap-3"
                ):
                    with ui.row().classes("w-full items-center justify-between no-wrap"):
                        ui.label("Edit Maintenance Task").classes(
                            "text-lg font-bold text-slate-900"
                        )
                        ui.button(icon="close", on_click=edit_task_dialog.close).props(
                            "flat round dense"
                        ).classes("min-h-[44px] min-w-[44px]")

                    e_name = ui.input(
                        label="Task Name", value=str(task["name"])
                    ).props("outlined dense").classes("w-full")

                    with ui.element("div").classes("grid grid-cols-1 sm:grid-cols-2 gap-3 w-full"):
                        e_cat = ui.select(
                            options=CATEGORY_OPTIONS,
                            value=str(task["category"]),
                            label="Category",
                        ).props("outlined dense")
                        e_interval = ui.number(
                            label="Repeat Every (days)",
                            value=int(task["interval_days"]),
                            min=1,
                            max=730,
                            step=1,
                        ).props("outlined dense")

                    due_default = (
                        str(task["next_due_at"])[:10]
                        if task.get("next_due_at")
                        else datetime.now().strftime("%Y-%m-%d")
                    )
                    e_due = ui.input(
                        label="Next Due Date",
                        value=due_default,
                    ).props("type=date outlined dense").classes("w-full")

                    e_notes = ui.input(
                        label="Notes (optional)",
                        value=str(task.get("notes") or ""),
                    ).props("outlined dense").classes("w-full")

                    def _save_edit() -> None:
                        name = (e_name.value or "").strip()
                        if not name:
                            ui.notify("Task name is required.", type="warning", position="top")
                            return
                        try:
                            interval = int(e_interval.value or 7)
                            due_val = (e_due.value or "").strip() or None
                            update_maintenance_task(
                                task_id,
                                name=name,
                                category=str(e_cat.value),
                                interval_days=interval,
                                next_due_at=due_val,
                                notes=(e_notes.value or "").strip() or None,
                            )
                            ui.notify(
                                f"Updated '{name}' (next due {due_val or '—'})",
                                type="positive",
                                position="top",
                            )
                            edit_task_dialog.close()
                            render_tasks.refresh()
                        except Exception as exc:
                            ui.notify(f"Could not update task: {exc}", type="negative", position="top")

                    def _delete_task() -> None:
                        delete_maintenance_task(task_id)
                        ui.notify(f"Deleted task '{task['name']}'", type="info", position="top")
                        edit_task_dialog.close()
                        render_tasks.refresh()

                    with ui.row().classes(
                        "w-full items-center justify-between flex-wrap gap-2 pt-1"
                    ):
                        ui.button(
                            "Delete", icon="delete", on_click=_delete_task
                        ).props("flat color=negative dense").classes("min-h-[44px] px-3")
                        with ui.row().classes("gap-2"):
                            ui.button(
                                "Cancel", on_click=edit_task_dialog.close
                            ).props("flat").classes("min-h-[44px]")
                            ui.button(
                                "Save", icon="save", on_click=_save_edit
                            ).props("color=primary unelevated").classes(
                                "min-h-[44px] px-4 rounded-lg font-semibold"
                            )

            edit_task_dialog.open()

        # 1. Recurring Tasks List
        @ui.refreshable
        def render_tasks() -> None:
            tasks = list_maintenance_due(pond_id=pond_id)
            with ui.column().classes("w-full gap-2.5"):
                ui.label("Recurring Maintenance Tasks").classes(
                    "text-base font-bold text-slate-900"
                )
                if not tasks:
                    with ui.card().props("flat bordered").classes(
                        "w-full p-4 bg-white border-slate-200 rounded-xl"
                    ):
                        ui.label("No recurring chores yet. Add one below.").classes(
                            "text-sm text-slate-500"
                        )
                    return

                for task in tasks:
                    tid = int(task["id"])
                    tname = str(task["task_name"])
                    badge_txt, badge_cls = _due_badge(task.get("days_until_due"))
                    cat_label = CATEGORY_OPTIONS.get(task["category"], task["category"])

                    def _make_done(task_id: int, task_name: str) -> Any:
                        def _done() -> None:
                            res = complete_maintenance_task(task_id)
                            ui.notify(
                                f"Completed '{task_name}' — next due {res['next_due_at']}",
                                type="positive",
                                position="top",
                            )
                            render_tasks.refresh()
                            render_recent_logs.refresh()
                        return _done

                    with ui.card().props("flat bordered").classes(
                        "w-full p-3.5 bg-white border-slate-200 rounded-xl"
                    ):
                        with ui.row().classes(
                            "w-full items-center justify-between flex-wrap gap-3"
                        ):
                            with ui.column().classes("gap-1 min-w-0 flex-1"):
                                with ui.row().classes("items-center gap-2 flex-wrap"):
                                    ui.label(tname).classes(
                                        "text-sm font-semibold text-slate-900"
                                    )
                                    ui.label(badge_txt).classes(
                                        f"text-[11px] font-semibold px-2 py-0.5 rounded-full {badge_cls}"
                                    )
                                    ui.label(cat_label).classes(
                                        "text-[11px] px-2 py-0.5 rounded-full bg-slate-100 text-slate-600"
                                    )
                                last_done = (
                                    str(task["last_done_at"])[:10]
                                    if task.get("last_done_at")
                                    else "Never"
                                )
                                ui.label(
                                    f"Next due: {task.get('next_due_at') or '—'} · Last done: {last_done} · Every {task['interval_days']}d"
                                ).classes("text-xs text-slate-500")

                            with ui.row().classes("items-center gap-1.5 shrink-0 no-wrap"):
                                ui.button(
                                    icon="edit",
                                    on_click=lambda _e, task_id=tid: open_edit_task(task_id),
                                ).props("outline color=slate dense").tooltip(
                                    "Edit schedule & next due date"
                                ).classes("min-h-[44px] min-w-[44px] rounded-lg shrink-0")
                                ui.button(
                                    "Log Done",
                                    icon="check",
                                    on_click=_make_done(tid, tname),
                                ).props("color=primary unelevated").classes(
                                    "min-h-[44px] px-4 rounded-lg shrink-0"
                                )

        render_tasks()

        # 2. Quick Water Change Logger
        wc_state: dict[str, Any] = {"pct": 10.0}

        with ui.card().props("flat bordered").classes(
            "w-full p-4 bg-white border-slate-200 rounded-xl gap-3"
        ):
            with ui.row().classes("w-full items-center justify-between flex-wrap gap-2"):
                ui.label("Quick Water Change Logger").classes(
                    "text-base font-bold text-slate-900"
                )
                litres_badge = ui.label(
                    f"{round(volume_litres * 0.10):,} L of {volume_litres:,} L"
                ).classes(
                    "text-xs font-bold text-sky-900 bg-sky-100 border border-sky-200 px-3 py-1 rounded-full"
                )

            def _update_wc_pct(val: float) -> None:
                clamped = max(1.0, min(100.0, float(val)))
                wc_state["pct"] = clamped
                wc_pct_input.value = clamped
                litres = round(volume_litres * (clamped / 100.0))
                litres_badge.set_text(f"{litres:,} L of {volume_litres:,} L")

            with ui.row().classes("w-full flex-wrap gap-2"):
                for preset in (5, 10, 15, 20, 25):
                    ui.button(
                        f"{preset}%",
                        on_click=lambda p=preset: _update_wc_pct(float(p)),
                    ).props("outline color=secondary dense").classes(
                        "min-h-[44px] min-w-[58px] rounded-lg font-semibold"
                    )

            with ui.element("div").classes("grid grid-cols-1 sm:grid-cols-2 gap-3 w-full"):
                wc_pct_input = ui.number(
                    label="Water Replaced (%)",
                    value=10.0,
                    min=1.0,
                    max=100.0,
                    step=1.0,
                    on_change=lambda e: (
                        litres_badge.set_text(
                            f"{round(volume_litres * (float(e.value) / 100.0)):,} L of {volume_litres:,} L"
                        )
                        if e.value is not None
                        else None
                    ),
                ).props("outlined dense suffix=%")
                dechlor_input = ui.number(
                    label="Dechlorinator Dose (ml, optional)",
                    value=None,
                    min=0.0,
                    step=5.0,
                ).props("outlined dense suffix=ml")

            wc_notes_input = ui.input(
                label="Notes (optional)",
                placeholder="e.g. Trickle refill, flushed bottom drain",
            ).props("outlined dense").classes("w-full")

            advance_task_cb = ui.checkbox(
                "Advance active Water Change task due date", value=True
            ).classes("text-xs text-slate-700")

            def _log_water_change() -> None:
                pct = float(wc_pct_input.value or 0)
                if pct <= 0 or pct > 100:
                    ui.notify("Enter a valid percentage between 1 and 100.", type="warning", position="top")
                    return
                litres = round(volume_litres * (pct / 100.0))
                dechlor = float(dechlor_input.value) if dechlor_input.value is not None else None
                note_txt = (wc_notes_input.value or "").strip() or f"{pct:g}% water change ({litres:,} L)"

                advanced = False
                if advance_task_cb.value:
                    wc_tasks = [
                        t for t in list_maintenance_due(pond_id=pond_id)
                        if t["category"] == "water_change"
                    ]
                    if wc_tasks:
                        complete_maintenance_task(
                            int(wc_tasks[0]["id"]),
                            notes=note_txt,
                            water_change_pct=pct,
                            dechlorinator_ml=dechlor,
                        )
                        advanced = True

                if not advanced:
                    log_maintenance_event(
                        pond_id,
                        "water_change",
                        water_change_pct=pct,
                        dechlorinator_ml=dechlor,
                        notes=note_txt,
                    )

                ui.notify(
                    f"Logged {pct:g}% water change ({litres:,} L)",
                    type="positive",
                    position="top",
                )
                wc_notes_input.value = ""
                dechlor_input.value = None
                render_tasks.refresh()
                render_recent_logs.refresh()

            ui.button(
                "Log Water Change",
                icon="water_drop",
                on_click=_log_water_change,
            ).props("color=secondary unelevated").classes("min-h-[44px] px-5 rounded-lg")

        # 3. Create Recurring Task
        with ui.expansion(
            "Add Recurring Maintenance Task", icon="add_task"
        ).classes("w-full bg-white border border-slate-200 rounded-xl"):
            with ui.column().classes("w-full gap-3 p-2"):
                new_name = ui.input(
                    label="Task Name", placeholder="e.g. Clean Drum Screen"
                ).props("outlined dense").classes("w-full")
                with ui.element("div").classes("grid grid-cols-1 sm:grid-cols-3 gap-3 w-full"):
                    new_cat = ui.select(
                        options=CATEGORY_OPTIONS,
                        value="filter",
                        label="Category",
                    ).props("outlined dense")
                    new_interval = ui.number(
                        label="Repeat Every (days)",
                        value=14,
                        min=1,
                        max=730,
                        step=1,
                    ).props("outlined dense")
                    new_due = ui.input(
                        label="Next Due Date",
                        value=(datetime.now() + timedelta(days=7)).strftime("%Y-%m-%d"),
                    ).props("type=date outlined dense")
                new_notes = ui.input(
                    label="Notes (optional)"
                ).props("outlined dense").classes("w-full")

                def _create_task() -> None:
                    name = (new_name.value or "").strip()
                    if not name:
                        ui.notify("Please enter a task name.", type="warning", position="top")
                        return
                    try:
                        interval = int(new_interval.value or 7)
                        create_maintenance_task(
                            pond_id,
                            name=name,
                            category=str(new_cat.value),
                            interval_days=interval,
                            next_due_at=(new_due.value or "").strip() or None,
                            notes=(new_notes.value or "").strip() or None,
                        )
                        ui.notify(f"Created task '{name}'", type="positive", position="top")
                        new_name.value = ""
                        new_notes.value = ""
                        render_tasks.refresh()
                    except Exception as exc:
                        ui.notify(f"Could not create task: {exc}", type="negative", position="top")

                ui.button(
                    "Create Task",
                    icon="add",
                    on_click=_create_task,
                ).props("color=primary unelevated").classes("min-h-[44px] px-5 rounded-lg")

        # 4. Recent Maintenance History
        @ui.refreshable
        def render_recent_logs() -> None:
            logs = list_maintenance_logs(pond_id, limit=8)
            with ui.card().props("flat bordered").classes(
                "w-full p-4 bg-white border-slate-200 rounded-xl gap-2.5"
            ):
                ui.label("Recent Maintenance History").classes(
                    "text-base font-bold text-slate-900"
                )
                if not logs:
                    ui.label("No maintenance logged yet.").classes("text-sm text-slate-500")
                    return
                for item in logs:
                    cat_lbl = CATEGORY_OPTIONS.get(item["category"], item["category"])
                    ts_txt = str(item["logged_at"])[:16].replace("T", " ")
                    extra = ""
                    if item.get("water_change_pct") is not None:
                        extra = f" · {float(item['water_change_pct']):g}%"
                    with ui.row().classes(
                        "w-full items-start justify-between gap-2 py-2 border-b border-slate-100 last:border-b-0 flex-wrap"
                    ):
                        with ui.column().classes("gap-0.5 min-w-0 flex-1"):
                            ui.label(f"{cat_lbl}{extra}").classes(
                                "text-sm font-semibold text-slate-800"
                            )
                            if item.get("notes"):
                                ui.label(str(item["notes"])).classes("text-xs text-slate-500")
                        ui.label(ts_txt).classes("text-xs text-slate-400 shrink-0")

        render_recent_logs()

        # 5. Built-in Safe WAL Backup Control (existing component)
        render_backup_control()

        # 6. Start Fresh / Clear Demo Data Control
        reset_dialog = ui.dialog()
        with reset_dialog:
            with ui.card().classes(
                "w-full max-w-md p-4 sm:p-5 bg-white rounded-2xl gap-3"
            ):
                with ui.row().classes("w-full items-center justify-between no-wrap"):
                    ui.label("Start Fresh (Clear Demo Data)").classes(
                        "text-lg font-bold text-slate-900"
                    )
                    ui.button(icon="close", on_click=reset_dialog.close).props(
                        "flat round dense"
                    ).classes("min-h-[44px] min-w-[44px]")

                ui.label(
                    "This clears all existing ponds, water tests, maintenance logs, demo koi, and treatments "
                    "so you can start recording your own pond. Your calibrated JBL colour swatches are kept."
                ).classes("text-xs text-slate-600 leading-relaxed")

                fresh_name = ui.input(
                    label="Your Pond Name",
                    value=str(pond["name"]),
                ).props("outlined dense").classes("w-full")
                fresh_vol = ui.number(
                    label="Your Pond Volume (Litres)",
                    value=volume_litres,
                    min=1,
                    step=100,
                ).props("outlined dense suffix=L").classes("w-full")

                keep_starters_cb = ui.checkbox(
                    "Create 4 starter maintenance chores (customisable later)",
                    value=True,
                ).classes("text-xs text-slate-700")
                backup_first_cb = ui.checkbox(
                    "Save a backup snapshot before clearing",
                    value=True,
                ).classes("text-xs text-slate-700")

                async def _confirm_reset() -> None:
                    name = (fresh_name.value or "").strip()
                    vol = fresh_vol.value
                    if not name:
                        ui.notify("Please enter your pond name.", type="warning", position="top")
                        return
                    if vol is None or int(vol) <= 0:
                        ui.notify("Volume must be greater than 0 litres.", type="warning", position="top")
                        return
                    if backup_first_cb.value:
                        try:
                            await run.io_bound(create_snapshot)
                        except Exception as exc:
                            ui.notify(
                                f"Pre-reset backup skipped: {exc}",
                                type="warning",
                                position="top",
                            )
                    try:
                        new_pid = reset_to_fresh_pond(
                            pond_name=name,
                            volume_litres=int(round(float(vol))),
                            include_starter_tasks=bool(keep_starters_cb.value),
                            clean_demo_svgs=True,
                            media_dir=MEDIA_KOI_DIR,
                        )
                        app.storage.user["pond_id"] = new_pid
                        ui.notify(
                            f"Database cleared — ready for '{name}' ({int(round(float(vol))):,} L)!",
                            type="positive",
                            position="top",
                        )
                        reset_dialog.close()
                        ui.navigate.to("/")
                    except Exception as exc:
                        ui.notify(f"Reset failed: {exc}", type="negative", position="top")

                with ui.row().classes("w-full justify-end gap-2 pt-1"):
                    ui.button("Cancel", on_click=reset_dialog.close).props("flat").classes(
                        "min-h-[44px]"
                    )
                    ui.button(
                        "Clear & Start Fresh",
                        icon="restart_alt",
                        on_click=_confirm_reset,
                    ).props("color=negative unelevated").classes(
                        "min-h-[44px] px-4 rounded-lg font-semibold"
                    )

        with ui.card().props("flat bordered").classes(
            "w-full p-4 bg-white border-slate-200 rounded-xl gap-2"
        ):
            with ui.row().classes(
                "w-full items-center justify-between flex-wrap gap-2"
            ):
                with ui.column().classes("gap-0 min-w-0 flex-1"):
                    ui.label("Start Fresh / Clear Demo Data").classes(
                        "text-base font-semibold text-slate-900"
                    )
                    ui.label(
                        "Wipe sample records and begin tracking your own pond (keeps your JBL colour calibration)."
                    ).classes("text-xs text-slate-500")
                ui.button(
                    "Clear Demo Data",
                    icon="restart_alt",
                    on_click=reset_dialog.open,
                ).props("outline color=negative").classes("min-h-[44px] px-4 rounded-lg shrink-0")
