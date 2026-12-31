from __future__ import annotations

from typing import Any, Mapping, Sequence

import plotly.graph_objects as go

PARAMETER_META: dict[str, dict[str, Any]] = {
    "nh3_toxic_mg_l": {
        "label": "Toxic NH3 (Un-ionized)",
        "short": "Toxic NH3",
        "unit": "mg/L",
        "color": "#0f766e",
        "y_min": 0.0,
        "zones": [
            (0.0, 0.02, "rgba(16, 185, 129, 0.14)", "Safe (<0.02)"),
            (0.02, 0.05, "rgba(245, 158, 11, 0.18)", "Caution (0.02–0.05)"),
            (0.05, 0.20, "rgba(239, 68, 68, 0.14)", "Danger (>=0.05)"),
        ],
    },
    "tan_mg_l": {
        "label": "Total Ammonia (TAN)",
        "short": "TAN",
        "unit": "mg/L",
        "color": "#0d9488",
        "y_min": 0.0,
        "zones": [
            (0.0, 0.25, "rgba(16, 185, 129, 0.12)", "Safe"),
            (0.25, 0.5, "rgba(245, 158, 11, 0.16)", "Watch"),
            (0.5, 2.0, "rgba(239, 68, 68, 0.12)", "Elevated"),
        ],
    },
    "kh_dkh": {
        "label": "Carbonate Hardness (KH)",
        "short": "KH",
        "unit": "dKH",
        "color": "#0284c7",
        "y_min": 0.0,
        "zones": [
            (0.0, 4.0, "rgba(245, 158, 11, 0.18)", "pH Crash Risk (<4 dKH)"),
            (4.0, 15.0, "rgba(16, 185, 129, 0.12)", "Buffered (4–15 dKH)"),
        ],
    },
    "ph": {
        "label": "pH",
        "short": "pH",
        "unit": "pH",
        "color": "#4f46e5",
        "y_min": 6.0,
        "zones": [
            (7.0, 8.2, "rgba(16, 185, 129, 0.12)", "Ideal (7.0–8.2)"),
            (8.2, 9.0, "rgba(245, 158, 11, 0.14)", "High (>8.2)"),
            (6.0, 7.0, "rgba(245, 158, 11, 0.14)", "Low (<7.0)"),
        ],
    },
    "temp_c": {
        "label": "Water Temperature",
        "short": "Temp",
        "unit": "°C",
        "color": "#ea580c",
        "y_min": 0.0,
        "zones": [
            (0.0, 8.0, "rgba(56, 189, 248, 0.13)", "Dormant (<8°C)"),
            (8.0, 14.0, "rgba(20, 184, 166, 0.12)", "Wheatgerm (8–14°C)"),
            (14.0, 24.0, "rgba(16, 185, 129, 0.12)", "Growth (14–24°C)"),
            (24.0, 32.0, "rgba(245, 158, 11, 0.16)", "High Temp (>24°C)"),
        ],
    },
    "nitrite_mg_l": {
        "label": "Nitrite (NO2)",
        "short": "Nitrite",
        "unit": "mg/L",
        "color": "#db2777",
        "y_min": 0.0,
        "zones": [
            (0.0, 0.25, "rgba(16, 185, 129, 0.12)", "Safe (<0.25)"),
            (0.25, 1.0, "rgba(239, 68, 68, 0.14)", "Alert (>=0.25)"),
        ],
    },
    "nitrate_mg_l": {
        "label": "Nitrate (NO3)",
        "short": "Nitrate",
        "unit": "mg/L",
        "color": "#d97706",
        "y_min": 0.0,
        "zones": [
            (0.0, 40.0, "rgba(16, 185, 129, 0.10)", "Ideal (<40)"),
            (40.0, 80.0, "rgba(245, 158, 11, 0.15)", "High (>=40)"),
        ],
    },
    "phosphate_mg_l": {
        "label": "Phosphate (PO4)",
        "short": "Phosphate",
        "unit": "mg/L",
        "color": "#2563eb",
        "y_min": 0.0,
        "zones": [
            (0.0, 0.5, "rgba(16, 185, 129, 0.12)", "Ideal / Low (<0.5)"),
            (0.5, 1.0, "rgba(245, 158, 11, 0.16)", "Watch (0.5–1.0)"),
            (1.0, 10.0, "rgba(239, 68, 68, 0.12)", "High Algae Risk (>=1.0)"),
        ],
    },
    "gh_dgh": {
        "label": "General Hardness (GH)",
        "short": "GH",
        "unit": "dGH",
        "color": "#0891b2",
        "y_min": 0.0,
        "zones": [
            (4.0, 12.0, "rgba(16, 185, 129, 0.10)", "Ideal (4–12 dGH)"),
        ],
    },
    "salt_pct": {
        "label": "Salinity",
        "short": "Salt",
        "unit": "%",
        "color": "#64748b",
        "y_min": 0.0,
        "zones": [
            (0.0, 0.3, "rgba(16, 185, 129, 0.10)", "Low / Tonic (<=0.3%)"),
        ],
    },
    "do_mg_l": {
        "label": "Dissolved Oxygen (O2)",
        "short": "Oxygen",
        "unit": "mg/L",
        "color": "#0369a1",
        "y_min": 0.0,
        "zones": [
            (0.0, 4.0, "rgba(239, 68, 68, 0.14)", "Critical DO (<=4 mg/L)"),
            (4.0, 6.0, "rgba(245, 158, 11, 0.16)", "Low DO (4–6 mg/L)"),
            (6.0, 12.0, "rgba(16, 185, 129, 0.12)", "Healthy (>=6 mg/L)"),
        ],
    },
}

EVENT_STYLE: dict[str, dict[str, str]] = {
    "water_change": {"label": "Water Change", "color": "#0284c7"},
    "filter": {"label": "Filter Clean", "color": "#7c3aed"},
}


def build_water_trend_figure(
    tests: Sequence[Mapping[str, Any]],
    parameter: str,
    maintenance_logs: Sequence[Mapping[str, Any]] | None = None,
    show_events: bool = True,
) -> go.Figure:
    """Build a responsive Plotly time-series chart with shaded zones & event markers."""
    meta = PARAMETER_META.get(parameter, PARAMETER_META["nh3_toxic_mg_l"])
    fig = go.Figure()

    points = [
        (t["tested_at"], float(t[parameter]), t.get("time_of_day", ""), t.get("notes") or "")
        for t in tests
        if t.get(parameter) is not None
    ]

    if not points:
        fig.add_annotation(
            text=f"No {meta['short']} readings recorded in this date range.",
            xref="paper",
            yref="paper",
            x=0.5,
            y=0.5,
            showarrow=False,
            font=dict(size=14, color="#64748b"),
        )
        fig.update_layout(
            height=340,
            margin=dict(l=40, r=16, t=36, b=36),
            paper_bgcolor="white",
            plot_bgcolor="#f8fafc",
            xaxis=dict(visible=False),
            yaxis=dict(visible=False),
        )
        return fig

    xs = [p[0] for p in points]
    ys = [p[1] for p in points]
    hover_texts = [
        f"<b>{p[0][:16].replace('T', ' ')}</b> ({p[2]})<br>"
        f"{meta['short']}: <b>{p[1]:.4f}</b> {meta['unit']}"
        if parameter == "nh3_toxic_mg_l"
        else f"<b>{p[0][:16].replace('T', ' ')}</b> ({p[2]})<br>"
        f"{meta['short']}: <b>{p[1]:.2f}</b> {meta['unit']}"
        + (f"<br><i>{p[3]}</i>" if p[3] else "")
        for p in points
    ]

    data_max = max(ys)
    data_min = min(ys)

    # Determine sensible y-axis ceiling so warning zones remain legible
    if parameter == "nh3_toxic_mg_l":
        y_top = max(0.06, data_max * 1.25)
        y_bottom = 0.0
    elif parameter == "ph":
        y_bottom = min(6.6, data_min - 0.3)
        y_top = max(8.5, data_max + 0.3)
    elif parameter == "kh_dkh":
        y_bottom = 0.0
        y_top = max(7.5, data_max + 1.5)
    elif parameter == "nitrite_mg_l":
        y_bottom = 0.0
        y_top = max(0.5, data_max * 1.3)
    elif parameter == "tan_mg_l":
        y_bottom = 0.0
        y_top = max(0.75, data_max * 1.25)
    elif parameter == "phosphate_mg_l":
        y_bottom = 0.0
        y_top = max(1.5, data_max * 1.25)
    elif parameter == "do_mg_l":
        y_bottom = 0.0
        y_top = max(10.5, data_max * 1.15)
    else:
        y_bottom = min(meta.get("y_min", 0.0), data_min * 0.9)
        y_top = max(data_max * 1.2, y_bottom + 1.0)

    # Shaded ideal / warning background bands
    for z_low, z_high, fill_rgba, _z_label in meta.get("zones", []):
        clipped_low = max(z_low, y_bottom)
        clipped_high = min(z_high, y_top)
        if clipped_high > clipped_low:
            fig.add_hrect(
                y0=clipped_low,
                y1=clipped_high,
                fillcolor=fill_rgba,
                line_width=0,
                layer="below",
            )

    # Main parameter series
    fig.add_trace(
        go.Scatter(
            x=xs,
            y=ys,
            mode="lines+markers",
            name=meta["short"],
            line=dict(color=meta["color"], width=2.6),
            marker=dict(size=7, color=meta["color"], line=dict(width=1.5, color="white")),
            text=hover_texts,
            hovertemplate="%{text}<extra></extra>",
        )
    )

    # Vertical dashed maintenance event markers (Water Changes & Filter Cleans)
    if show_events and maintenance_logs:
        x_start = min(xs)
        x_end = max(xs)
        grouped: dict[str, list[Mapping[str, Any]]] = {"water_change": [], "filter": []}
        for log in maintenance_logs:
            cat = log.get("category")
            ts = log.get("logged_at")
            if cat in grouped and ts and x_start <= ts <= x_end:
                grouped[cat].append(log)

        for cat, events in grouped.items():
            if not events:
                continue
            style = EVENT_STYLE[cat]
            for ev in events:
                fig.add_shape(
                    type="line",
                    x0=ev["logged_at"],
                    x1=ev["logged_at"],
                    y0=0,
                    y1=1,
                    xref="x",
                    yref="paper",
                    line=dict(color=style["color"], width=1.6, dash="dash"),
                )
            # Top marker dots provide legend entry + interactive hover details
            marker_y = y_top - (y_top - y_bottom) * 0.04
            ev_hover = [
                f"<b>{style['label']}</b><br>{ev['logged_at'][:16].replace('T', ' ')}"
                + (
                    f"<br>{ev['water_change_pct']:.0f}% replaced"
                    if ev.get("water_change_pct") is not None
                    else ""
                )
                + (f"<br><i>{ev['notes']}</i>" if ev.get("notes") else "")
                for ev in events
            ]
            fig.add_trace(
                go.Scatter(
                    x=[ev["logged_at"] for ev in events],
                    y=[marker_y for _ in events],
                    mode="markers",
                    name=style["label"],
                    marker=dict(
                        symbol="triangle-down",
                        size=9,
                        color=style["color"],
                    ),
                    text=ev_hover,
                    hovertemplate="%{text}<extra></extra>",
                )
            )

    y_title = f"{meta['short']} ({meta['unit']})" if meta["unit"] != meta["short"] else meta["short"]
    fig.update_layout(
        title=dict(
            text=meta["label"],
            font=dict(size=15, color="#0f172a"),
            x=0.01,
            y=0.96,
        ),
        height=370,
        margin=dict(l=48, r=16, t=44, b=72),
        paper_bgcolor="white",
        plot_bgcolor="#f8fafc",
        hovermode="closest",
        legend=dict(
            orientation="h",
            yanchor="top",
            y=-0.18,
            xanchor="center",
            x=0.5,
            font=dict(size=11),
        ),
        xaxis=dict(
            showgrid=True,
            gridcolor="rgba(148, 163, 184, 0.22)",
            tickfont=dict(size=11, color="#475569"),
        ),
        yaxis=dict(
            title=dict(text=y_title, font=dict(size=12, color="#334155")),
            range=[y_bottom, y_top],
            showgrid=True,
            gridcolor="rgba(148, 163, 184, 0.22)",
            tickfont=dict(size=11, color="#475569"),
        ),
    )
    return fig


def build_koi_growth_figure(
    measurements: Sequence[Mapping[str, Any]],
    koi_name: str,
) -> go.Figure:
    """Build a Plotly length growth curve (length_cm over time) for a single koi."""
    fig = go.Figure()
    points = [m for m in measurements if m.get("length_cm") is not None]

    if not points:
        fig.add_annotation(
            text="No length measurements logged yet.",
            xref="paper",
            yref="paper",
            x=0.5,
            y=0.5,
            showarrow=False,
            font=dict(size=13, color="#64748b"),
        )
        fig.update_layout(
            height=240,
            margin=dict(l=36, r=16, t=30, b=30),
            paper_bgcolor="white",
            plot_bgcolor="#f8fafc",
            xaxis=dict(visible=False),
            yaxis=dict(visible=False),
        )
        return fig

    xs = [p["measured_at"] for p in points]
    ys = [float(p["length_cm"]) for p in points]
    hover = [
        f"<b>{p['measured_at']}</b><br>Length: <b>{float(p['length_cm']):.1f} cm</b>"
        + (f"<br>Weight: {float(p['weight_g']):.0f} g" if p.get("weight_g") else "")
        + (f"<br><i>{p['notes']}</i>" if p.get("notes") else "")
        for p in points
    ]

    fig.add_trace(
        go.Scatter(
            x=xs,
            y=ys,
            mode="lines+markers",
            name="Length (cm)",
            line=dict(color="#0f766e", width=2.5),
            marker=dict(size=8, color="#14b8a6", line=dict(width=1.5, color="#0f766e")),
            fill="tozeroy",
            fillcolor="rgba(20, 184, 166, 0.12)",
            text=hover,
            hovertemplate="%{text}<extra></extra>",
        )
    )

    y_min = max(0.0, min(ys) - 5.0)
    y_max = max(ys) + 5.0
    fig.update_layout(
        title=dict(
            text=f"{koi_name} — Growth Curve (cm)",
            font=dict(size=14, color="#0f172a"),
            x=0.01,
        ),
        height=250,
        margin=dict(l=46, r=16, t=42, b=38),
        paper_bgcolor="white",
        plot_bgcolor="#f8fafc",
        showlegend=False,
        xaxis=dict(
            showgrid=True,
            gridcolor="rgba(148, 163, 184, 0.22)",
            tickfont=dict(size=11, color="#475569"),
        ),
        yaxis=dict(
            title=dict(text="Length (cm)", font=dict(size=11, color="#334155")),
            range=[y_min, y_max],
            showgrid=True,
            gridcolor="rgba(148, 163, 184, 0.22)",
            tickfont=dict(size=11, color="#475569"),
        ),
    )
    return fig
