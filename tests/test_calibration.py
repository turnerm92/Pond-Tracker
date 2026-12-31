from __future__ import annotations

from pathlib import Path
import pytest

from app.calibration import (
    DEFAULT_JBL_HEX,
    JBL_CHART_SPECS,
    format_swatch_label,
    load_calibrated_hex_palettes,
    load_calibrated_palettes,
    normalize_hex,
    pick_text_color,
    reset_chart_calibration,
    save_calibrated_hex_palettes,
)


def test_default_jbl_palettes_match_scale_lengths() -> None:
    assert "phosphate_mg_l" in JBL_CHART_SPECS
    assert JBL_CHART_SPECS["phosphate_mg_l"]["values"] == [
        0.0,
        0.25,
        0.5,
        1.0,
        1.5,
        2.0,
        3.0,
        5.0,
        10.0,
    ]
    assert format_swatch_label("phosphate_mg_l", 0.0) == "<0.1"
    assert format_swatch_label("phosphate_mg_l", 0.25) == "0.25"
    assert format_swatch_label("phosphate_mg_l", 10.0) == "10"

    assert "do_mg_l" in JBL_CHART_SPECS
    assert JBL_CHART_SPECS["do_mg_l"]["values"] == [0.0, 1.0, 2.0, 4.0, 6.0, 8.0, 10.0]
    assert format_swatch_label("do_mg_l", 0.0) == "<0.2"
    assert format_swatch_label("do_mg_l", 1.0) == "1"

    assert JBL_CHART_SPECS["kh_dkh"]["values"] == [float(i) for i in range(1, 16)]

    for chart_key, spec in JBL_CHART_SPECS.items():
        assert chart_key in DEFAULT_JBL_HEX
        assert len(DEFAULT_JBL_HEX[chart_key]) == len(spec["values"])


def test_wcag_auto_contrast_text_color() -> None:
    assert pick_text_color("#fef08a") == "#0f172a"  # light yellow -> dark ink
    assert pick_text_color("#ffffff") == "#0f172a"  # white -> dark ink
    assert pick_text_color("#1b4322") == "#ffffff"  # dark green -> white ink
    assert pick_text_color("#512d78") == "#ffffff"  # deep violet -> white ink
    assert normalize_hex("AABBCC") == "#aabbcc"

    with pytest.raises(ValueError):
        normalize_hex("not-a-hex")


def test_save_load_and_reset_calibration(tmp_path: Path) -> None:
    cal_file = tmp_path / "swatch_calibration.json"

    # Loads defaults when file does not exist
    initial = load_calibrated_hex_palettes(cal_file)
    assert initial == DEFAULT_JBL_HEX

    # Modify NH4 swatch 0 and pH swatch 3 and save
    custom = {k: list(v) for k, v in initial.items()}
    custom["tan_mg_l"][0] = "#fff5aa"
    custom["ph"][3] = "#d04466"
    save_calibrated_hex_palettes(custom, cal_file)
    assert cal_file.exists()

    reloaded = load_calibrated_hex_palettes(cal_file)
    assert reloaded["tan_mg_l"][0] == "#fff5aa"
    assert reloaded["ph"][3] == "#d04466"

    # Paired (bg, fg) helper computes automatic contrast
    paired = load_calibrated_palettes(cal_file)
    assert paired["tan_mg_l"][0] == ("#fff5aa", "#0f172a")
    assert paired["ph"][3] == ("#d04466", "#ffffff")

    # Reset single chart preserves other calibrated chart
    after_single = reset_chart_calibration("tan_mg_l", cal_file)
    assert after_single["tan_mg_l"][0] == DEFAULT_JBL_HEX["tan_mg_l"][0]
    assert after_single["ph"][3] == "#d04466"

    # Reset all removes file and restores defaults
    after_all = reset_chart_calibration(None, cal_file)
    assert not cal_file.exists()
    assert after_all == DEFAULT_JBL_HEX
