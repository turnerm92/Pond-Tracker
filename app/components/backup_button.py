from __future__ import annotations

from datetime import datetime
from nicegui import run, ui

from app.backup import create_snapshot, get_latest_snapshot
from app.config import BACKUP_DIR


def _format_last_backup() -> str:
    latest = get_latest_snapshot(BACKUP_DIR)
    if not latest:
        return "No backup yet"
    ts = datetime.fromtimestamp(latest.stat().st_mtime)
    size_kb = latest.stat().st_size / 1024
    return f"Last backup: {ts:%d %b %Y, %H:%M} ({size_kb:.1f} KB)"


def render_backup_control() -> None:
    """Render a mobile-friendly backup card with status and one-tap snapshot button."""
    with ui.card().classes("w-full p-4 gap-2"):
        with ui.row().classes("w-full items-center justify-between flex-wrap gap-2"):
            with ui.column().classes("gap-0"):
                ui.label("Database Backup").classes("text-base font-semibold")
                status_label = ui.label(_format_last_backup()).classes(
                    "text-xs text-slate-500"
                )
                ui.label(f"Folder: {BACKUP_DIR}").classes(
                    "text-xs text-slate-400 break-all"
                )

            async def handle_backup() -> None:
                backup_btn.disable()
                backup_btn.props("loading")
                try:
                    result = await run.io_bound(create_snapshot)
                    status_label.set_text(_format_last_backup())
                    msg = f"Saved {result.path.name} ({result.size_kb} KB)"
                    if result.pruned_count:
                        msg += f" — pruned {result.pruned_count} old snapshot(s)"
                    ui.notify(msg, type="positive", position="top")
                except Exception as exc:
                    ui.notify(
                        f"Backup failed: {exc}",
                        type="negative",
                        position="top",
                        timeout=6000,
                    )
                finally:
                    backup_btn.props(remove="loading")
                    backup_btn.enable()

            backup_btn = (
                ui.button("Backup Now", icon="backup", on_click=handle_backup)
                .props("color=teal unelevated")
                .classes("min-h-[44px] px-4")
            )
