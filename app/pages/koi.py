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
    get_koi,
    list_koi,
    list_koi_measurements,
    list_treatments,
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
        detail_container = ui.column().classes("w-full")

        def open_koi_detail(koi_id: int) -> None:
            detail_dialog.clear()
            with detail_dialog:
                with ui.card().classes(
                    "w-full max-w-2xl p-4 sm:p-5 bg-white rounded-2xl gap-4 max-h-[90vh] overflow-y-auto"
                ):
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

                            ui.button(
                                icon="close", on_click=detail_dialog.close
                            ).props("flat round dense").classes("min-h-[44px] min-w-[44px]")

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
                        upload_state: dict[str, str | None] = {"photo_path": None}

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
                                    value=datetime.now().strftime("%Y-%m-%d"),
                                ).props("outlined dense")
                                m_len = ui.number(
                                    label="Length (cm)",
                                    value=None,
                                    min=1.0,
                                    max=120.0,
                                    step=0.5,
                                ).props("outlined dense")
                                m_wt = ui.number(
                                    label="Weight (g)",
                                    value=None,
                                    min=10.0,
                                    step=50.0,
                                ).props("outlined dense")

                            m_notes = ui.input(
                                label="Notes (optional)",
                                placeholder="e.g. Bowl check, strong shiroji",
                            ).props("outlined dense").classes("w-full")

                            photo_status = ui.label(
                                "Optional: upload a local koi photo (saved to media/koi/)."
                            ).classes("text-xs text-slate-500")

                            async def _handle_upload(e: events.UploadEventArguments) -> None:
                                try:
                                    MEDIA_KOI_DIR.mkdir(parents=True, exist_ok=True)
                                    safe_name = _sanitize_filename(e.file.name, koi_id)
                                    dest = MEDIA_KOI_DIR / safe_name
                                    await e.file.save(dest)
                                    upload_state["photo_path"] = safe_name
                                    photo_status.set_text(f"Uploaded photo ready: {safe_name}")
                                    ui.notify(
                                        f"Saved photo {safe_name}",
                                        type="positive",
                                        position="top",
                                    )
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
                                if length_val is None and weight_val is None and not upload_state["photo_path"]:
                                    ui.notify(
                                        "Enter a length, weight, or upload a photo.",
                                        type="warning",
                                        position="top",
                                    )
                                    return
                                add_koi_measurement(
                                    koi_id,
                                    measured_at=(m_date.value or "").strip() or None,
                                    length_cm=length_val,
                                    weight_g=weight_val,
                                    photo_path=upload_state["photo_path"],
                                    notes=(m_notes.value or "").strip() or None,
                                )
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
        with add_koi_dialog:
            with ui.card().classes("w-full max-w-md p-5 bg-white rounded-2xl gap-3"):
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
                    if k_size.value is not None:
                        add_koi_measurement(kid, length_cm=float(k_size.value), notes="Initial arrival measurement")
                    ui.notify(f"Added {name} ({variety})", type="positive", position="top")
                    k_name.value = ""
                    k_variety.value = ""
                    k_breeder.value = ""
                    k_size.value = None
                    k_notes.value = ""
                    add_koi_dialog.close()
                    render_koi_grid.refresh()

                with ui.row().classes("w-full justify-end gap-2 mt-1"):
                    ui.button("Cancel", on_click=add_koi_dialog.close).props("flat").classes("min-h-[44px]")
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
        pond_koi = list_koi(pond_id=pond_id)
        target_options: dict[int, str] = {0: f"Whole Pond ({pond['name']})"}
        for f in pond_koi:
            target_options[int(f["id"])] = f"{f['name']} ({f['variety']})"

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
