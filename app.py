import base64
import io
import os
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

st.set_page_config(
    page_title="Komatsu KKB Duty Cycle Explorer",
    page_icon="logo.png" if Path("logo.png").exists() else "⚙️",
    layout="wide",
    initial_sidebar_state="expanded",
)
st.set_option("client.toolbarMode", "viewer")

# ── Palette ───────────────────────────────────────────────────────────────────
PRIMARY    = "#a7d730"
PRIMARY_D  = "#7eaa1f"
BACKGROUND = "#0b0f14"
SURFACE    = "#131920"
SURFACE_2  = "#1c2330"
BORDER     = "rgba(255,255,255,0.07)"
TEXT       = "#e8ecf0"
SUBTEXT    = "#6b7585"
GRID       = "rgba(255,255,255,0.06)"

GROUP_COLOURS = {
    "Idle / Baseline":   "#a7d730",
    "Peak Load / Stall": "#f77f00",
    "Diagnostic Tests":  "#4ea8de",
    "Service Mode":      "#b388eb",
}

SCENARIO_FILES = {
    "warm_up_low_idle_below_working_temp":           "2. WARM UP  AND LOW IDLE. BELOW WORKING TEMP.csv",
    "transmission_stall_high_idle_adjust_mode_0530": "3. TRANSMISION STALL. HIGH IDLE ADJUST MODE  0530. GEAR F3. WITHIN WORKING TEMPS.csv",
    "high_idle_working_temp_adjust_mode_0007":       "4. HIGH IDLE AT WORKING TEMP. ADJUST MODE 0007.csv",
    "low_idle_working_temp":                         "5. LOW IDLE AT WORKING TEMP.csv",
    "injector_cut_1_to_6_trans_stall_f3":            "6. INJECTOR CUT 1 TO 6. TRANS STALL GEAR F3. WITHIN WORKING TEMPS.csv",
    "injector_cut_123_then_456_adjust_0530":         "7. INJECTOR CUT 123 AT STALL. THEN 456 AT TRANS STALL. ADJUST 0530.csv",
    "regeneration_for_service":                      "8. REGENERATION FOR SERVICE.csv",
    "trans_stall_p_mode_2nd_gear_forward":           "9. TRANS STALL. P MODE. 2ND GEAR FORWARD. NO 0530 MODE.csv",
}

DISPLAY_NAMES = {
    "warm_up_low_idle_below_working_temp":           "Warm-up + Low Idle",
    "low_idle_working_temp":                         "Low Idle",
    "high_idle_working_temp_adjust_mode_0007":       "High Idle",
    "transmission_stall_high_idle_adjust_mode_0530": "Transmission Stall",
    "trans_stall_p_mode_2nd_gear_forward":           "Trans Stall (P mode)",
    "injector_cut_1_to_6_trans_stall_f3":            "Injector Cut 1–6",
    "injector_cut_123_then_456_adjust_0530":         "Injector Cut 123→456",
    "regeneration_for_service":                      "Regeneration",
}

SCENARIO_TO_GROUP = {
    "warm_up_low_idle_below_working_temp":           "Idle / Baseline",
    "low_idle_working_temp":                         "Idle / Baseline",
    "high_idle_working_temp_adjust_mode_0007":       "Idle / Baseline",
    "transmission_stall_high_idle_adjust_mode_0530": "Peak Load / Stall",
    "trans_stall_p_mode_2nd_gear_forward":           "Peak Load / Stall",
    "injector_cut_1_to_6_trans_stall_f3":            "Diagnostic Tests",
    "injector_cut_123_then_456_adjust_0530":         "Diagnostic Tests",
    "regeneration_for_service":                      "Service Mode",
}

ORDERED_SCENARIOS = [
    "warm_up_low_idle_below_working_temp",
    "low_idle_working_temp",
    "high_idle_working_temp_adjust_mode_0007",
    "transmission_stall_high_idle_adjust_mode_0530",
    "trans_stall_p_mode_2nd_gear_forward",
    "injector_cut_1_to_6_trans_stall_f3",
    "injector_cut_123_then_456_adjust_0530",
    "regeneration_for_service",
]

# ── CSS ───────────────────────────────────────────────────────────────────────
st.markdown(
    f"""
    <style>
        @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');

        html, body, [class*="css"] {{
            font-family: 'Inter', sans-serif;
        }}

        .stApp {{
            background-color: {BACKGROUND};
            color: {TEXT};
        }}

        /* ── layout ── */
        .block-container {{
            padding: 1.5rem 2rem 3rem;
            max-width: 1500px;
        }}
        @media (max-width: 768px) {{
            .block-container {{ padding: 1rem 0.8rem 2rem; }}
        }}

        /* ── sidebar ── */
        [data-testid="stSidebar"] {{
            background-color: {SURFACE};
            border-right: 1px solid {BORDER};
        }}
        [data-testid="stSidebar"] * {{ color: {TEXT}; }}
        .sidebar-section {{
            font-size: 0.7rem;
            font-weight: 600;
            text-transform: uppercase;
            letter-spacing: 0.08em;
            color: {SUBTEXT};
            margin: 1.2rem 0 0.35rem;
        }}

        /* ── hero card ──
           Same surface colour as everything else — no gradient that clashes.
           The green left border provides the accent without competing with
           the dark background. ── */
        .hero-card {{
            background: {SURFACE};
            border: 1px solid {BORDER};
            border-left: 3px solid {PRIMARY};
            border-radius: 16px;
            padding: 1.3rem 1.8rem;
            margin-bottom: 1.5rem;
            display: flex;
            align-items: center;
            gap: 1.4rem;
        }}
        .hero-logo {{
            height: 56px;
            width: auto;
            flex-shrink: 0;
        }}
        .hero-title {{
            font-size: clamp(1.2rem, 2.5vw, 1.8rem);
            font-weight: 700;
            color: {TEXT};
            margin: 0;
            line-height: 1.15;
        }}
        .hero-subtitle {{
            font-size: 0.85rem;
            color: {SUBTEXT};
            margin: 0.2rem 0 0;
        }}

        /* ── KPI cards ── */
        .kpi-grid {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(175px, 1fr));
            gap: 0.9rem;
            margin-bottom: 1.4rem;
        }}
        .kpi-card {{
            background: {SURFACE};
            border: 1px solid {BORDER};
            border-radius: 14px;
            padding: 1rem 1.2rem;
        }}
        .kpi-label {{
            font-size: 0.7rem;
            font-weight: 600;
            text-transform: uppercase;
            letter-spacing: 0.07em;
            color: {SUBTEXT};
            margin-bottom: 0.35rem;
        }}
        .kpi-value {{
            font-size: clamp(1.35rem, 2.5vw, 1.9rem);
            font-weight: 700;
            color: {TEXT};
            line-height: 1.05;
        }}
        .kpi-note {{
            font-size: 0.73rem;
            color: {PRIMARY};
            margin-top: 0.25rem;
        }}

        /* ── group heading ── */
        .group-heading {{
            font-size: 0.72rem;
            font-weight: 700;
            text-transform: uppercase;
            letter-spacing: 0.1em;
            margin: 1.8rem 0 0.8rem;
            padding-bottom: 0.45rem;
            border-bottom: 1px solid {BORDER};
        }}

        /* ── scenario chart card ── */
        .scenario-name {{
            font-size: 0.95rem;
            font-weight: 600;
            color: {TEXT};
        }}
        .scenario-meta {{
            font-size: 0.78rem;
            color: {SUBTEXT};
            margin-top: 0.12rem;
        }}

        /* ── badge ── */
        .badge {{
            display: inline-block;
            padding: 0.22rem 0.75rem;
            border-radius: 999px;
            font-size: 0.78rem;
            font-weight: 600;
            margin-right: 0.4rem;
            margin-bottom: 0.5rem;
        }}

        /* ── ranking card ── */
        .ranking-card {{
            background: {SURFACE};
            border: 1px solid {BORDER};
            border-radius: 14px;
            padding: 1.2rem 1.4rem 0.4rem;
            margin-bottom: 1.4rem;
        }}
        .ranking-title {{
            font-size: 1rem;
            font-weight: 600;
            color: {TEXT};
            margin: 0 0 0.2rem;
        }}
        .ranking-desc {{
            font-size: 0.8rem;
            color: {SUBTEXT};
            margin: 0 0 0.6rem;
        }}

        /* ── summary table ── */
        .summary-wrap {{
            background: {SURFACE};
            border: 1px solid {BORDER};
            border-radius: 14px;
            overflow: hidden;          /* clips the table corners cleanly */
            overflow-x: auto;
            margin-bottom: 0.8rem;
        }}
        .summary-table {{
            width: 100%;
            border-collapse: collapse;
            font-size: 0.88rem;
            min-width: 560px;          /* horizontal scroll on small screens */
        }}
        .summary-table thead tr {{
            background: {SURFACE_2};
        }}
        .summary-table th {{
            text-align: left;
            padding: 0.75rem 1rem;
            font-size: 0.75rem;
            font-weight: 600;
            text-transform: uppercase;
            letter-spacing: 0.06em;
            color: {SUBTEXT};
            border-bottom: 1px solid {BORDER};
            white-space: nowrap;
        }}
        .summary-table td {{
            padding: 0.7rem 1rem;
            color: {TEXT};
            border-bottom: 1px solid rgba(255,255,255,0.04);
            white-space: nowrap;
        }}
        .summary-table tr:last-child td {{
            border-bottom: none;
        }}
        .summary-table tbody tr:hover td {{
            background: rgba(255,255,255,0.03);
        }}
        /* group divider row */
        .group-divider td {{
            padding: 0.4rem 1rem 0.2rem;
            font-size: 0.7rem;
            font-weight: 700;
            text-transform: uppercase;
            letter-spacing: 0.09em;
            background: rgba(255,255,255,0.025);
            border-bottom: 1px solid {BORDER};
        }}
        /* energy bar cell */
        .energy-bar-cell {{
            min-width: 130px;
        }}
        .energy-bar-bg {{
            background: rgba(255,255,255,0.06);
            border-radius: 4px;
            height: 6px;
            width: 100%;
            margin-top: 4px;
        }}
        .energy-bar-fill {{
            height: 6px;
            border-radius: 4px;
        }}

        /* ── download button ── */
        .stDownloadButton button {{
            background: {PRIMARY};
            color: #0b0f13;
            border: none;
            border-radius: 10px;
            font-weight: 600;
            font-size: 0.85rem;
            padding: 0.5rem 1.1rem;
        }}
        .stDownloadButton button:hover {{
            background: {PRIMARY_D};
        }}

        /* hide default streamlit top bar */
        header[data-testid="stHeader"] {{ display: none; }}
    </style>
    """,
    unsafe_allow_html=True,
)

# ── Helpers ───────────────────────────────────────────────────────────────────
def hex_to_rgba(hex_colour, alpha=0.16):
    h = hex_colour.lstrip("#")
    r, g, b = tuple(int(h[i:i+2], 16) for i in (0, 2, 4))
    return f"rgba({r},{g},{b},{alpha})"

def integrate_power(y, x):
    if hasattr(np, "trapezoid"):
        return np.trapezoid(y, x)
    return np.trapz(y, x)

def load_weird_csv(path):
    with open(path, "r", encoding="utf-8", errors="ignore") as f:
        lines = f.readlines()
    if lines and lines[0].strip().lower() == "sep=,":
        lines = lines[1:]
    header_idx = None
    for i, line in enumerate(lines):
        if line.count(",") >= 5 and (
            "engine" in line.lower() or "date" in line.lower() or "time" in line.lower()
        ):
            header_idx = i
            break
    if header_idx is None:
        for i, line in enumerate(lines):
            if line.count(",") >= 5:
                header_idx = i
                break
    if header_idx is None:
        raise ValueError(f"Could not detect header row in {path}")
    return pd.read_csv(io.StringIO("".join(lines[header_idx:])), low_memory=False)

@st.cache_data(show_spinner=False)
def load_and_process_data():
    processed = {}
    summary_rows = []

    for scenario, file_name in SCENARIO_FILES.items():
        if not os.path.exists(file_name):
            continue
        try:
            df = load_weird_csv(file_name)
            df.columns = [str(c).strip() for c in df.columns]

            required_cols = ["Date", "Time", "Engine Speed (RPM)", "Net Engine Torque (N*m)"]
            if any(c not in df.columns for c in required_cols):
                continue

            temp = df.copy()
            temp["Engine Speed (RPM)"]      = pd.to_numeric(temp["Engine Speed (RPM)"],      errors="coerce")
            temp["Net Engine Torque (N*m)"] = pd.to_numeric(temp["Net Engine Torque (N*m)"], errors="coerce")
            temp["timestamp"] = pd.to_datetime(
                temp["Date"].astype(str).str.strip() + " " + temp["Time"].astype(str).str.strip(),
                errors="coerce",
            )
            temp = temp.dropna(subset=["Engine Speed (RPM)", "Net Engine Torque (N*m)", "timestamp"]).copy()
            temp = temp.sort_values("timestamp").reset_index(drop=True)

            if len(temp) < 2:
                continue

            temp["elapsed_seconds"]   = (temp["timestamp"] - temp["timestamp"].iloc[0]).dt.total_seconds()
            temp["Power Output (kW)"] = (
                temp["Net Engine Torque (N*m)"] * 2 * np.pi * temp["Engine Speed (RPM)"]
            ) / 60000

            energy_kWs    = integrate_power(temp["Power Output (kW)"].to_numpy(), temp["elapsed_seconds"].to_numpy())
            energy_kWh    = energy_kWs / 3600.0
            duration_s    = float(temp["elapsed_seconds"].iloc[-1])
            peak_power_kW = float(temp["Power Output (kW)"].max())
            avg_power_kW  = energy_kWs / duration_s if duration_s > 0 else np.nan

            processed[scenario] = temp
            summary_rows.append({
                "Scenario key":    scenario,
                "Scenario":        DISPLAY_NAMES[scenario],
                "Group":           SCENARIO_TO_GROUP[scenario],
                "Duration (s)":    round(duration_s, 1),
                "Avg power (kW)":  round(float(avg_power_kW), 1),
                "Peak power (kW)": round(peak_power_kW, 1),
                "Energy (kWh)":    round(float(energy_kWh), 2),
            })
        except Exception:
            continue

    return processed, pd.DataFrame(summary_rows)

# ── Chart builders ────────────────────────────────────────────────────────────
def build_ranking_chart(df_in):
    df = df_in.sort_values("Energy (kWh)", ascending=True).copy()
    max_val = df["Energy (kWh)"].max()

    fig = go.Figure()
    fig.add_trace(go.Bar(
        x=df["Energy (kWh)"],
        y=df["Scenario"],
        orientation="h",
        marker=dict(
            color=[hex_to_rgba(GROUP_COLOURS[g], 0.75) for g in df["Group"]],
            line=dict(color=[GROUP_COLOURS[g] for g in df["Group"]], width=1.5),
        ),
        text=[f"  {v:.2f} kWh" for v in df["Energy (kWh)"]],
        textposition="outside",
        textfont=dict(size=12, color=TEXT),
        hovertemplate="<b>%{y}</b><br>Energy: %{x:.2f} kWh<extra></extra>",
    ))
    fig.update_layout(
        template="plotly_dark",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        height=300,
        margin=dict(t=8, l=10, r=85, b=35),
        font=dict(color=TEXT, family="Inter, Arial, sans-serif", size=12),
        xaxis=dict(
            title="Energy (kWh)",
            showgrid=True, gridcolor=GRID,
            range=[0, max_val * 1.22],
            zeroline=False,
        ),
        yaxis=dict(showgrid=False),
        bargap=0.35,
    )
    return fig

def build_scenario_chart(temp, scenario_key):
    colour = GROUP_COLOURS[SCENARIO_TO_GROUP[scenario_key]]
    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=temp["elapsed_seconds"],
        y=temp["Power Output (kW)"],
        mode="lines",
        line=dict(color=colour, width=2),
        # Shaded area = visual representation of energy (∫ Power dt).
        # Larger filled area = more energy consumed in that test window.
        fill="tozeroy",
        fillcolor=hex_to_rgba(colour, 0.10),
        name=DISPLAY_NAMES[scenario_key],
        hovertemplate="t = %{x:.1f} s<br>Power: %{y:.1f} kW<extra></extra>",
    ))
    fig.update_layout(
        template="plotly_dark",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        height=230,
        margin=dict(t=8, l=50, r=12, b=38),
        font=dict(color=TEXT, family="Inter, Arial, sans-serif", size=11),
        showlegend=False,
        xaxis=dict(title="Time (s)", showgrid=True, gridcolor=GRID, zeroline=False),
        yaxis=dict(title="Power (kW)",        showgrid=True, gridcolor=GRID, zeroline=False),
    )
    return fig

def build_summary_table_html(df_in):
    """
    Build a rich HTML summary table that:
    - Groups rows by scenario category with a coloured divider row
    - Shows an inline energy bar so magnitude is immediately visual
    - Colour-codes the group name cell to match the chart palette
    """
    df = df_in.sort_values(["Group", "Energy (kWh)"], ascending=[True, False]).copy()
    max_energy = df["Energy (kWh)"].max()

    rows_html = ""
    current_group = None

    for _, row in df.iterrows():
        group   = row["Group"]
        colour  = GROUP_COLOURS[group]

        # Insert a coloured group divider whenever the group changes
        if group != current_group:
            current_group = group
            rows_html += (
                f"<tr class='group-divider'>"
                f"<td colspan='5' style='color:{colour}'>{group}</td>"
                f"</tr>"
            )

        # Mini energy bar: width proportional to max energy in the visible set
        bar_pct  = (row["Energy (kWh)"] / max_energy) * 100 if max_energy > 0 else 0
        bar_html = (
            f"<div style='font-weight:600;color:{TEXT}'>{row['Energy (kWh)']:.2f} kWh</div>"
            f"<div class='energy-bar-bg'>"
            f"<div class='energy-bar-fill' style='width:{bar_pct:.1f}%;background:{colour}'></div>"
            f"</div>"
        )

        rows_html += (
            f"<tr>"
            # Coloured left border via box-shadow (border-left on td breaks collapse)
            f"<td style='box-shadow:inset 3px 0 0 {colour};padding-left:1.1rem'>"
            f"<span style='font-weight:500'>{row['Scenario']}</span></td>"
            f"<td>{row['Duration (s)']:.0f} s</td>"
            f"<td>{row['Avg power (kW)']:.1f} kW</td>"
            f"<td>{row['Peak power (kW)']:.1f} kW</td>"
            f"<td class='energy-bar-cell'>{bar_html}</td>"
            f"</tr>"
        )

    return (
        f"<div class='summary-wrap'>"
        f"<table class='summary-table'>"
        f"<thead><tr>"
        f"<th>Scenario</th>"
        f"<th>Duration</th>"
        f"<th>Avg power</th>"
        f"<th>Peak power</th>"
        f"<th>Energy</th>"
        f"</tr></thead>"
        f"<tbody>{rows_html}</tbody>"
        f"</table>"
        f"</div>"
    )

# ── Load data ─────────────────────────────────────────────────────────────────
processed, summary_df = load_and_process_data()

if summary_df.empty:
    st.error("No scenario files found. Make sure the CSV files are in the same directory as app.py.")
    st.stop()

# ── Sidebar ───────────────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown("<div class='sidebar-section'>Scenario groups</div>", unsafe_allow_html=True)
    selected_groups = st.multiselect(
        label="groups",
        options=list(GROUP_COLOURS.keys()),
        default=list(GROUP_COLOURS.keys()),
        label_visibility="collapsed",
    )

    st.markdown("<div class='sidebar-section'>Scenarios</div>", unsafe_allow_html=True)
    selected_scenarios = st.multiselect(
        label="scenarios",
        options=[s for s in ORDERED_SCENARIOS if s in processed],
        default=[s for s in ORDERED_SCENARIOS if s in processed],
        format_func=lambda x: DISPLAY_NAMES[x],
        label_visibility="collapsed",
    )

# ── Filtered summary ──────────────────────────────────────────────────────────
visible_summary = summary_df[
    summary_df["Group"].isin(selected_groups) &
    summary_df["Scenario key"].isin(selected_scenarios)
].copy()

# ── Hero card ─────────────────────────────────────────────────────────────────
logo_img_tag = ""
if Path("logo.png").exists():
    with open("logo.png", "rb") as _f:
        _b64 = base64.b64encode(_f.read()).decode()
    logo_img_tag = f'<img src="data:image/png;base64,{_b64}" class="hero-logo" alt="HydroStar logo">'

st.markdown(
    f"""
    <div class="hero-card">
        {logo_img_tag}
        <div>
            <p class="hero-title">Komatsu KKB Duty Cycle Explorer</p>
            <p class="hero-subtitle">HydroStar &nbsp;·&nbsp; Scenario-level power &amp; energy analysis</p>
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)

# ── KPI row ───────────────────────────────────────────────────────────────────
if not visible_summary.empty:
    total_energy  = visible_summary["Energy (kWh)"].sum()
    peak_power    = visible_summary["Peak power (kW)"].max()
    longest_dur   = visible_summary["Duration (s)"].max()
    avg_power_all = (visible_summary["Energy (kWh)"].sum() * 3600) / visible_summary["Duration (s)"].sum()

    kpi_html = "<div class='kpi-grid'>"
    for label, value, note in [
        ("Total energy",       f"{total_energy:.2f} kWh",  "Sum across selected scenarios"),
        ("Average power",      f"{avg_power_all:.1f} kW",  "Energy ÷ total duration"),
        ("Highest peak power", f"{peak_power:.1f} kW",     "Maximum instantaneous power"),
        ("Longest test",       f"{longest_dur:.0f} s",     "Longest duty cycle window"),
    ]:
        kpi_html += (
            f"<div class='kpi-card'>"
            f"<div class='kpi-label'>{label}</div>"
            f"<div class='kpi-value'>{value}</div>"
            f"<div class='kpi-note'>{note}</div>"
            f"</div>"
        )
    kpi_html += "</div>"
    st.markdown(kpi_html, unsafe_allow_html=True)

# ── Group badges ──────────────────────────────────────────────────────────────
badge_html = ""
for group, colour in GROUP_COLOURS.items():
    if group in selected_groups:
        badge_html += (
            f"<span class='badge' style='color:{colour};"
            f"background:{hex_to_rgba(colour, 0.12)};"
            f"border:1px solid {hex_to_rgba(colour, 0.30)}'>{group}</span>"
        )
st.markdown(badge_html, unsafe_allow_html=True)

# ── Energy ranking chart ──────────────────────────────────────────────────────
if not visible_summary.empty:
    st.markdown(
        f"<div class='ranking-card'>"
        f"<p class='ranking-title'>Energy Ranking</p>"
        f"<p class='ranking-desc'>Total energy consumed per test scenario",
        unsafe_allow_html=True,
    )
    st.plotly_chart(build_ranking_chart(visible_summary), use_container_width=True)
    st.markdown("</div>", unsafe_allow_html=True)

# ── Per-scenario power charts ─────────────────────────────────────────────────
for group in GROUP_COLOURS:
    group_scenarios = [
        s for s in ORDERED_SCENARIOS
        if s in processed
        and s in selected_scenarios
        and SCENARIO_TO_GROUP[s] == group
        and group in selected_groups
    ]
    if not group_scenarios:
        continue

    colour = GROUP_COLOURS[group]
    st.markdown(
        f"<div class='group-heading' style='color:{colour}'>{group}</div>",
        unsafe_allow_html=True,
    )

    for row_start in range(0, len(group_scenarios), 2):
        pair = group_scenarios[row_start:row_start + 2]
        cols = st.columns(len(pair), gap="medium")

        for col, scenario_key in zip(cols, pair):
            row        = visible_summary[visible_summary["Scenario key"] == scenario_key].iloc[0]
            energy_kWh = row["Energy (kWh)"]
            peak_kW    = row["Peak power (kW)"]
            avg_kW     = row["Avg power (kW)"]
            duration_s = row["Duration (s)"]

            with col:
                st.markdown(
                    f"<div style='"
                    f"background:{SURFACE};"
                    f"border:1px solid {BORDER};"
                    f"border-top:3px solid {colour};"
                    f"border-radius:14px 14px 0 0;"
                    f"padding:0.85rem 1.1rem 0.5rem'>"
                    f"<div class='scenario-name'>{DISPLAY_NAMES[scenario_key]}</div>"
                    f"<div class='scenario-meta'>"
                    f"{energy_kWh:.2f}&thinsp;kWh"
                    f"&nbsp;&nbsp;avg {avg_kW:.1f}&thinsp;kW"
                    f"&nbsp;&nbsp;peak {peak_kW:.1f}&thinsp;kW"
                    f"&nbsp;&nbsp;{duration_s:.0f}&thinsp;s"
                    f"</div>"
                    f"</div>",
                    unsafe_allow_html=True,
                )
                st.markdown(
                    f"<div style='"
                    f"background:{SURFACE};"
                    f"border:1px solid {BORDER};"
                    f"border-top:none;"
                    f"border-radius:0 0 14px 14px;"
                    f"padding:0 0.3rem 0.1rem;"
                    f"margin-bottom:1.2rem'>",
                    unsafe_allow_html=True,
                )
                st.plotly_chart(
                    build_scenario_chart(processed[scenario_key], scenario_key),
                    use_container_width=True,
                )
                st.markdown("</div>", unsafe_allow_html=True)

# ── Summary table ─────────────────────────────────────────────────────────────
st.markdown(
    f"<div style='margin:2rem 0 0.7rem;font-size:1rem;font-weight:600;color:{TEXT}'>"
    f"Summary</div>",
    unsafe_allow_html=True,
)

st.markdown(build_summary_table_html(visible_summary), unsafe_allow_html=True)

csv_bytes = (
    visible_summary
    .drop(columns=["Scenario key"])
    .sort_values(["Group", "Energy (kWh)"], ascending=[True, False])
    .to_csv(index=False)
    .encode("utf-8-sig")   # BOM tells Excel to read as UTF-8, fixing special characters
)
st.download_button(
    "Download summary CSV",
    data=csv_bytes,
    file_name="kkb_energy_summary.csv",
    mime="text/csv",
)
