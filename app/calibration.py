from __future__ import annotations

import json
from pathlib import Path
import re
from typing import Any

from app.config import DATA_DIR, TEST_KIT_SCALES

CALIBRATION_PATH = DATA_DIR / "swatch_calibration.json"

HEX_RE = re.compile(r"^#[0-9a-fA-F]{6}$")

# Scale definitions for every calibrated JBL PROAQUATEST chart
JBL_CHART_SPECS: dict[str, dict[str, Any]] = {
    "tan_mg_l": {
        "title": "JBL NH4 (Total Ammonia)",
        "unit": "mg/L",
        "subtitle": "Freshwater / Pond comparator scale",
        "values": TEST_KIT_SCALES["tan_mg_l"],
        "zero_label": "<0.05",
    },
    "ph": {
        "title": "JBL pH 7.4–9.0 (Pond)",
        "unit": "",
        "subtitle": "7.4–9.0 Pond fine scale (0.2 steps)",
        "values": TEST_KIT_SCALES["ph"],
        "zero_label": None,
    },
    "ph_wide": {
        "title": "JBL pH 3.0–10.0 (Wide)",
        "unit": "",
        "subtitle": "3.0–10.0 Wide range (0.5 steps)",
        "values": [6.0, 6.5, 7.0, 7.5, 8.0, 8.5, 9.0, 9.5, 10.0],
        "zero_label": None,
    },
    "kh_dkh": {
        "title": "JBL KH (Carbonate Hardness)",
        "unit": "dKH",
        "subtitle": "Drop count: blue → yellow (1–15 °dKH, 1 drop = 1 °dKH)",
        "values": TEST_KIT_SCALES["kh_dkh"],
        "zero_label": None,
    },
    "nitrite_mg_l": {
        "title": "JBL NO2 (Nitrite)",
        "unit": "mg/L",
        "subtitle": "Comparator scale (<0.01 – 1.0 mg/L)",
        "values": TEST_KIT_SCALES["nitrite_mg_l"],
        "zero_label": "<0.01",
    },
    "nitrate_mg_l": {
        "title": "JBL NO3 (Nitrate)",
        "unit": "mg/L",
        "subtitle": "Comparator scale (<0.5 – 240 mg/L)",
        "values": TEST_KIT_SCALES["nitrate_mg_l"],
        "zero_label": "<0.5",
    },
    "phosphate_mg_l": {
        "title": "JBL PO4 Koi (Phosphate)",
        "unit": "mg/L",
        "subtitle": "Koi comparator scale (<0.1 – 10.0 mg/L)",
        "values": TEST_KIT_SCALES["phosphate_mg_l"],
        "zero_label": "<0.1",
    },
    "do_mg_l": {
        "title": "JBL O2 (Oxygen)",
        "unit": "mg/L",
        "subtitle": "Comparator scale (<0.2 – 10 mg/L)",
        "values": TEST_KIT_SCALES["do_mg_l"],
        "zero_label": "<0.2",
    },
}

# Built-in default hex colours tuned to physical JBL PROAQUATEST laminated cards
DEFAULT_JBL_HEX: dict[str, list[str]] = {
    # NH4: pale cream-yellow -> yellow-olive -> olive-green -> forest green
    "tan_mg_l": [
        "#f7ee9e",  # <0.05
        "#e6eb8a",  # 0.1
        "#cde06e",  # 0.2
        "#b2cf55",  # 0.4
        "#92b844",  # 0.6
        "#6e9a36",  # 1.0
        "#4d7d2c",  # 1.5
        "#325e26",  # 3.0
        "#1b4322",  # 5.0
    ],
    # pH 7.4-9.0: warm ochre-orange -> salmon -> coral-pink -> rose-magenta -> plum-violet
    "ph": [
        "#f2c178",  # 7.4
        "#ee9f66",  # 7.6
        "#e87d68",  # 7.8
        "#df5f74",  # 8.0
        "#cf4683",  # 8.2
        "#b43b8d",  # 8.4
        "#93368f",  # 8.6
        "#72338a",  # 8.8
        "#512d78",  # 9.0
    ],
    # pH 3.0-10.0 (pond subset 6.0-10.0): yellow-amber -> lime -> green -> blue-green -> blue -> violet
    "ph_wide": [
        "#f3c65f",  # 6.0
        "#d7df6d",  # 6.5
        "#94cf73",  # 7.0
        "#52b98a",  # 7.5
        "#2e9d9c",  # 8.0
        "#2e7db4",  # 8.5
        "#435ea8",  # 9.0
        "#5e4596",  # 9.5
        "#55327b",  # 10.0
    ],
    # KH drop-count (blue -> yellow endpoint indicator, colour-coded by safety, 1–15 dKH)
    "kh_dkh": [
        "#f4a29e",  # 1
        "#f5be86",  # 2
        "#f5d97e",  # 3
        "#9be0a8",  # 4
        "#7cd6b0",  # 5
        "#68ccd0",  # 6
        "#6cc0e5",  # 7
        "#78b2ec",  # 8
        "#71a6ea",  # 9
        "#6d9ae6",  # 10
        "#618ce0",  # 11
        "#567ed6",  # 12
        "#4b6ec7",  # 13
        "#425eb5",  # 14
        "#384ea0",  # 15
    ],
    # NO2: pale cream-yellow -> blush -> light pink -> rose -> magenta -> deep ruby
    "nitrite_mg_l": [
        "#fbf6c4",  # <0.01
        "#f9ecbd",  # 0.025
        "#f6d8c3",  # 0.05
        "#f3bdd0",  # 0.1
        "#ec99be",  # 0.2
        "#e071a8",  # 0.4
        "#cf4992",  # 0.6
        "#b42874",  # 0.8
        "#8c1955",  # 1.0
    ],
    # NO3: off-white/pale cream -> lemon -> golden -> amber -> orange -> red-orange -> red
    "nitrate_mg_l": [
        "#faf8df",  # <0.5
        "#f8f0ae",  # 1
        "#f7e17c",  # 5
        "#f5cc57",  # 10
        "#f2b043",  # 20
        "#ee9136",  # 40
        "#e56d2c",  # 80
        "#d54c28",  # 120
        "#b92d25",  # 240
    ],
    # PO4 Koi: off-white -> very pale ice blue -> sky blue -> cobalt -> deep royal/navy blue
    "phosphate_mg_l": [
        "#f8fafc",  # <0.1
        "#e4f1fb",  # 0.25
        "#c5e1f7",  # 0.5
        "#9ac8f0",  # 1.0
        "#6aaae6",  # 1.5
        "#428ad8",  # 2.0
        "#266bc2",  # 3.0
        "#184c9c",  # 5.0
        "#0f2f6b",  # 10.0
    ],
    # O2 (New Formula): colourless/off-white -> pale yellow -> apricot/orange -> coral -> red -> crimson -> deep wine red
    "do_mg_l": [
        "#faf6e8",  # <0.2
        "#f6e2a1",  # 1
        "#f2b679",  # 2
        "#e6815c",  # 4
        "#d44d4d",  # 6
        "#a82a45",  # 8
        "#6e1735",  # 10
    ],
}


def normalize_hex(color: str) -> str:
    """Validate and normalize a #RRGGBB hex string."""
    cleaned = color.strip().lower()
    if not cleaned.startswith("#"):
        cleaned = f"#{cleaned}"
    if not HEX_RE.match(cleaned):
        raise ValueError(f"Invalid hex color: {color!r}")
    return cleaned


def pick_text_color(bg_hex: str) -> str:
    """Return high-contrast foreground hex (#0f172a or #ffffff) via WCAG luminance."""
    h = normalize_hex(bg_hex)[1:]
    r, g, b = int(h[0:2], 16) / 255.0, int(h[2:4], 16) / 255.0, int(h[4:6], 16) / 255.0

    def _linearize(c: float) -> float:
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4

    lum = 0.2126 * _linearize(r) + 0.7152 * _linearize(g) + 0.0722 * _linearize(b)
    return "#0f172a" if lum > 0.34 else "#ffffff"


def format_swatch_label(chart_key: str, value: float) -> str:
    zero_lbl = JBL_CHART_SPECS.get(chart_key, {}).get("zero_label")
    if zero_lbl and abs(float(value)) < 1e-9:
        return str(zero_lbl)
    return f"{value:g}"


def load_calibrated_hex_palettes(
    path: Path = CALIBRATION_PATH,
) -> dict[str, list[str]]:
    """Load default JBL palettes merged with any saved local user calibration."""
    palettes = {k: list(v) for k, v in DEFAULT_JBL_HEX.items()}
    if not path.exists():
        return palettes
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return palettes

    if not isinstance(raw, dict):
        return palettes

    for chart_key, default_list in palettes.items():
        saved = raw.get(chart_key)
        if isinstance(saved, list) and len(saved) == len(default_list):
            merged: list[str] = []
            for idx, item in enumerate(saved):
                try:
                    merged.append(normalize_hex(str(item)))
                except ValueError:
                    merged.append(default_list[idx])
            palettes[chart_key] = merged
    return palettes


def load_calibrated_palettes(
    path: Path = CALIBRATION_PATH,
) -> dict[str, list[tuple[str, str]]]:
    """Return (bg_hex, fg_hex) pairs for each JBL chart."""
    hex_map = load_calibrated_hex_palettes(path)
    return {
        chart_key: [(bg, pick_text_color(bg)) for bg in colors]
        for chart_key, colors in hex_map.items()
    }


def save_calibrated_hex_palettes(
    palettes: dict[str, list[str]],
    path: Path = CALIBRATION_PATH,
) -> Path:
    """Atomically save calibrated swatch palettes to local JSON."""
    validated: dict[str, list[str]] = {}
    for chart_key, default_list in DEFAULT_JBL_HEX.items():
        incoming = palettes.get(chart_key, default_list)
        if len(incoming) != len(default_list):
            raise ValueError(
                f"Expected {len(default_list)} swatches for {chart_key}, got {len(incoming)}"
            )
        validated[chart_key] = [normalize_hex(c) for c in incoming]

    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_suffix(".json.tmp")
    tmp_path.write_text(json.dumps(validated, indent=2) + "\n", encoding="utf-8")
    tmp_path.replace(path)
    return path


def reset_chart_calibration(
    chart_key: str | None = None,
    path: Path = CALIBRATION_PATH,
) -> dict[str, list[str]]:
    """Reset one chart (or all charts when chart_key is None) to built-in JBL defaults."""
    if chart_key is None:
        if path.exists():
            path.unlink()
        return {k: list(v) for k, v in DEFAULT_JBL_HEX.items()}

    if chart_key not in DEFAULT_JBL_HEX:
        raise KeyError(f"Unknown chart_key: {chart_key}")

    current = load_calibrated_hex_palettes(path)
    current[chart_key] = list(DEFAULT_JBL_HEX[chart_key])
    save_calibrated_hex_palettes(current, path)
    return current
