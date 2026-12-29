"""
Workforce burnout and absenteeism dashboard.

Every figure comes from a view of the `analytics` schema (scripts/kpis/), built on
the data validated and loaded by the pipeline. The dashboard only displays.
"""

from html import escape

import pandas as pd
import plotly.express as px
import psycopg2
import streamlit as st

st.set_page_config(page_title="Workforce Burnout And Absenteeism", layout="wide")

# ---------------- COLOURS ----------------

INK, MUTED, PAPER = "#202D49", "#596780", "#F4F6FC"
RULE, GRID = "#DCE3F0", "#E4E9F4"
BLUE, AZURE, SKY, CYAN = "#5266C7", "#69A8D7", "#B8CDF5", "#E9AA62"
INDIGO = "#8874C8"
BLUE_DEEP = "#4358A6"
PALETTE = [BLUE, INDIGO, BLUE_DEEP, AZURE, "#A79AD8", SKY]

FONT = "'Instrument Sans', system-ui, sans-serif"
DISPLAY = "'Bricolage Grotesque', 'Instrument Sans', sans-serif"

RISK_BLUE1 = "#2B3D64"
RISK_MID = "#6881AC"
RISK_BLUE = "#7F8DDE"

STATUS_COLORS = {"Critical": RISK_BLUE1, "Elevated": RISK_MID, "Normal": RISK_BLUE}
RISK_COLORS = {"CRITICAL": RISK_BLUE1, "WARNING": RISK_MID, "NORMAL": RISK_BLUE}

# ---------------- CSS ----------------

st.markdown(f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Bricolage+Grotesque:opsz,wght@12..96,500;12..96,700&family=Instrument+Sans:wght@400;500;600&display=swap');
.stApp, .stApp p, .stApp small {{ font-family:{FONT}; }}
.stApp {{ background-color:{PAPER}; background-image:none; color:{INK}; }}
header[data-testid="stHeader"] {{ display:none!important; }}
[data-testid="stToolbar"],[data-testid="stDecoration"],[data-testid="stStatusWidget"],
[data-testid="stMainMenu"],#MainMenu,.stDeployButton,[data-testid="stDeployButton"],footer {{
    display:none!important; visibility:hidden!important;
}}
section[data-testid="stSidebar"],[data-testid="stSidebarCollapsedControl"],
[data-testid="stExpandSidebarButton"] {{ display:none!important; }}
.block-container {{ max-width:1250px; padding:2rem 1.5rem 4rem; }}

.stApp .hero {{
    display:grid; grid-template-columns:1.4fr 1fr; gap:2rem; align-items:center;
    background:linear-gradient(120deg,#253665,#4358A6 65%,#6579D4);
    border-radius:24px; padding:2.6rem; box-shadow:0 12px 28px rgba(51,68,135,.15);
}}
.stApp .hero * {{ color:#F8FAFF; }}
.stApp .hero h1 {{
    font-family:{DISPLAY}; font-size:clamp(2rem,4vw,3.1rem); line-height:1.12;
    letter-spacing:-.035em; margin:.4rem 0 1rem; padding:0;
}}
.stApp .hero p {{ font-size:1rem; line-height:1.6; opacity:.92; margin:0; }}
.hero .eyebrow {{ font-size:.75rem; font-weight:700; letter-spacing:.15em; color:#C7D4FF; }}
.hero .metric-panel {{
    background:rgba(255,255,255,.12); border:1px solid rgba(255,255,255,.22);
    border-radius:18px; padding:1.5rem;
}}
.hero .metric-value {{ font-family:{DISPLAY}; font-size:3.4rem; font-weight:800; line-height:1.1; }}
.hero .metric-label {{ font-size:.95rem; font-weight:600; margin:.4rem 0 1rem; }}
.hero .track {{ height:12px; border-radius:20px; background:rgba(255,255,255,.22); overflow:hidden; }}
.hero .fill {{ height:100%; background:#FFCE91; border-radius:20px; }}
.hero .metric-note {{ font-size:.8rem; margin-top:.8rem; color:#DCE5FF; line-height:1.5; }}

.stats {{ display:flex; flex-wrap:wrap; gap:1rem; margin:1.4rem 0; }}
.stats .stat {{
    flex:1; min-width:160px; padding:1.3rem 1.4rem;
    border:1px solid rgba(255,255,255,.85); border-radius:20px;
    box-shadow:0 8px 22px rgba(55,65,125,.09);
    display:flex; align-items:center; gap:1rem;
}}
.stats .stat-people,.stats .stat-hours,.stats .stat-overtime,.stats .stat-absence {{
    background:linear-gradient(135deg,#F0F5FF 0%,#E8EFFF 50%,#EDE7FF 100%);
}}
.stats .stat-icon {{
    display:flex; align-items:center; justify-content:center;
    width:52px; height:52px; flex-shrink:0; border-radius:16px; color:white;
    background:linear-gradient(145deg,#5266C7,#8874C8);
    box-shadow:0 5px 14px rgba(82,102,199,.22);
}}
.stApp .stats b {{
    display:block; font-family:{DISPLAY}; font-size:2.3rem; color:#4358A6;
    letter-spacing:-.03em; line-height:1.2;
}}
.stApp .stats span {{ color:{MUTED}; font-size:.9rem; }}

.stApp .section-title {{
    margin:3rem 0 1.1rem; display:flex; align-items:center; gap:1rem; scroll-margin-top:90px;
}}
.stApp .section-number {{
    display:flex; align-items:center; justify-content:center; flex-shrink:0;
    width:3.2rem; height:3.2rem; border-radius:15px;
    background:linear-gradient(145deg,#5266C7,#8874C8); color:white;
    font-family:{DISPLAY}; font-size:1.1rem; font-weight:700;
    box-shadow:0 5px 14px rgba(82,102,199,.22);
}}
.stApp .section-title h2 {{
    font-family:{DISPLAY}; font-size:1.8rem; letter-spacing:-.025em; margin:0; padding:0;
}}
.stApp .section-title p {{ color:{MUTED}; margin:.3rem 0 0; }}
.stApp .chart-title {{
    font-family:{DISPLAY}; font-size:1.15rem; font-weight:700; color:{INK};
}}

[class*="st-key-card_"] {{
    background:#FFFFFF; border:1px solid {RULE}!important; border-radius:20px;
    padding:1.4rem; box-shadow:0 4px 16px rgba(42,57,110,.04);
}}

.stApp .big {{
    font-family:{DISPLAY}; font-size:2.3rem!important; font-weight:800;
    color:{BLUE}; margin:0;
}}

.stApp .insight {{
    display:flex; align-items:flex-start; gap:1rem; margin:1rem 0 .25rem;
    padding:1.1rem 1.3rem; border-radius:16px;
    background:linear-gradient(120deg,#EEF2FF,#F4F0FF);
    border:1px solid #D8DDF5; color:{INK}; line-height:1.55;
}}
.stApp .insight-icon {{
    display:flex; align-items:center; justify-content:center; flex-shrink:0;
    width:30px; height:30px; border-radius:10px; color:white;
    background:linear-gradient(145deg,#5266C7,#8874C8); font-weight:700;
}}
.stApp .insight-label {{ color:{BLUE_DEEP}; font-weight:700; font-size:.85rem; margin-bottom:.2rem; }}

.stApp [data-testid="stRadio"] label,
.stApp [data-testid="stRadio"] label p,
.stApp [data-testid="stRadio"] > label {{ color:{INK}!important; }}
.stApp [data-testid="stRadio"] input {{ accent-color:#5266C7!important; }}
.stApp [data-testid="stRadio"] [role="radio"][aria-checked="true"],
.stApp [data-testid="stRadio"] label:has(input:checked) > div:first-child,
.stApp [data-testid="stRadio"] label:has(input:checked) [data-baseweb="radio"] > div {{
    border-color:#5266C7!important; background-color:#5266C7!important;
}}
.stApp [data-testid="stRadio"] [aria-checked="true"] svg,
.stApp [data-testid="stRadio"] [aria-checked="true"] circle,
.stApp [data-testid="stRadio"] [aria-checked="true"] path {{
    fill:#5266C7!important; stroke:#5266C7!important; color:#5266C7!important;
}}
.stApp [data-testid="stExpander"] summary {{ color:{INK}!important; }}
.stApp [data-testid="stExpander"] summary svg {{ color:{BLUE_DEEP}!important; }}
.stApp [data-testid="stExpander"] summary span,
.stApp [data-testid="stExpander"] summary p {{ color:{INK}!important; }}
.stApp [data-testid="stRadio"] label p {{ color:{INK}!important; opacity:1!important; }}

@media(max-width:750px) {{
    .stApp .hero {{ grid-template-columns:1fr; padding:1.5rem; gap:1rem; }}
    .block-container {{ padding:2rem .8rem 3rem; }}
}}

.stApp .data-table-wrap {{
    overflow-x:auto; margin:.8rem 0; border:1px solid #DCE3F0;
    border-radius:14px; background:#FFFFFF;
}}
.stApp .data-table {{
    width:100%; border-collapse:collapse; font-family:{FONT};
    font-size:.88rem; color:#202D49; text-align:left;
}}
.stApp .data-table th {{
    background:#E8EDFC; color:#344785; font-weight:600; padding:13px 16px;
    white-space:nowrap; border-bottom:1px solid #DCE3F0;
}}
.stApp .data-table td {{
    padding:12px 16px; border-bottom:1px solid #E6EAF3;
    vertical-align:middle; white-space:nowrap;
}}
.stApp .data-table tbody tr {{ background:#FFFFFF; }}
.stApp .data-table tbody tr:hover {{ background:#EAF0FF; }}
.stApp .data-table tbody tr:last-child td {{ border-bottom:0; }}
.stApp .data-table .num {{ text-align:right; font-variant-numeric:tabular-nums; }}
.stApp .data-table .status {{
    display:inline-block; padding:3px 10px; border-radius:20px;
    font-size:.78rem; font-weight:600;
}}

/* STATUS BADGES — matched to the graph blue palette, no red */
.stApp .data-table .critical {{
    background:#E3E8F6;
    color:#2B3D64;
}}
.stApp .data-table .elevated,
.stApp .data-table .warning {{
    background:#EAF0FA;
    color:#3F568A;
}}
.stApp .data-table .normal {{
    background:#EEF3FC;
    color:#5266C7;
}}

</style>
""", unsafe_allow_html=True)

# ------------------------------------------------------------------ data access

def query(sql: str, params=None) -> pd.DataFrame:
    conn = psycopg2.connect(**dict(st.secrets["postgres"]))
    try:
        with conn.cursor() as cur:
            cur.execute(sql, params)
            df = pd.DataFrame(cur.fetchall(), columns=[c.name for c in cur.description])
    finally:
        conn.close()
    for column in df.columns:
        if df[column].dtype == object:
            try:
                df[column] = pd.to_numeric(df[column])
            except (ValueError, TypeError):
                pass
    return df


@st.cache_data(ttl=60)
def view(name: str) -> pd.DataFrame:
    return query(f"SELECT * FROM analytics.{name}")

# ------------------------------------------------------------------ helpers

def section_title(num, heading, description):
    st.markdown(
        f'<div class="section-title" id="section-{num}">'
        f'<span class="section-number">{num}</span>'
        f'<div><h2>{heading}</h2><p>{description}</p></div></div>',
        unsafe_allow_html=True
    )


def card(key):
    return st.container(border=True, key=f"card_{key}")


def title(text, anchor=None):
    tag = f' id="{anchor}"' if anchor else ""
    st.markdown(f'<div{tag} class="chart-title">{text}</div>', unsafe_allow_html=True)


def show(fig, height=380, legend=False, side=5, left=None):
    fig.update_layout(
        height=height,
        margin=dict(l=left or side, r=max(side, 30), t=30, b=115 if legend else 65),
        showlegend=legend,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family=FONT, color=INK, size=13),
        legend=dict(
            orientation="h", yanchor="top", y=-0.38, x=0,
            title_text="", font=dict(size=11)
        ) if legend else None
    )
    fig.update_xaxes(automargin=True, title_text=None, tickangle=-25, tickfont=dict(size=11))
    fig.update_yaxes(automargin=True, gridcolor=GRID, tickfont=dict(size=11))
    st.plotly_chart(fig, use_container_width=True, theme=None, config={"displayModeBar": False})


def bar(df, x, y, title=None, color=None, text_format=".2f",
        color_map=None, series_color=BLUE, **kwargs):
    fig = px.bar(
        df, x=x, y=y, color=color, text=y, title=title,
        color_discrete_sequence=[series_color, INDIGO, BLUE_DEEP, AZURE, SKY],
        color_discrete_map=color_map, **kwargs
    )
    fig.update_traces(texttemplate="%{text:" + text_format + "}")
    fig.update_yaxes(title=None)
    if title:
        fig.update_layout(title=dict(x=0, font=dict(size=14, family=DISPLAY, color=INK)))
    return fig


def table(df, names):
    data = df[list(names)].rename(columns=names)
    numeric = {col for col in data if pd.api.types.is_numeric_dtype(data[col])}
    headers = []
    for col in data:
        cls = ' class="num"' if col in numeric else ""
        headers.append(f"<th{cls}>{escape(str(col))}</th>")
    rows = []
    for values in data.itertuples(index=False, name=None):
        cells = []
        for col, value in zip(data.columns, values):
            cls = ' class="num"' if col in numeric else ""
            if pd.isna(value):
                text = "—"
            elif col in numeric:
                text = f"{value:,.0f}" if float(value).is_integer() else f"{value:,.2f}"
            else:
                text = escape(str(value))
            status = str(value).strip().lower()
            if col == "Status" and status in {"critical", "elevated", "normal", "warning"}:
                text = f'<span class="status {status}">{text}</span>'
            cells.append(f"<td{cls}>{text}</td>")
        rows.append("<tr>" + "".join(cells) + "</tr>")
    st.markdown(
        '<div class="data-table-wrap"><table class="data-table"><thead><tr>'
        + "".join(headers) + "</tr></thead><tbody>" + "".join(rows) + "</tbody></table></div>",
        unsafe_allow_html=True
    )


def stat_icon(paths):
    return (
        f'<svg width="26" height="26" viewBox="0 0 24 24" fill="none" '
        f'stroke="currentColor" stroke-width="1.8" stroke-linecap="round" '
        f'stroke-linejoin="round" aria-hidden="true">{paths}</svg>'
    )


def stat_card(style, icon, value, label):
    return (
        f'<div class="stat stat-{style}">'
        f'<div class="stat-icon">{icon}</div>'
        f'<div><b>{value}</b><span>{label}</span></div></div>'
    )

# ------------------------------------------------------------------ load

try:
    overtime = view("vw_kpi_overtime_department").sort_values("rank_overtime")
except Exception as exc:
    st.error("Cannot read the analytics views. Check .streamlit/secrets.toml and run the SQL scripts.")
    st.code(str(exc))
    st.stop()

burnout = view("vw_kpi_burnout_department").sort_values("critical_rate_pct", ascending=False)
unplanned = view("vw_kpi_unplanned_department").sort_values("unplanned_rate_pct", ascending=False)
reasons = view("vw_kpi_absence_reasons")
weekday = view("vw_kpi_unplanned_weekday").sort_values("weekday")

critical_dept = overtime.iloc[0]["department_name"]
top_day = weekday.loc[weekday["events"].idxmax()]
total_critical = int(burnout["critical_count"].sum())

# ------------------------------------------------------------------ HERO + KEY STATS

pct_critical = (
    100 * total_critical / max(burnout["employees"].sum(), 1)
    if "employees" in burnout.columns else 0
)

st.markdown(
    f'<div class="hero"><div>'
    f'<div class="eyebrow">WORKFORCE BURNOUT & ABSENTEEISM</div>'
    f'<h1>Critical burnout risk</h1>'
    f'<p>Reference year: 6 Jan 2025 to 4 Jan 2026. '
    f'Synthetic data: associations, not proof of cause.</p></div>'
    f'<div class="metric-panel">'
    f'<div class="metric-value">{total_critical}</div>'
    f'<div class="metric-label">employees at critical risk</div>'
    f'<div class="track"><div class="fill" style="width:{min(100, pct_critical):.0f}%"></div></div>'
    f'<div class="metric-note">{total_critical:,} out of {int(burnout["employees"].sum()):,} '
    f'employees ({pct_critical:.1f}%).</div></div></div>',
    unsafe_allow_html=True
)

people_icon = stat_icon(
    '<path d="M16 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2"/>'
    '<circle cx="10" cy="7" r="4"/>'
    '<path d="M20 21v-2a4 4 0 0 0-3-3.87M16 3.13a4 4 0 0 1 0 7.75"/>'
)
hours_icon = stat_icon('<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>')
absence_icon = stat_icon(
    '<path d="M8 2v4M16 2v4M3 10h18M5 4h14a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H5'
    'a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2z"/>'
)
day_icon = stat_icon(
    '<path d="M12 2v4M12 18v4M4.93 4.93l2.83 2.83M16.24 16.24l2.83 2.83'
    'M2 12h4M18 12h4M4.93 19.07l2.83-2.83M16.24 7.76l2.83-2.83"/>'
)

stats_html = (
    stat_card("people", people_icon, f"{total_critical}", "critical burnout risk")
    + stat_card("hours", hours_icon, f"{overtime.iloc[0]['avg_weekly_overtime']:.2f} h",
                f"highest overtime · {critical_dept}")
    + stat_card("absence", absence_icon, f"{unplanned.iloc[0]['unplanned_rate_pct']:.1f}%",
                f"highest unplanned · {unplanned.iloc[0]['department_name']}")
    + stat_card("overtime", day_icon, top_day["day_name"],
                f"{int(top_day['events']):,} peak unplanned events")
)
st.markdown(f'<div class="stats">{stats_html}</div>', unsafe_allow_html=True)

# ------------------------------------------------------------------ 1. Critical department

section_title("01", "Critical department (workload)", "Who carries the heaviest workload?")

with card("overtime"):
    title("Average weekly overtime per employee")
    c1, c2 = st.columns(2, gap="large")
    with c1:
        fig = bar(overtime, "department_name", "avg_weekly_overtime",
                  color="department_status", color_map=STATUS_COLORS, text_format=".2f")
        fig.update_xaxes(categoryorder="array", categoryarray=overtime["department_name"].tolist())
        fig.add_hline(y=5, line_dash="dot", annotation_text="5 h elevated", line_color=MUTED)
        fig.add_hline(y=8.5, line_dash="dot", annotation_text="8.5 h critical", line_color=MUTED)
        show(fig, 360)
    with c2:
        quarter = view("vw_kpi_overtime_quarter").sort_values("quarter")
        fig = px.line(quarter, x="quarter", y="avg_weekly_overtime",
                      color="department_name", markers=True, color_discrete_sequence=PALETTE)
        fig.update_layout(title=None)
        show(fig, 360, legend=True)

    table(overtime, {
        "department_name": "Department", "employees": "Employees",
        "overtime_pct_of_hours": "Overtime % of hours",
        "avg_weekly_hours": "Avg hours / week",
        "avg_weekly_overtime": "Avg overtime / week",
        "department_status": "Status"
    })

    top = overtime.iloc[0]
    st.markdown(
        f'<div class="insight"><div class="insight-icon">i</div><div>'
        f'<div class="insight-label">Workload insight</div>'
        f'<div><strong>{top["department_name"]}</strong> is the critical department: '
        f'{top["overtime_pct_of_hours"]:.1f}% of its hours are overtime, '
        f'with {top["avg_weekly_hours"]:.1f} h worked per week on average.</div>'
        f'</div></div>', unsafe_allow_html=True
    )

# ------------------------------------------------------------------ 2. Unplanned absence causes

section_title("02", "Unplanned absence causes", "Why are people absent without planning it?")

with card("reasons"):
    title("Share of unplanned absences by reason")
    c1, c2 = st.columns(2, gap="large")
    for column, scope in ((c1, "All company"), (c2, critical_dept)):
        data = reasons[reasons["department_name"] == scope].sort_values("percentage")
        fig = px.bar(data, x="percentage", y="absence_reason", orientation="h",
                     text="percentage", color_discrete_sequence=[BLUE])
        fig.update_traces(texttemplate="%{text:.1f}%")
        fig.update_layout(title=dict(text=scope, x=0,
                                     font=dict(size=14, family=DISPLAY, color=INK)))
        with column:
            show(fig, 300, left=140)

    dept_first = reasons[reasons["department_name"] == critical_dept].sort_values("percentage").iloc[-1]
    company = reasons[reasons["department_name"] == "All company"].sort_values("percentage", ascending=False)

# ------------------------------------------------------------------ 3. Unplanned by department

section_title("03", "Unplanned absences by department",
              "Volume, rate per employee and share of absence days.")

with card("unplanned"):
    title("Unplanned absence volume and rates")
    c1, c2, c3 = st.columns(3)
    with c1:
        show(bar(unplanned, "department_name", "unplanned_events",
                 text_format=",.0f", series_color=BLUE), 320)
        st.caption("Unplanned absences (count)")
    with c2:
        show(bar(unplanned.sort_values("events_per_employee", ascending=False),
                 "department_name", "events_per_employee", series_color=BLUE), 320)
        st.caption("Unplanned absences per employee")
    with c3:
        show(bar(unplanned, "department_name", "unplanned_rate_pct",
                 text_format=".1f", series_color=BLUE), 320)
        st.caption("Unplanned % of absence days")

    weekday_fig = bar(weekday, "day_name", "events", text_format=",.0f", series_color=BLUE)
    weekday_fig.update_traces(
        marker_color=["#AFC5F2", "#91ADE9", "#7594DD", "#607DCE", "#4358A6"]
    )
    show(weekday_fig, 280)
    st.caption("Unplanned absences by weekday")

    highest = unplanned.sort_values("events_per_employee", ascending=False).iloc[0]

# ------------------------------------------------------------------ 4. Burnout risk

section_title("04", "Burnout risk",
              "CRITICAL = (average > 48 h or peak week > 58 h) and annual leave < 10 days. "
              "WARNING = average 45 to 48 h or leave 10 to 15 days.")

with card("burnout"):
    title("Employees by risk level")
    c1, c2 = st.columns([1.3, 1], gap="large")
    with c1:
        long = burnout.rename(columns={
            "critical_count": "CRITICAL", "warning_count": "WARNING", "normal_count": "NORMAL"
        })
        fig = px.bar(long, x="department_name", y=["NORMAL", "WARNING", "CRITICAL"],
                     color_discrete_map=RISK_COLORS)
        fig.update_yaxes(title=None)
        show(fig, 380, legend=True)
    with c2:
        show(bar(burnout, "department_name", "critical_rate_pct",
                 text_format=".1f", series_color=RISK_BLUE1), 380)
        st.caption("Critical risk rate (%)")

    with st.expander("List of employees at critical risk"):
        people = query("""
            SELECT full_name, department_name, seniority_level,
                   avg_hours, max_hours, leave_days
            FROM analytics.vw_employee_year
            WHERE risk_level = 'CRITICAL'
            ORDER BY avg_hours DESC
        """)
        table(people, {
            "full_name": "Name", "department_name": "Department",
            "seniority_level": "Seniority", "avg_hours": "Avg h/week",
            "max_hours": "Peak h", "leave_days": "Leave days"
        })

    most = burnout.sort_values("critical_count", ascending=False).iloc[0]

# ------------------------------------------------------------------ 5. Project overload

section_title("05", "Project overload and role pressure",
              "Role stress score (0 to 10) = projects + 1.5 × Admin/Lead assignments, capped at 10.")

with card("projects"):
    title("Projects, Admin/Lead roles and role stress")
    load = view("vw_kpi_project_load")
    all_staff = load[load["risk_group"] == "All employees"].sort_values(
        "avg_role_stress_score", ascending=False
    )
    c1, c2, c3 = st.columns(3)
    with c1:
        show(bar(all_staff, "department_name", "avg_projects", series_color=BLUE), 320)
        st.caption("Projects per employee")
    with c2:
        show(bar(all_staff, "department_name", "avg_admin_lead_roles", series_color=BLUE), 320)
        st.caption("Admin/Lead roles per employee")
    with c3:
        show(bar(all_staff, "department_name", "avg_role_stress_score", series_color=BLUE), 320)
        st.caption("Role stress score")

    table(all_staff, {
        "department_name": "Department", "avg_projects": "Projects",
        "avg_admin_lead_roles": "Admin/Lead",
        "avg_role_stress_score": "Role stress",
        "juggling_pct": "% with 4+ projects and an Admin/Lead role"
    })

    row = all_staff[all_staff["department_name"] == critical_dept].iloc[0]
    others = all_staff[all_staff["department_name"] != critical_dept]

# ------------------------------------------------------------------ 6. Protective factors

section_title("06", "Protective factors",
              "Only employees with the same heavy workload (average > 48 h or peak > 58 h): "
              "what separates those at critical risk from the others?")

with card("protective"):
    title("Critical burnout risk rate at equal workload")
    protective = view("vw_kpi_protective_factors")
    scopes = ["All company", critical_dept]
    scope = st.radio("Scope", scopes, horizontal=True, key="protective_scope")

    data = protective[protective["department_name"] == scope].sort_values(["sort_order", "level"])
    data = data.assign(group=data["level"].str.split(" ").str[0])

    fig = px.bar(
        data, x="factor", y="critical_rate_pct", color="group",
        barmode="group", text="critical_rate_pct",
        category_orders={"group": ["Low", "High"]},
        color_discrete_map={"Low": SKY, "High": BLUE}
    )
    fig.update_traces(texttemplate="%{text:.1f}%")
    fig.update_yaxes(title=None)
    show(fig, 380, legend=True)

    table(data, {
        "factor": "Factor", "level": "Level", "employees": "Employees",
        "critical_count": "Critical", "critical_rate_pct": "Critical %"
    })

    rates = data.pivot(index="factor", columns="group", values="critical_rate_pct")

# ------------------------------------------------------------------ 7. Domino risk

section_title("07", "Burnout domino risk (contagion)",
              "Index = % of Seniors/Leads who left or are critical × Juniors per Senior/Lead.")

with card("domino"):
    title("Domino risk index by department")
    domino = view("vw_kpi_domino_risk").sort_values("domino_risk_index", ascending=False)
    c1, c2 = st.columns([1, 1.4], gap="large")
    with c1:
        show(bar(domino, "department_name", "domino_risk_index",
                 text_format=".1f", series_color=BLUE), 340)
    with c2:
        table(domino, {
            "department_name": "Department", "seniors": "Seniors",
            "seniors_burnout_or_left": "At risk or left",
            "senior_risk_pct": "Senior risk %", "juniors": "Juniors",
            "juniors_per_senior": "Juniors / senior",
            "domino_risk_index": "Index"
        })

    first = domino.iloc[0]

# ------------------------------------------------------------------ 8. Additional indicators

section_title("08", "Additional indicators",
              "Wellbeing, persistence of overload and the weeks added by incremental loads.")

with card("extra"):
    title("Wellbeing scores and sustained overload")
    c1, c2 = st.columns(2, gap="large")
    with c1:
        wellbeing = view("vw_kpi_department_wellbeing").sort_values("avg_satisfaction")
        fig = px.bar(
            wellbeing, x="department_name",
            y=["avg_satisfaction", "avg_stress", "avg_manager_support"],
            barmode="group", color_discrete_sequence=[BLUE, "#6573E2", "#8EBADB"]
        )
        fig.for_each_trace(
            lambda t: t.update(name=t.name.replace("avg_", "").replace("_", " "))
        )
        fig.update_yaxes(title=None, range=[0, 10])
        show(fig, 360, legend=True)
        st.caption("Survey averages (1 to 10)")
    with c2:
        sustained = view("vw_kpi_sustained_overload").sort_values("overloaded_pct", ascending=False)
        show(bar(sustained, "department_name", "overloaded_pct",
                 text_format=".1f", series_color=BLUE), 360)
        st.caption("% above 48 h in each of the last 4 weeks of 2025")

    hours = view("vw_extra_weekly_hours").sort_values("week_start")
    fig = px.line(hours, x="week_start", y="avg_hours",
                  color="department_name", color_discrete_sequence=PALETTE)
    fig.update_layout(title=None)
    show(fig, 340, legend=True)
    st.caption("Average hours per week, all loaded weeks (incremental batches included)")

# ------------------------------------------------------------------ 9. Data health

section_title("09", "Data health", "Can the figures above be trusted?")

with card("health"):
    title("Pipeline status and quarantine")
    logs = view("vw_data_health_pipeline_status")
    quarantine = (
        view("vw_data_health_quarantine")
        .groupby("source_table", as_index=False)["rejected_rows"].sum()
    )

    total = int(logs["execution_count"].sum()) if not logs.empty else 0
    success = (
        int(logs.loc[logs["status"] == "SUCCESS", "execution_count"].sum())
        if not logs.empty else 0
    )
    success_rate = f"{100 * success / total:.1f}%" if total else "N/A"
    failed = total - success
    quarantined_val = (
        f"{int(quarantine['rejected_rows'].sum()):,}" if not quarantine.empty else "0"
    )

    st.markdown(
        f'<div class="stats" style="margin-top:0">'
        f'{stat_card("people", people_icon, success_rate, "pipeline success rate")}'
        f'{stat_card("hours", hours_icon, str(failed), "failed runs")}'
        f'{stat_card("absence", absence_icon, quarantined_val, "quarantined rows")}'
        f'</div>', unsafe_allow_html=True
    )

    if not quarantine.empty:
        show(bar(quarantine.sort_values("rejected_rows", ascending=False),
                 "source_table", "rejected_rows",
                 text_format=",.0f", series_color=BLUE), 280, left=120)
        st.caption("Quarantined rows by source")