from __future__ import annotations

from typing import Any, Callable

from nicegui import ui

from app.calibration import (
    DEFAULT_JBL_HEX,
    JBL_CHART_SPECS,
    format_swatch_label,
    load_calibrated_hex_palettes,
    normalize_hex,
    pick_text_color,
    reset_chart_calibration,
    save_calibrated_hex_palettes,
)

EYEDROPPER_JS = """
<script>
window._jblCalImg = null;

window.jblLoadCardPhoto = function(input) {
  const file = input.files && input.files[0];
  if (!file) return;
  const reader = new FileReader();
  reader.onload = function(evt) {
    const img = new Image();
    img.onload = function() {
      window._jblCalImg = img;
      const canvas = document.getElementById('jbl-cal-canvas');
      const hint = document.getElementById('jbl-cal-hint');
      if (!canvas) return;
      const maxW = 640;
      const scale = Math.min(1, maxW / img.width);
      canvas.width = Math.round(img.width * scale);
      canvas.height = Math.round(img.height * scale);
      const ctx = canvas.getContext('2d', { willReadFrequently: true });
      ctx.drawImage(img, 0, 0, canvas.width, canvas.height);
      canvas.style.display = 'block';
      if (hint) hint.textContent = 'Tap directly on the centre of the highlighted colour circle to sample it (5x5 pixel average).';
    };
    img.src = evt.target.result;
  };
  reader.readAsDataURL(file);
};

window.jblSampleCanvas = function(ev) {
  const canvas = document.getElementById('jbl-cal-canvas');
  if (!canvas || !window._jblCalImg) return;
  const rect = canvas.getBoundingClientRect();
  const cx = Math.floor((ev.clientX - rect.left) * (canvas.width / rect.width));
  const cy = Math.floor((ev.clientY - rect.top) * (canvas.height / rect.height));
  const ctx = canvas.getContext('2d', { willReadFrequently: true });
  ctx.drawImage(window._jblCalImg, 0, 0, canvas.width, canvas.height);

  // Average a 5x5 pixel patch around the tap point to smooth camera grain
  const r0 = 2;
  const x0 = Math.max(0, cx - r0);
  const y0 = Math.max(0, cy - r0);
  const w = Math.min(canvas.width - x0, r0 * 2 + 1);
  const h = Math.min(canvas.height - y0, r0 * 2 + 1);
  const data = ctx.getImageData(x0, y0, w, h).data;
  let sr = 0, sg = 0, sb = 0, n = 0;
  for (let i = 0; i < data.length; i += 4) {
    sr += data[i];
    sg += data[i + 1];
    sb += data[i + 2];
    n += 1;
  }
  const toHex = (v) => Math.round(v / Math.max(1, n)).toString(16).padStart(2, '0');
  const hex = '#' + toHex(sr) + toHex(sg) + toHex(sb);

  // Draw clean sampling reticle
  ctx.beginPath();
  ctx.arc(cx, cy, 8, 0, Math.PI * 2);
  ctx.lineWidth = 3;
  ctx.strokeStyle = '#ffffff';
  ctx.stroke();
  ctx.beginPath();
  ctx.arc(cx, cy, 9.5, 0, Math.PI * 2);
  ctx.lineWidth = 1.5;
  ctx.strokeStyle = '#0f172a';
  ctx.stroke();

  emitEvent('jbl_swatch_sampled', { hex: hex });
};
</script>
"""


def build_calibrate_dialog(on_saved: Callable[[], None]) -> ui.dialog:
    """Create the interactive JBL PROAQUATEST colour calibration dialog."""
    ui.add_head_html(EYEDROPPER_JS)

    cal_state: dict[str, Any] = {
        "palettes": load_calibrated_hex_palettes(),
        "chart_key": "tan_mg_l",
        "swatch_idx": 0,
        "auto_advance": True,
    }

    chart_options = {k: v["title"] for k, v in JBL_CHART_SPECS.items()}
    dialog = ui.dialog().props("maximized-xs")

    def _active_spec() -> dict[str, Any]:
        return JBL_CHART_SPECS[cal_state["chart_key"]]

    def _active_label(idx: int | None = None) -> str:
        ck = cal_state["chart_key"]
        i = cal_state["swatch_idx"] if idx is None else idx
        vals = JBL_CHART_SPECS[ck]["values"]
        return format_swatch_label(ck, vals[i])

    def _on_photo_sample(e: Any) -> None:
        raw_hex = (e.args or {}).get("hex")
        if not raw_hex:
            return
        try:
            hex_val = normalize_hex(str(raw_hex))
        except ValueError:
            return
        ck = cal_state["chart_key"]
        idx = int(cal_state["swatch_idx"])
        lbl = _active_label(idx)
        cal_state["palettes"][ck][idx] = hex_val
        total = len(JBL_CHART_SPECS[ck]["values"])
        if cal_state["auto_advance"] and idx + 1 < total:
            cal_state["swatch_idx"] = idx + 1
        render_swatch_editor.refresh()
        ui.notify(
            f"Sampled {lbl} → {hex_val.upper()}",
            type="positive",
            position="top",
            timeout=1800,
        )

    ui.on("jbl_swatch_sampled", _on_photo_sample)

    with dialog:
        with ui.card().classes(
            "w-full max-w-2xl p-4 sm:p-5 bg-white rounded-2xl gap-3.5 max-h-[92vh] overflow-y-auto"
        ):
            # Header
            with ui.row().classes("w-full items-start justify-between gap-2 no-wrap"):
                with ui.column().classes("gap-0.5 min-w-0"):
                    ui.label("Calibrate JBL Colour Charts").classes(
                        "text-lg font-bold text-slate-900"
                    )
                    ui.label(
                        "Match your physical JBL laminated cards using a daylight photo eyedropper or direct colour picker."
                    ).classes("text-xs text-slate-500")
                ui.button(icon="close", on_click=dialog.close).props(
                    "flat round dense"
                ).classes("min-h-[44px] min-w-[44px] shrink-0")

            # Chart Selector
            def _on_chart_change(e: Any) -> None:
                if e.value and e.value in JBL_CHART_SPECS:
                    cal_state["chart_key"] = e.value
                    cal_state["swatch_idx"] = 0
                    render_swatch_editor.refresh()

            ui.select(
                options=chart_options,
                value=cal_state["chart_key"],
                label="Select JBL Test Chart to Calibrate",
                on_change=_on_chart_change,
            ).props("outlined dense").classes("w-full")

            # Interactive Swatch Strip + Direct Colour Picker
            @ui.refreshable
            def render_swatch_editor() -> None:
                ck = cal_state["chart_key"]
                spec = _active_spec()
                values = spec["values"]
                colors = cal_state["palettes"][ck]
                idx = min(int(cal_state["swatch_idx"]), len(values) - 1)
                cal_state["swatch_idx"] = idx
                active_lbl = _active_label(idx)
                active_hex = colors[idx]

                with ui.card().props("flat bordered").classes(
                    "w-full p-3.5 bg-slate-50 border-slate-200 rounded-xl gap-2.5"
                ):
                    with ui.row().classes(
                        "w-full items-center justify-between flex-wrap gap-2"
                    ):
                        ui.label("1. Tap a swatch below to select it").classes(
                            "text-xs font-bold uppercase tracking-wide text-slate-600"
                        )
                        ui.label(f"Active swatch: {active_lbl} ({active_hex.upper()})").classes(
                            "text-xs font-bold text-teal-900 bg-teal-100 px-2.5 py-0.5 rounded-full"
                        )

                    with ui.row().classes("w-full flex-wrap gap-2"):
                        for i, val in enumerate(values):
                            bg = colors[i]
                            fg = pick_text_color(bg)
                            lbl = format_swatch_label(ck, val)
                            is_sel = i == idx
                            ring = (
                                "ring-2 ring-slate-900 ring-offset-2 font-extrabold shadow-sm"
                                if is_sel
                                else "font-semibold border border-slate-300/60"
                            )
                            text_cls = "text-white" if fg == "#ffffff" else "text-slate-900"

                            def _pick_idx(target_i: int = i) -> None:
                                cal_state["swatch_idx"] = target_i
                                render_swatch_editor.refresh()

                            ui.button(lbl, on_click=_pick_idx, color=None).props(
                                "unelevated no-caps"
                            ).style(
                                f"background-color: {bg} !important; color: {fg} !important;"
                            ).classes(
                                f"min-h-[44px] min-w-[54px] px-2.5 rounded-xl text-xs {text_cls} {ring}"
                            )

                    # Manual Colour Picker for the active swatch
                    def _on_color_pick(e: Any) -> None:
                        if not e.value:
                            return
                        try:
                            norm = normalize_hex(str(e.value))
                        except ValueError:
                            return
                        if norm != cal_state["palettes"][ck][idx]:
                            cal_state["palettes"][ck][idx] = norm
                            render_swatch_editor.refresh()

                    with ui.row().classes("w-full items-center gap-3 flex-wrap pt-1"):
                        ui.color_input(
                            label=f"Manual fine-tune for '{active_lbl}'",
                            value=active_hex,
                            preview=True,
                            on_change=_on_color_pick,
                        ).props("outlined dense").classes("flex-1 min-w-[180px]")

                        ui.checkbox(
                            "Auto-advance to next swatch on photo tap",
                            value=cal_state["auto_advance"],
                            on_change=lambda e: cal_state.__setitem__(
                                "auto_advance", bool(e.value)
                            ),
                        ).classes("text-xs text-slate-700")

            render_swatch_editor()

            # Photo Eyedropper Card (runs 100% locally in browser canvas)
            with ui.card().props("flat bordered").classes(
                "w-full p-3.5 bg-white border-slate-200 rounded-xl gap-2"
            ):
                ui.label("2. Photo Eyedropper (Best in Outdoor Daylight)").classes(
                    "text-xs font-bold uppercase tracking-wide text-slate-600"
                )
                ui.html(
                    """
                    <div class="flex flex-col gap-2 w-full">
                      <label class="inline-flex items-center justify-center gap-2 min-h-[44px] px-4 rounded-lg bg-slate-900 text-white text-xs font-semibold cursor-pointer hover:bg-slate-800 w-full sm:w-auto self-start">
                        <span>Load Daylight Photo of Physical JBL Card</span>
                        <input type="file" accept="image/*" style="display:none" onchange="window.jblLoadCardPhoto(this)" />
                      </label>
                      <div id="jbl-cal-hint" class="text-xs text-slate-500">
                        Take a photo of your laminated JBL card in even daylight (no flash/glare), load it here, then tap each colour circle in order.
                      </div>
                      <canvas id="jbl-cal-canvas"
                              onclick="window.jblSampleCanvas(event)"
                              style="display:none; width:100%; max-width:100%; height:auto; border-radius:10px; border:1px solid #cbd5e1; cursor:crosshair; touch-action:manipulation;"></canvas>
                    </div>
                    """,
                    sanitize=False,
                ).classes("w-full")

            # Action Footer
            def _save_all() -> None:
                try:
                    save_calibrated_hex_palettes(cal_state["palettes"])
                    ui.notify(
                        "Saved calibrated JBL colour charts!",
                        type="positive",
                        position="top",
                    )
                    dialog.close()
                    on_saved()
                except Exception as exc:
                    ui.notify(f"Could not save calibration: {exc}", type="negative", position="top")

            def _reset_current() -> None:
                ck = cal_state["chart_key"]
                cal_state["palettes"][ck] = list(DEFAULT_JBL_HEX[ck])
                reset_chart_calibration(ck)
                render_swatch_editor.refresh()
                on_saved()
                ui.notify(
                    f"Reset {JBL_CHART_SPECS[ck]['title']} to defaults",
                    type="info",
                    position="top",
                )

            def _reset_all() -> None:
                cal_state["palettes"] = reset_chart_calibration(None)
                render_swatch_editor.refresh()
                on_saved()
                ui.notify(
                    "Reset all JBL charts to defaults",
                    type="info",
                    position="top",
                )

            with ui.row().classes(
                "w-full items-center justify-between flex-wrap gap-2 pt-1"
            ):
                with ui.row().classes("gap-2 flex-wrap"):
                    ui.button(
                        "Reset This Chart", on_click=_reset_current
                    ).props("outline color=slate dense no-caps").classes(
                        "min-h-[44px] px-3 rounded-lg text-xs"
                    )
                    ui.button(
                        "Reset All", on_click=_reset_all
                    ).props("flat color=negative dense no-caps").classes(
                        "min-h-[44px] px-3 rounded-lg text-xs"
                    )

                ui.button(
                    "Save Calibration",
                    icon="save",
                    on_click=_save_all,
                ).props("color=primary unelevated").classes(
                    "min-h-[44px] px-5 rounded-lg font-semibold"
                )

    def _reload_on_open() -> None:
        cal_state["palettes"] = load_calibrated_hex_palettes()
        render_swatch_editor.refresh()

    dialog.on("show", lambda _e: _reload_on_open())
    return dialog
