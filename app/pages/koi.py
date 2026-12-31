from __future__ import annotations

from datetime import datetime
from pathlib import Path
import re
from typing import Any

from nicegui import events, ui

from app.charts import build_koi_growth_figure
from app.chemistry import calculate_dosage
from app.components.layout import page_shell
from app.config import MEDIA_KOI_DIR
from app.db import (
    add_koi_measurement,
    add_treatment,
    create_koi,
    delete_koi,
    get_koi,
    list_koi,
    list_koi_measurements,
    list_ponds,
    list_treatments,
    update_koi,
    update_koi_measurement,
    update_koi_status,
)

STATUS_BADGE = {
    "active": ("Active", "bg-emerald-100 text-emerald-800 border border-emerald-200"),
    "quarantine": ("Quarantine", "bg-amber-100 text-amber-900 border border-amber-200"),
    "rehomed": ("Rehomed", "bg-slate-100 text-slate-700 border border-slate-200"),
    "deceased": ("Deceased", "bg-red-100 text-red-800 border border-red-200"),
}

ALLOWED_IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".svg"}


def _sanitize_filename(original_name: str, koi_id: int) -> str:
    path = Path(original_name)
    ext = path.suffix.lower() if path.suffix.lower() in ALLOWED_IMAGE_EXTS else ".jpg"
    stem = re.sub(r"[^a-zA-Z0-9_-]+", "_", path.stem).strip("_")[:32] or "photo"
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    return f"koi_{koi_id}_{stamp}_{stem}{ext}"


@ui.page("/koi")
def koi_page() -> None:
    with page_shell("/koi", "Koi Roster & Health") as pond:
        if pond is None:
            ui.label("Create or seed a pond before managing koi.").classes(
                "text-sm text-slate-600"
            )
            return

        pond_id = int(pond["id"])
        volume_litres = int(pond["volume_litres"])

        view_state: dict[str, Any] = {
            "scope": "all",  # "pond" or "all"
            "status_filter": "all",
        }

        # Detail dialog (populated dynamically when a koi card is opened)
        detail_dialog = ui.dialog().props("maximized-xs")
        delete_koi_dialog = ui.dialog()

        def open_delete_koi_confirm(fish: dict[str, Any]) -> None:
            fid = int(fish["id"])
            fname = str(fish["name"])
            fvariety = str(fish["variety"])
            delete_koi_dialog.clear()
            with delete_koi_dialog:
                with ui.card().classes(
                    "w-full max-w-sm p-4 sm:p-5 bg-white rounded-2xl gap-3"
                ).style("background-color: #ffffff;"):
                    with ui.row().classes("w-full items-center justify-between no-wrap"):
                        ui.label("Delete Koi?").classes(
                            "text-base font-bold text-slate-900"
                        )
                        ui.button(icon="close", on_click=delete_koi_dialog.close).props(
                            "flat round dense"
                        ).classes("min-h-[44px] min-w-[44px]")

                    ui.label(
                        f"Permanently delete '{fname}' ({fvariety}) and its growth/photo timeline? "
                        "Pond health treatment logs will be kept."
                    ).classes("text-xs text-slate-600 leading-relaxed")

                    def _confirm_delete_koi() -> None:
                        delete_koi(fid)
                        delete_koi_dialog.close()
                        detail_dialog.close()
                        ui.notify(
                            f"Deleted {fname}",
                            type="info",
                            position="top",
                        )
                        render_koi_grid.refresh()
                        render_treatments_list.refresh()
                        _refresh_target_options()

                    with ui.row().classes("w-full justify-end gap-2 pt-1"):
                        ui.button(
                            "Cancel", on_click=delete_koi_dialog.close
                        ).props("flat").classes("min-h-[44px] px-3")
                        ui.button(
                            "Delete Koi",
                            icon="delete",
                            on_click=_confirm_delete_koi,
                        ).props("color=negative unelevated").classes(
                            "min-h-[44px] px-4 rounded-lg font-semibold"
                        )

            delete_koi_dialog.open()

        def open_koi_detail(koi_id: int) -> None:
            detail_dialog.clear()
            draft: dict[str, Any] = {
                "date": datetime.now().strftime("%Y-%m-%d"),
                "length_cm": None,
                "weight_g": None,
                "notes": "",
                "pending_photo_meas_id": None,
                "last_uploaded_name": None,
                "editing": False,
            }
            with detail_dialog:
                with ui.card().classes(
                    "w-full max-w-2xl p-4 sm:p-5 bg-white rounded-2xl gap-4 max-h-[90vh] overflow-y-auto"
                ).style("background-color: #ffffff;"):
                    @ui.refreshable
                    def render_detail_body() -> None:
                        fish = get_koi(koi_id)
                        if fish is None:
                            ui.label("Koi record not found.")
                            return

                        measurements = list_koi_measurements(koi_id)
                        latest_photo = next(
                            (
                                m["photo_path"]
                                for m in reversed(measurements)
                                if m.get("photo_path")
                            ),
                            None,
                        )
                        status_lbl, status_cls = STATUS_BADGE.get(
                            fish["status"], STATUS_BADGE["active"]
                        )

                        # Dialog header
                        with ui.row().classes(
                            "w-full items-start justify-between gap-2 no-wrap"
                        ):
                            with ui.column().classes("gap-0.5 min-w-0"):
                                with ui.row().classes("items-center gap-2 flex-wrap"):
                                    ui.label(fish["name"]).classes(
                                        "text-xl font-bold text-slate-900"
                                    )
                                    ui.label(status_lbl).classes(
                                        f"text-[11px] font-semibold px-2.5 py-0.5 rounded-full {status_cls}"
                                    )
                                ui.label(
                                    f"{fish['variety']} · {fish['pond_name']}"
                                    + (f" · Breeder: {fish['breeder']}" if fish.get("breeder") else "")
                                ).classes("text-xs text-slate-500")

                            with ui.row().classes("items-center gap-1 shrink-0 no-wrap"):
                                ui.button(
                                    "Edit" if not draft["editing"] else "Close Edit",
                                    icon="edit",
                                    on_click=lambda: (
                                        draft.__setitem__("editing", not draft["editing"]),
                                        render_detail_body.refresh(),
                                    ),
                                ).props("outline color=primary no-caps").style(
                                    "min-height: 44px;"
                                ).classes(
                                    "min-h-[44px] px-3 rounded-lg text-xs font-semibold"
                                )
                                ui.button(
                                    icon="delete_outline",
                                    on_click=lambda _e, f=fish: open_delete_koi_confirm(f),
                                ).props("flat round dense color=negative").tooltip(
                                    "Delete Koi"
                                ).classes("min-h-[44px] min-w-[44px]")
                                ui.button(
                                    icon="close", on_click=detail_dialog.close
                                ).props("flat round dense").classes("min-h-[44px] min-w-[44px]")

                        # Inline Edit Fish Details Card (when editing toggled on)
                        if draft["editing"]:
                            all_ponds = list_ponds()
                            pond_choices = {int(p["id"]): str(p["name"]) for p in all_ponds}
                            with ui.card().props("flat bordered").classes(
                                "w-full p-3.5 bg-teal-50/40 border-teal-200 rounded-xl gap-3"
                            ):
                                ui.label("Edit Fish Details").classes(
                                    "text-sm font-bold text-slate-900"
                                )
                                with ui.element("div").classes(
                                    "grid grid-cols-1 sm:grid-cols-2 gap-2.5 w-full"
                                ):
                                    e_name = ui.input(
                                        label="Name",
                                        value=str(fish["name"]),
                                    ).props("outlined dense bg-color=white")
                                    e_variety = ui.input(
                                        label="Variety",
                                        value=str(fish["variety"]),
                                    ).props("outlined dense bg-color=white")
                                    e_breeder = ui.input(
                                        label="Breeder (optional)",
                                        value=str(fish.get("breeder") or ""),
                                    ).props("outlined dense bg-color=white")
                                    e_pond = ui.select(
                                        options=pond_choices,
                                        value=int(fish["pond_id"]),
                                        label="Pond",
                                    ).props("outlined dense bg-color=white")
                                    e_acquired = ui.input(
                                        label="Acquired Date",
                                        value=str(fish.get("acquired_date") or "")[:10],
                                    ).props("type=date outlined dense bg-color=white")
                                    e_size = ui.number(
                                        label="Purchase Size (cm)",
                                        value=float(fish["purchase_size_cm"])
                                        if fish.get("purchase_size_cm") is not None
                                        else None,
                                        min=0.5,
                                        step=0.5,
                                    ).props("outlined dense bg-color=white")
                                    e_status = ui.select(
                                        options={
                                            "active": "Active",
                                            "quarantine": "Quarantine",
                                            "rehomed": "Rehomed",
                                            "deceased": "Deceased",
                                        },
                                        value=str(fish["status"]),
                                        label="Status",
                                    ).props("outlined dense bg-color=white")
                                e_notes = ui.input(
                                    label="Notes (optional)",
                                    value=str(fish.get("notes") or ""),
                                ).props("outlined dense bg-color=white").classes("w-full")

                                def _save_fish_edits() -> None:
                                    new_name = (e_name.value or "").strip()
                                    new_variety = (e_variety.value or "").strip()
                                    if not new_name or not new_variety:
                                        ui.notify(
                                            "Name and variety are required.",
                                            type="warning",
                                            position="top",
                                        )
                                        return
                                    if e_size.value is not None and float(e_size.value) <= 0:
                                        ui.notify(
                                            "Purchase size must be greater than 0 cm.",
                                            type="warning",
                                            position="top",
                                        )
                                        return
                                    try:
                                        update_koi(
                                            koi_id,
                                            pond_id=int(e_pond.value or fish["pond_id"]),
                                            name=new_name,
                                            variety=new_variety,
                                            breeder=(e_breeder.value or "").strip() or None,
                                            acquired_date=(e_acquired.value or "").strip() or None,
                                            purchase_size_cm=float(e_size.value)
                                            if e_size.value is not None
                                            else None,
                                            status=str(e_status.value or fish["status"]),
                                            notes=(e_notes.value or "").strip() or None,
                                        )
                                        draft["editing"] = False
                                        ui.notify(
                                            f"Updated details for {new_name}",
                                            type="positive",
                                            position="top",
                                        )
                                        render_detail_body.refresh()
                                        render_koi_grid.refresh()
                                        _refresh_target_options()
                                    except Exception as exc:
                                        ui.notify(
                                            f"Could not update koi: {exc}",
                                            type="negative",
                                            position="top",
                                        )

                                with ui.row().classes(
                                    "w-full items-center justify-between flex-wrap gap-2 pt-1"
                                ):
                                    ui.button(
                                        "Delete Koi",
                                        icon="delete",
                                        on_click=lambda _e, f=fish: open_delete_koi_confirm(f),
                                    ).props("flat color=negative dense no-caps").classes(
                                        "min-h-[44px] px-3 rounded-lg text-xs font-semibold"
                                    )
                                    with ui.row().classes("gap-2"):
                                        ui.button(
                                            "Cancel",
                                            on_click=lambda: (
                                                draft.__setitem__("editing", False),
                                                render_detail_body.refresh(),
                                            ),
                                        ).props("flat").classes("min-h-[44px] px-3")
                                        ui.button(
                                            "Save Details",
                                            icon="save",
                                            on_click=_save_fish_edits,
                                        ).props("color=primary unelevated").classes(
                                            "min-h-[44px] px-4 rounded-lg font-semibold"
                                        )

                        # Thumbnail + status selector
                        with ui.element("div").classes(
                            "grid grid-cols-1 sm:grid-cols-2 gap-3 w-full items-center"
                        ):
                            if latest_photo:
                                ui.image(f"/media/koi/{latest_photo}").classes(
                                    "w-full h-40 object-cover rounded-xl border border-slate-200 bg-slate-900"
                                )
                            else:
                                with ui.column().classes(
                                    "w-full h-40 rounded-xl bg-slate-100 border border-slate-200 items-center justify-center"
                                ):
                                    ui.icon("set_meal", size="40px").classes("text-slate-400")
                                    ui.label("No photo uploaded yet").classes("text-xs text-slate-500")

                            with ui.column().classes("gap-2 w-full"):
                                if fish.get("acquired_date"):
                                    ui.label(f"Acquired: {fish['acquired_date']}").classes(
                                        "text-xs text-slate-600"
                                    )
                                if fish.get("purchase_size_cm"):
                                    ui.label(
                                        f"Purchase Size: {float(fish['purchase_size_cm']):.1f} cm"
                                    ).classes("text-xs text-slate-600")
                                if fish.get("notes"):
                                    ui.label(fish["notes"]).classes(
                                        "text-xs text-slate-600 italic"
                                    )

                                def _change_status(e: Any) -> None:
                                    if e.value:
                                        update_koi_status(koi_id, str(e.value))
                                        ui.notify(
                                            f"Updated {fish['name']} status to {e.value}",
                                            type="positive",
                                            position="top",
                                        )
                                        render_detail_body.refresh()
                                        render_koi_grid.refresh()

                                ui.select(
                                    options={
                                        "active": "Active",
                                        "quarantine": "Quarantine",
                                        "rehomed": "Rehomed",
                                        "deceased": "Deceased",
                                    },
                                    value=fish["status"],
                                    label="Status",
                                    on_change=_change_status,
                                ).props("outlined dense").classes("w-full")

                        # Plotly Growth Curve
                        growth_fig = build_koi_growth_figure(measurements, fish["name"])
                        with ui.card().props("flat bordered").classes(
                            "w-full p-2 bg-slate-50 border-slate-200 rounded-xl overflow-hidden"
                        ):
                            ui.plotly(growth_fig).classes("w-full")

                        # Add Measurement & Local Photo Upload
                        with ui.card().props("flat bordered").classes(
                            "w-full p-3.5 bg-white border-slate-200 rounded-xl gap-3"
                        ):
                            ui.label("Log Measurement & Photo").classes(
                                "text-sm font-bold text-slate-900"
                            )
                            with ui.element("div").classes(
                                "grid grid-cols-1 sm:grid-cols-3 gap-2.5 w-full"
                            ):
                                m_date = ui.input(
                                    label="Date",
                                    value=draft["date"],
                                    on_change=lambda e: draft.__setitem__("date", e.value or ""),
                                ).props("outlined dense")
                                m_len = ui.number(
                                    label="Length (cm)",
                                    value=draft["length_cm"],
                                    min=1.0,
                                    max=120.0,
                                    step=0.5,
                                    on_change=lambda e: draft.__setitem__(
                                        "length_cm",
                                        float(e.value) if e.value is not None else None,
                                    ),
                                ).props("outlined dense")
                                m_wt = ui.number(
                                    label="Weight (g)",
                                    value=draft["weight_g"],
                                    min=10.0,
                                    step=50.0,
                                    on_change=lambda e: draft.__setitem__(
                                        "weight_g",
                                        float(e.value) if e.value is not None else None,
                                    ),
                                ).props("outlined dense")

                            m_notes = ui.input(
                                label="Notes (optional)",
                                value=draft["notes"],
                                placeholder="e.g. Bowl check, strong shiroji",
                                on_change=lambda e: draft.__setitem__("notes", e.value or ""),
                            ).props("outlined dense").classes("w-full")

                            status_msg = (
                                f"Photo saved to {fish['name']}: {draft['last_uploaded_name']}"
                                if draft["last_uploaded_name"]
                                else "Uploaded photos save immediately to this fish (in media/koi/)."
                            )
                            status_cls = (
                                "text-xs font-medium text-emerald-700"
                                if draft["last_uploaded_name"]
                                else "text-xs text-slate-500"
                            )
                            ui.label(status_msg).classes(status_cls)

                            async def _handle_upload(e: events.UploadEventArguments) -> None:
                                try:
                                    MEDIA_KOI_DIR.mkdir(parents=True, exist_ok=True)
                                    safe_name = _sanitize_filename(e.file.name, koi_id)
                                    dest = MEDIA_KOI_DIR / safe_name
                                    await e.file.save(dest)

                                    measured_at = (draft["date"] or "").strip() or None
                                    length_val = draft["length_cm"]
                                    weight_val = draft["weight_g"]
                                    notes_val = (draft["notes"] or "").strip() or None

                                    meas_id = add_koi_measurement(
                                        koi_id,
                                        measured_at=measured_at,
                                        length_cm=length_val,
                                        weight_g=weight_val,
                                        photo_path=safe_name,
                                        notes=notes_val,
                                    )
                                    draft["last_uploaded_name"] = safe_name
                                    if length_val is None and weight_val is None and notes_val is None:
                                        draft["pending_photo_meas_id"] = meas_id
                                    else:
                                        draft["pending_photo_meas_id"] = None
                                        draft["length_cm"] = None
                                        draft["weight_g"] = None
                                        draft["notes"] = ""

                                    ui.notify(
                                        f"Photo saved to {fish['name']}",
                                        type="positive",
                                        position="top",
                                    )
                                    render_detail_body.refresh()
                                    render_koi_grid.refresh()
                                except Exception as exc:
                                    ui.notify(
                                        f"Photo upload failed: {exc}",
                                        type="negative",
                                        position="top",
                                    )

                            ui.upload(
                                label="Upload Koi Photo",
                                auto_upload=True,
                                max_files=1,
                                on_upload=_handle_upload,
                            ).props("accept=image/* flat bordered color=teal").classes("w-full")

                            def _save_measurement() -> None:
                                length_val = float(m_len.value) if m_len.value is not None else None
                                weight_val = float(m_wt.value) if m_wt.value is not None else None
                                notes_val = (m_notes.value or "").strip() or None
                                measured_at = (m_date.value or "").strip() or None

                                if length_val is None and weight_val is None and not notes_val:
                                    if draft["pending_photo_meas_id"] is not None:
                                        ui.notify(
                                            f"Photo is already saved to {fish['name']}.",
                                            type="info",
                                            position="top",
                                        )
                                        return
                                    ui.notify(
                                        "Enter a length, weight, or upload a photo.",
                                        type="warning",
                                        position="top",
                                    )
                                    return

                                if draft["pending_photo_meas_id"] is not None:
                                    update_koi_measurement(
                                        int(draft["pending_photo_meas_id"]),
                                        measured_at=measured_at,
                                        length_cm=length_val,
                                        weight_g=weight_val,
                                        notes=notes_val,
                                    )
                                    draft["pending_photo_meas_id"] = None
                                else:
                                    add_koi_measurement(
                                        koi_id,
                                        measured_at=measured_at,
                                        length_cm=length_val,
                                        weight_g=weight_val,
                                        notes=notes_val,
                                    )

                                draft["length_cm"] = None
                                draft["weight_g"] = None
                                draft["notes"] = ""
                                ui.notify(
                                    f"Saved measurement for {fish['name']}",
                                    type="positive",
                                    position="top",
                                )
                                render_detail_body.refresh()
                                render_koi_grid.refresh()

                            ui.button(
                                "Save Measurement",
                                icon="straighten",
                                on_click=_save_measurement,
                            ).props("color=primary unelevated").classes("min-h-[44px] px-4 rounded-lg")

                        # Fish-specific treatments
                        fish_treatments = list_treatments(koi_id=koi_id)
                        if fish_treatments:
                            with ui.column().classes("w-full gap-1.5"):
                                ui.label("Recorded Treatments").classes(
                                    "text-sm font-bold text-slate-900"
                                )
                                for tr in fish_treatments:
                                    with ui.card().props("flat bordered").classes(
                                        "w-full p-2.5 bg-slate-50 border-slate-200 rounded-lg"
                                    ):
                                        dose_txt = (
                                            f" · {float(tr['total_dose_applied']):g} {tr.get('dose_unit') or ''}".strip()
                                            if tr.get("total_dose_applied") is not None
                                            else ""
                                        )
                                        ui.label(
                                            f"{tr.get('treatment_name') or 'Observation'}{dose_txt}"
                                        ).classes("text-xs font-semibold text-slate-900")
                                        ui.label(tr["diagnosis_or_notes"]).classes(
                                            "text-xs text-slate-600"
                                        )

                    render_detail_body()
            detail_dialog.open()

        # Add Koi Dialog
        add_koi_dialog = ui.dialog()
        add_photo_state: dict[str, Any] = {"bytes": None, "filename": None}
        with add_koi_dialog:
            with ui.card().classes(
                "w-full max-w-md p-5 bg-white rounded-2xl gap-3 max-h-[90vh] overflow-y-auto"
            ):
                ui.label(f"Add Koi to {pond['name']}").classes("text-lg font-bold text-slate-900")
                k_name = ui.input(label="Name", placeholder="e.g. Beni").props("outlined dense").classes("w-full")
                k_variety = ui.input(label="Variety", placeholder="e.g. Kohaku, Showa, Chagoi").props("outlined dense").classes("w-full")
                k_breeder = ui.input(label="Breeder (optional)", placeholder="e.g. Sakai, Dainichi").props("outlined dense").classes("w-full")
                with ui.element("div").classes("grid grid-cols-2 gap-3 w-full"):
                    k_size = ui.number(label="Purchase Size (cm)", value=None, min=1.0, step=1.0).props("outlined dense")
                    k_status = ui.select(
                        options={"active": "Active", "quarantine": "Quarantine"},
                        value="active",
                        label="Status",
                    ).props("outlined dense")
                k_notes = ui.input(label="Notes (optional)").props("outlined dense").classes("w-full")
                k_photo_status = ui.label("Optional: attach a photo for this koi.").classes(
                    "text-xs text-slate-500"
                )

                async def _stage_new_koi_photo(e: events.UploadEventArguments) -> None:
                    try:
                        add_photo_state["bytes"] = await e.file.read()
                        add_photo_state["filename"] = e.file.name
                        k_photo_status.set_text(f"Photo attached: {e.file.name}")
                    except Exception as exc:
                        ui.notify(f"Could not read photo: {exc}", type="negative", position="top")

                k_upload = ui.upload(
                    label="Koi Photo (optional)",
                    auto_upload=True,
                    max_files=1,
                    on_upload=_stage_new_koi_photo,
                ).props("accept=image/* flat bordered color=teal").classes("w-full")

                def _reset_add_form() -> None:
                    k_name.value = ""
                    k_variety.value = ""
                    k_breeder.value = ""
                    k_size.value = None
                    k_notes.value = ""
                    add_photo_state["bytes"] = None
                    add_photo_state["filename"] = None
                    k_photo_status.set_text("Optional: attach a photo for this koi.")
                    k_upload.reset()

                def _create_koi() -> None:
                    name = (k_name.value or "").strip()
                    variety = (k_variety.value or "").strip()
                    if not name or not variety:
                        ui.notify("Name and variety are required.", type="warning", position="top")
                        return
                    kid = create_koi(
                        pond_id=pond_id,
                        name=name,
                        variety=variety,
                        breeder=(k_breeder.value or "").strip() or None,
                        acquired_date=datetime.now().strftime("%Y-%m-%d"),
                        purchase_size_cm=float(k_size.value) if k_size.value is not None else None,
                        status=str(k_status.value),
                        notes=(k_notes.value or "").strip() or None,
                    )
                    saved_photo_name: str | None = None
                    if add_photo_state["bytes"] and add_photo_state["filename"]:
                        MEDIA_KOI_DIR.mkdir(parents=True, exist_ok=True)
                        saved_photo_name = _sanitize_filename(str(add_photo_state["filename"]), kid)
                        (MEDIA_KOI_DIR / saved_photo_name).write_bytes(add_photo_state["bytes"])

                    if k_size.value is not None or saved_photo_name is not None:
                        add_koi_measurement(
                            kid,
                            length_cm=float(k_size.value) if k_size.value is not None else None,
                            photo_path=saved_photo_name,
                            notes="Initial arrival measurement" if k_size.value is not None else None,
                        )
                    ui.notify(f"Added {name} ({variety})", type="positive", position="top")
                    _reset_add_form()
                    add_koi_dialog.close()
                    render_koi_grid.refresh()
                    _refresh_target_options()

                with ui.row().classes("w-full justify-end gap-2 mt-1"):
                    ui.button(
                        "Cancel",
                        on_click=lambda: (_reset_add_form(), add_koi_dialog.close()),
                    ).props("flat").classes("min-h-[44px]")
                    ui.button("Save Koi", icon="add", on_click=_create_koi).props(
                        "color=primary unelevated"
                    ).classes("min-h-[44px] px-4 rounded-lg")

        # Top toolbar: Scope toggle + Add Koi
        with ui.row().classes("w-full items-center justify-between flex-wrap gap-2"):
            @ui.refreshable
            def render_scope_buttons() -> None:
                with ui.row().classes("gap-2 flex-wrap"):
                    for sc_key, sc_lbl in (("all", "All Ponds"), ("pond", pond["name"])):
                        active = view_state["scope"] == sc_key
                        cls = (
                            "min-h-[44px] px-3.5 rounded-lg font-semibold bg-teal-700 text-white text-xs"
                            if active
                            else "min-h-[44px] px-3.5 rounded-lg bg-white border border-slate-200 text-slate-700 text-xs"
                        )

                        def _set_scope(v: str = sc_key) -> None:
                            view_state["scope"] = v
                            render_scope_buttons.refresh()
                            render_koi_grid.refresh()

                        ui.button(sc_lbl, on_click=_set_scope).props("flat no-caps").classes(cls)

            render_scope_buttons()

            ui.button(
                "Add Koi",
                icon="add",
                on_click=add_koi_dialog.open,
            ).props("color=primary unelevated").classes("min-h-[44px] px-4 rounded-lg")

        # Responsive Koi Card Grid
        @ui.refreshable
        def render_koi_grid() -> None:
            filter_pond_id = pond_id if view_state["scope"] == "pond" else None
            fish_list = list_koi(pond_id=filter_pond_id)
            if not fish_list:
                with ui.card().props("flat bordered").classes(
                    "w-full p-6 bg-white border-slate-200 rounded-xl"
                ):
                    ui.label("No koi recorded yet in this view.").classes(
                        "text-sm text-slate-500"
                    )
                return

            with ui.element("div").classes(
                "grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4 w-full"
            ):
                for fish in fish_list:
                    fid = int(fish["id"])
                    status_lbl, status_cls = STATUS_BADGE.get(
                        fish["status"], STATUS_BADGE["active"]
                    )
                    length_val = fish.get("latest_length_cm") or fish.get("purchase_size_cm")
                    weight_val = fish.get("latest_weight_g")
                    photo = fish.get("latest_photo_path")

                    with ui.card().props("flat bordered").classes(
                        "w-full p-0 bg-white border-slate-200 rounded-xl overflow-hidden cursor-pointer hover:shadow-md transition-shadow"
                    ).on("click", lambda _e, kid=fid: open_koi_detail(kid)):
                        if photo:
                            ui.image(f"/media/koi/{photo}").classes(
                                "w-full h-36 object-cover bg-slate-900"
                            )
                        else:
                            with ui.column().classes(
                                "w-full h-36 bg-slate-100 items-center justify-center"
                            ):
                                ui.icon("set_meal", size="36px").classes("text-slate-400")

                        with ui.column().classes("w-full p-3.5 gap-1.5"):
                            with ui.row().classes(
                                "w-full items-center justify-between gap-2 no-wrap"
                            ):
                                ui.label(fish["name"]).classes(
                                    "text-base font-bold text-slate-900 truncate"
                                )
                                ui.label(status_lbl).classes(
                                    f"text-[11px] font-semibold px-2 py-0.5 rounded-full shrink-0 {status_cls}"
                                )

                            ui.label(
                                f"{fish['variety']}"
                                + (f" · {fish['breeder']}" if fish.get("breeder") else "")
                            ).classes("text-xs text-slate-600 truncate")

                            with ui.row().classes(
                                "w-full items-center justify-between pt-1 border-t border-slate-100 mt-1"
                            ):
                                size_str = (
                                    f"{float(length_val):.1f} cm"
                                    if length_val is not None
                                    else "Size —"
                                )
                                if weight_val is not None:
                                    size_str += f" · {float(weight_val):,.0f} g"
                                ui.label(size_str).classes("text-xs font-semibold text-teal-800")
                                ui.label(fish["pond_name"]).classes(
                                    "text-[11px] text-slate-400 truncate max-w-[120px]"
                                )

        render_koi_grid()

        # Health Treatments Log with Live Dosage Calculator
        def _build_target_options() -> dict[int, str]:
            opts: dict[int, str] = {0: f"Whole Pond ({pond['name']})"}
            for f in list_koi(pond_id=pond_id):
                opts[int(f["id"])] = f"{f['name']} ({f['variety']})"
            return opts

        target_options = _build_target_options()

        def _refresh_target_options() -> None:
            new_opts = _build_target_options()
            tr_target.options = new_opts
            if tr_target.value not in new_opts:
                tr_target.value = 0
            tr_target.update()

        with ui.card().props("flat bordered").classes(
            "w-full p-4 bg-white border-slate-200 rounded-xl gap-3 mt-1"
        ):
            with ui.row().classes("w-full items-center justify-between flex-wrap gap-2"):
                ui.label("Health & Treatment Log (Live Dosage Calculator)").classes(
                    "text-base font-bold text-slate-900"
                )
                ui.label(f"Pond Volume: {volume_litres:,} L").classes(
                    "text-xs font-semibold text-teal-800 bg-teal-50 px-2.5 py-1 rounded-full"
                )

            with ui.element("div").classes("grid grid-cols-1 sm:grid-cols-2 gap-3 w-full"):
                tr_target = ui.select(
                    options=target_options,
                    value=0,
                    label="Target",
                ).props("outlined dense")
                tr_name = ui.input(
                    label="Treatment Name",
                    placeholder="e.g. Kusuri Fluke-M, Pond Salt",
                ).props("outlined dense")

            with ui.element("div").classes("grid grid-cols-2 sm:grid-cols-3 gap-3 w-full"):
                tr_rate = ui.number(
                    label="Dosage per 1,000 L",
                    value=10.0,
                    min=0.0,
                    step=0.5,
                ).props("outlined dense")
                tr_unit = ui.select(
                    options={"ml": "ml", "g": "g", "kg": "kg"},
                    value="ml",
                    label="Unit",
                ).props("outlined dense")

                dose_preview_card = ui.card().props("flat bordered").classes(
                    "col-span-2 sm:col-span-1 p-2.5 bg-teal-50 border-teal-200 rounded-lg justify-center"
                )
                with dose_preview_card:
                    ui.label("Calculated Total Dose").classes(
                        "text-[11px] font-semibold uppercase text-teal-700"
                    )
                    dose_preview_lbl = ui.label(
                        f"{calculate_dosage(volume_litres, 10.0):g} ml"
                    ).classes("text-lg font-extrabold text-teal-900 leading-tight")

            def _refresh_dosage(_e: Any = None) -> None:
                rate = tr_rate.value
                unit = tr_unit.value or "ml"
                if rate is None or float(rate) < 0:
                    dose_preview_lbl.set_text("—")
                    return
                total = calculate_dosage(volume_litres, float(rate))
                dose_preview_lbl.set_text(f"{total:g} {unit}")

            tr_rate.on_value_change(_refresh_dosage)
            tr_unit.on_value_change(_refresh_dosage)

            tr_notes = ui.input(
                label="Diagnosis / Observation Notes",
                placeholder="e.g. Scrape findings, behaviour, treatment course",
            ).props("outlined dense").classes("w-full")

            def _log_treatment() -> None:
                notes = (tr_notes.value or "").strip()
                if not notes:
                    ui.notify("Enter diagnosis or observation notes.", type="warning", position="top")
                    return
                rate_val = float(tr_rate.value) if tr_rate.value is not None else None
                total_val = (
                    calculate_dosage(volume_litres, rate_val)
                    if rate_val is not None
                    else None
                )
                selected_koi = int(tr_target.value) if tr_target.value else 0
                add_treatment(
                    pond_id=pond_id,
                    diagnosis_or_notes=notes,
                    koi_id=selected_koi if selected_koi > 0 else None,
                    treatment_name=(tr_name.value or "").strip() or None,
                    dosage_per_1000l=rate_val,
                    total_dose_applied=total_val,
                    dose_unit=str(tr_unit.value or "ml"),
                )
                ui.notify(
                    f"Logged treatment ({total_val:g} {tr_unit.value})"
                    if total_val is not None
                    else "Logged health observation",
                    type="positive",
                    position="top",
                )
                tr_name.value = ""
                tr_notes.value = ""
                render_treatments_list.refresh()

            ui.button(
                "Log Treatment",
                icon="medication",
                on_click=_log_treatment,
            ).props("color=primary unelevated").classes("min-h-[44px] px-5 rounded-lg")

            @ui.refreshable
            def render_treatments_list() -> None:
                treatments = list_treatments()
                if not treatments:
                    ui.label("No treatments recorded yet.").classes("text-xs text-slate-500")
                    return
                ui.separator().classes("my-1")
                ui.label("Treatment History").classes("text-sm font-bold text-slate-800")
                for tr in treatments[:10]:
                    ts_txt = str(tr["started_at"])[:10]
                    target_txt = tr.get("koi_name") or tr["pond_name"]
                    dose_txt = (
                        f"{float(tr['total_dose_applied']):g} {tr.get('dose_unit') or ''}".strip()
                        if tr.get("total_dose_applied") is not None
                        else "Observation"
                    )
                    with ui.row().classes(
                        "w-full items-start justify-between gap-2 py-2 border-b border-slate-100 last:border-b-0 flex-wrap"
                    ):
                        with ui.column().classes("gap-0.5 min-w-0 flex-1"):
                            with ui.row().classes("items-center gap-2 flex-wrap"):
                                ui.label(tr.get("treatment_name") or "Health Note").classes(
                                    "text-sm font-semibold text-slate-900"
                                )
                                ui.label(dose_txt).classes(
                                    "text-[11px] font-semibold px-2 py-0.5 rounded-full bg-teal-50 text-teal-800"
                                )
                                ui.label(target_txt).classes(
                                    "text-[11px] text-slate-500"
                                )
                            ui.label(tr["diagnosis_or_notes"]).classes("text-xs text-slate-600")
                        ui.label(ts_txt).classes("text-xs text-slate-400 shrink-0")

            render_treatments_list()
