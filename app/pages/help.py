from __future__ import annotations

from nicegui import ui

from app.components.layout import page_shell
from app.config import (
    BACKUP_DIR,
    BACKUP_RETENTION_COUNT,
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


def _guide_tile(icon: str, title: str, route: str, description: str) -> None:
    with ui.card().props("flat bordered").classes(
        "w-full p-3.5 bg-white border-slate-200 rounded-xl gap-1.5 justify-between"
    ):
        with ui.column().classes("gap-1"):
            with ui.row().classes("items-center gap-2"):
                ui.icon(icon, size="20px").classes("text-teal-700 shrink-0")
                ui.label(title).classes("text-sm font-bold text-slate-900")
            ui.label(description).classes("text-xs text-slate-600 leading-relaxed")
        ui.button(
            f"Open {title}",
            icon="arrow_forward",
            on_click=lambda r=route: ui.navigate.to(r),
        ).props("flat color=primary dense no-caps").classes(
            "self-start min-h-[44px] px-2 -ml-2 mt-1 text-xs font-semibold"
        )


@ui.page("/help")
def help_page() -> None:
    with page_shell("/help", "Guide & Help") as pond:
        # Intro banner
        with ui.card().props("flat bordered").classes(
            "w-full p-4 bg-teal-50 border-teal-200 rounded-xl gap-1.5"
        ):
            with ui.row().classes("items-center gap-2"):
                ui.icon("menu_book", size="24px").classes("text-teal-800 shrink-0")
                ui.label("Koi Pond Tracker — Quick Guide & Reference").classes(
                    "text-base sm:text-lg font-bold text-teal-950"
                )
            ui.label(
                "Everything runs locally on your PC and home Wi-Fi with zero cloud accounts. "
                "Use the gear icon (⚙) in the top bar anytime to set your real pond volume (litres), "
                "depth, filter system, or add a quarantine vat."
            ).classes("text-xs sm:text-sm text-teal-900/90 leading-relaxed")

        # 1. App Pages Overview
        ui.label("How to Use Each Screen").classes(
            "text-base font-bold text-slate-900 mt-1"
        )
        with ui.element("div").classes(
            "grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3 w-full"
        ):
            _guide_tile(
                "dashboard",
                "Dashboard",
                "/",
                "Check active water-safety alerts, seasonal feeding advice for today's temperature, "
                "the 7 core KPI cards, and tap 'Log Done' on your top 3 upcoming chores.",
            )
            _guide_tile(
                "science",
                "Quick Test",
                "/test",
                "Matched to JBL PROAQUATEST colour charts (NH4, pH 7.4–9.0 & 3.0–10.0, KH 1–15 drop count, NO2, NO3, PO4 Koi, O2). "
                "Tap 'Calibrate Colours' to fine-tune swatches or sample directly from a daylight photo of your physical JBL cards.",
            )
            _guide_tile(
                "show_chart",
                "Trends",
                "/trends",
                "Inspect 30d/90d/1y/All parameter charts with shaded safe & warning bands, dashed vertical "
                "markers for water changes and filter cleans, and one-tap CSV export.",
            )
            _guide_tile(
                "build_circle",
                "Maintenance",
                "/maintenance",
                "Manage recurring schedules, log quick water changes with auto-calculated litres from your "
                "pond volume, and run verified WAL SQLite backups via 'Backup Now'.",
            )
            _guide_tile(
                "set_meal",
                "Koi Roster",
                "/koi",
                "Tap any koi card to view its Plotly length growth curve, log measurements, upload local "
                "photos (saved to media/koi/), or calculate pond-volume treatment dosages.",
            )
            with ui.card().props("flat bordered").classes(
                "w-full p-3.5 bg-white border-slate-200 rounded-xl gap-1.5"
            ):
                with ui.row().classes("items-center gap-2"):
                    ui.icon("settings", size="20px").classes("text-teal-700 shrink-0")
                    ui.label("Pond Settings (Header ⚙)").classes(
                        "text-sm font-bold text-slate-900"
                    )
                pond_vol_note = (
                    f"Current active pond: {pond['name']} ({int(pond['volume_litres']):,} L). "
                    if pond
                    else ""
                )
                ui.label(
                    f"{pond_vol_note}Click the gear button next to the pond selector at the top right "
                    "to update pond volume, filter notes, or create a new pond/quarantine vat."
                ).classes("text-xs text-slate-600 leading-relaxed")

        # 2. Water Chemistry Targets & Alerts Reference
        with ui.card().props("flat bordered").classes(
            "w-full p-4 bg-white border-slate-200 rounded-xl gap-3"
        ):
            with ui.column().classes("gap-0.5"):
                ui.label("Water Chemistry Targets & Alert Rules").classes(
                    "text-base font-bold text-slate-900"
                )
                ui.label(
                    "Un-ionized toxic ammonia (NH3) is calculated automatically from Total Ammonia (TAN), "
                    "pH, and water temperature (°C) using Emerson et al. (1975). Higher pH and warmer water "
                    "turn a larger fraction of TAN into toxic NH3."
                ).classes("text-xs text-slate-600 leading-relaxed")

            chem_rows = [
                (
                    "Toxic NH3 (Un-ionized)",
                    f"< {NH3_SAFE_MAX:.2f} mg/L",
                    f"Caution {NH3_SAFE_MAX:.2f}–{NH3_CAUTION_MAX:.2f} · Danger {NH3_CAUTION_MAX:.2f}–{NH3_DANGER_MAX:.2f} · Lethal >= {NH3_DANGER_MAX:.2f}",
                ),
                (
                    "Carbonate Hardness (KH)",
                    "4.0 – 8.0 dKH",
                    f"Alert below {KH_MIN_SAFE:.1f} dKH (pH crash risk)",
                ),
                (
                    "pH & Daily Swing",
                    "7.0 – 8.2 (stable)",
                    f"Alert if same-day AM vs PM swing >= {PH_DAILY_SWING_ALERT:.1f}",
                ),
                (
                    "Nitrite (NO2)",
                    "0.00 mg/L",
                    f"Alert at >= {NITRITE_ALERT_MIN:.2f} mg/L",
                ),
                (
                    "Nitrate (NO3)",
                    "< 40 mg/L",
                    "Keep low with regular 10–15% weekly water changes",
                ),
                (
                    "Phosphate (PO4 Koi)",
                    f"< {PHOSPHATE_CAUTION_MIN:.1f} mg/L (< 0.1 ideal)",
                    f"Watch {PHOSPHATE_CAUTION_MIN:.1f}–{PHOSPHATE_ALERT_MIN:.1f} · Alert >= {PHOSPHATE_ALERT_MIN:.1f} mg/L (blanket weed & algae risk)",
                ),
                (
                    "Dissolved Oxygen (O2)",
                    f">= {DO_MIN_SAFE:.1f} mg/L",
                    f"Low < {DO_MIN_SAFE:.1f} · Critical <= {DO_CRITICAL_MAX:.1f} mg/L (vital in summer > 24°C & treatments)",
                ),
            ]
            with ui.element("div").classes("grid grid-cols-1 md:grid-cols-2 gap-2.5 w-full"):
                for param, target, trigger in chem_rows:
                    with ui.card().props("flat bordered").classes(
                        "w-full p-3 bg-slate-50 border-slate-200 rounded-lg gap-0.5"
                    ):
                        with ui.row().classes("w-full items-center justify-between gap-2 flex-wrap"):
                            ui.label(param).classes("text-xs font-bold text-slate-900")
                            ui.label(target).classes(
                                "text-[11px] font-semibold px-2 py-0.5 rounded-full bg-emerald-100 text-emerald-800"
                            )
                        ui.label(trigger).classes("text-xs text-slate-600")

        # 3. Seasonal Temperature & Feeding Guide
        with ui.card().props("flat bordered").classes(
            "w-full p-4 bg-white border-slate-200 rounded-xl gap-3"
        ):
            ui.label("Seasonal Feeding Guide (by Water Temp)").classes(
                "text-base font-bold text-slate-900"
            )
            feed_tiers = [
                (
                    "< 8°C",
                    "Winter Dormancy",
                    "Do not feed. Koi digestion halts; keep aeration near surface to maintain an ice-free gas-exchange area.",
                    "bg-sky-50 border-sky-200 text-sky-950",
                ),
                (
                    "8 – 13.9°C",
                    "Wheatgerm Mode",
                    "Light feeds only (once daily) using easily digestible low-protein wheatgerm pellets.",
                    "bg-teal-50 border-teal-200 text-teal-950",
                ),
                (
                    "14 – 24°C",
                    "Staple / Growth Mode",
                    "Active metabolism. Feed 2–4 small meals/day of staple, colour, or growth pellets cleared within 5 minutes.",
                    "bg-emerald-50 border-emerald-200 text-emerald-950",
                ),
                (
                    "> 24°C",
                    "High-Temp Caution",
                    "Warm water holds less oxygen. Maximise aeration, check DO, and reduce heavy high-protein feeding.",
                    "bg-amber-50 border-amber-300 text-amber-950",
                ),
            ]
            with ui.element("div").classes("grid grid-cols-1 sm:grid-cols-2 gap-2.5 w-full"):
                for temp_rng, mode, desc, cls in feed_tiers:
                    with ui.card().props("flat bordered").classes(
                        f"w-full p-3 rounded-lg border gap-1 {cls}"
                    ):
                        with ui.row().classes("items-center gap-2"):
                            ui.label(temp_rng).classes("text-xs font-extrabold uppercase")
                            ui.label(f"· {mode}").classes("text-xs font-bold")
                        ui.label(desc).classes("text-xs opacity-90 leading-relaxed")

        # 4. Pondside Troubleshooting Playbook
        ui.label("Pondside Action Playbook").classes(
            "text-base font-bold text-slate-900 mt-1"
        )
        with ui.column().classes("w-full gap-2"):
            with ui.expansion(
                "What to do if Toxic NH3 is elevated (>= 0.02 mg/L)",
                icon="warning",
            ).classes("w-full bg-white border border-slate-200 rounded-xl"):
                ui.label(
                    "1. Stop feeding immediately.\n"
                    "2. Perform a 15–25% dechlorinated water change matched closely in temperature.\n"
                    "3. Dose an emergency ammonia binder if NH3 reaches Danger (>= 0.05 mg/L).\n"
                    "4. Check biofilter flow, media cleanliness, and air pumps; re-test within 12–24 hours."
                ).classes("text-xs text-slate-700 whitespace-pre-line leading-relaxed p-2")

            with ui.expansion(
                "What to do if KH drops below 4.0 dKH (pH Crash Risk)",
                icon="science",
            ).classes("w-full bg-white border border-slate-200 rounded-xl"):
                ui.label(
                    "1. Heavy rain and active biofilters steadily consume carbonate hardness (KH).\n"
                    "2. Test your tap water KH: if higher than the pond, a 10–15% dechlorinated water change helps replenish it.\n"
                    "3. If buffering with sodium bicarbonate (bicarbonate of soda), raise KH gradually (no more than ~1 dKH per 24 hours) "
                    "to avoid shocking koi with a rapid pH jump."
                ).classes("text-xs text-slate-700 whitespace-pre-line leading-relaxed p-2")

            with ui.expansion(
                "What to do if Nitrite (NO2) is >= 0.25 mg/L",
                icon="health_and_safety",
            ).classes("w-full bg-white border border-slate-200 rounded-xl"):
                ui.label(
                    "1. Stop or sharply cut feeding while Nitrobacter bacteria catch up.\n"
                    "2. Perform a partial dechlorinated water change and check filter aeration.\n"
                    "3. Optional: a low chloride buffer (approx. 0.1% pure PDV pond salt = 1 kg per 1,000 L) protects koi gills from nitrite toxicity — "
                    "never mix salt with zeolite or incompatible parasite treatments."
                ).classes("text-xs text-slate-700 whitespace-pre-line leading-relaxed p-2")

            with ui.expansion(
                "What to do if Phosphate (PO4) is elevated (>= 1.0 mg/L)",
                icon="water_drop",
            ).classes("w-full bg-white border border-slate-200 rounded-xl"):
                ui.label(
                    "1. Phosphate is not acutely toxic to koi, but levels >= 1.0 mg/L strongly fuel blanket weed and green-water algae blooms.\n"
                    "2. Purge filter waste chambers, remove decaying leaves/bottom sludge, and check for overfeeding.\n"
                    "3. Test your tap water PO4 first — if tap water is low, step up partial water changes; if tap water is high, run a pond phosphate binder (e.g. PhosEx Pond) in the filter."
                ).classes("text-xs text-slate-700 whitespace-pre-line leading-relaxed p-2")

            with ui.expansion(
                "What to do if Dissolved Oxygen (O2) drops below 6.0 mg/L",
                icon="air",
            ).classes("w-full bg-white border border-slate-200 rounded-xl"):
                ui.label(
                    "1. Stop feeding immediately — digestion spikes koi oxygen demand.\n"
                    "2. Turn on backup air stones, waterfalls, or venturis to maximise surface agitation (especially overnight and above 24°C).\n"
                    "3. Inspect air pump diaphragms, clogged air stones, and heavy algae blooms that consume O2 after dark."
                ).classes("text-xs text-slate-700 whitespace-pre-line leading-relaxed p-2")

        # 5. Phone Access & Local Backups
        with ui.card().props("flat bordered").classes(
            "w-full p-4 bg-white border-slate-200 rounded-xl gap-2"
        ):
            ui.label("Home Wi-Fi Phone Access & Safe Backups").classes(
                "text-base font-bold text-slate-900"
            )
            ui.label(
                "• Phone Access: While the app is running on your PC, open http://<your-pc-local-ip>:8080 "
                "on your phone over the same home Wi-Fi and add it to your Home Screen for one-tap pondside logging.\n"
                f"• Backups: Tap 'Backup Now' on the Maintenance page to create a verified WAL snapshot in "
                f"{BACKUP_DIR} (automatically retains the latest {BACKUP_RETENTION_COUNT} snapshots; "
                "override with the POND_BACKUP_DIR environment variable)."
            ).classes("text-xs text-slate-600 whitespace-pre-line leading-relaxed")
