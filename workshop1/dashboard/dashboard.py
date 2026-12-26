"""
Workforce Burnout And Absenteeism Portal
Streamlit + Plotly decision-support dashboard

DATA SOURCE: PostgreSQL only. Every KPI and chart is produced by a SQL query stored in
sql/scripts.sql (queries R1-R8) and executed through db.py each time the page runs.
"""

import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from db import run_script, get_sql, check_connection

# -----------------------------------------------------------------------------
# Page config
# -----------------------------------------------------------------------------
st.set_page_config(
    page_title="Workforce Burnout And Absenteeism",
    page_icon="🏢",
    layout="wide",
    initial_sidebar_state="expanded",
)

# -----------------------------------------------------------------------------
# Palette: one blue family for charts and accents.
# Red / amber are reserved ONLY for risk status (critical / warning).
# -----------------------------------------------------------------------------
INK = "#0E2747"        # deep navy (text, headings)
MUTED = "#52657F"      # secondary text
PAPER = "#F5F9FE"      # page background
SAND = "#E9F1FB"       # sidebar / soft panels
CARD = "#FFFFFF"       # card surface
RULE = "#D5E2F2"       # hairlines
GRID = "#E3ECF7"       # chart grid
BLUE = "#1F5FA8"       # primary accent
BLUE_DEEP = "#12407A"  # strong accent
AZURE = "#3B82D6"      # mid blue
SKY = "#9CC3F0"        # soft blue
AMBER = "#C98208"      # status: warning only
TERRA = "#B9432D"      # status: critical only

BLUE_SCALE = [SKY, AZURE, BLUE_DEEP]
BLUE_SEQ = [BLUE, AZURE, INK, SKY, "#2A9DB8", "#5B7DB1", "#A9C6E8"]

# High-contrast categorical palettes for the absence-pattern charts.
DAY_COLORS = {
    "Mon": BLUE,
    "Tue": "#5B7DB1",
    "Wed": "#2A9DB8",
    "Thu": AZURE,
    "Fri": BLUE_DEEP,
}
ABSENCE_REASON_COLORS = {
    "Back pain / musculoskeletal": BLUE,
    "Stress / fatigue": AZURE,
    "Unjustified absence": BLUE_DEEP,
    "Illness (flu, cold)": "#2A9DB8",
}

# One font family for the entire app (CSS, cards, and Plotly charts)
FONT = "'Inter', system-ui, -apple-system, 'Segoe UI', sans-serif"

st.markdown(
    f"""
<style>
  @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&family=DM+Sans:wght@400;500;600;700&display=swap');

  html {{ color-scheme: light; }}

  /* ---------- One font everywhere (icons are left alone) ---------- */
  html, body, .stApp, .stApp p, .stApp li, .stApp span, .stApp div, .stApp label,
  .stApp button, .stApp input, .stApp textarea, .stApp select,
  .stApp h1, .stApp h2, .stApp h3, .stApp h4, .stApp h5, .stApp h6,
  .stApp td, .stApp th, .stApp small, .stApp dt, .stApp dd,
  [data-testid="stMarkdownContainer"] *, [data-testid="stCaptionContainer"] *,
  [data-baseweb="select"] *, [data-baseweb="popover"] *, [data-baseweb="input"] * {{
      font-family: {FONT};
  }}
  [data-testid="stIconMaterial"], .material-icons, .material-symbols-rounded {{
      font-family: 'Material Symbols Rounded', 'Material Icons' !important;
  }}

  .stApp {{ background: {PAPER}; color: {INK}; }}
  #MainMenu, footer, header[data-testid="stHeader"] {{ visibility: hidden; height: 0; }}
  .block-container {{ padding-top: 2.2rem; padding-bottom: 3rem; max-width: 1280px; }}

  /* ---------- Sidebar ---------- */
  section[data-testid="stSidebar"] {{
      background: {SAND};
      border-right: 1px solid {RULE};
  }}
  section[data-testid="stSidebar"] .block-container {{ padding-top: 2rem; }}
  .brand {{
      font-size: 1.4rem; font-weight: 700; line-height: 1.2; color: {INK};
  }}
  .brand small {{
      display: block; font-size: 0.72rem; font-weight: 600;
      letter-spacing: 0.12em; text-transform: uppercase;
      color: {BLUE}; margin-bottom: 0.35rem;
  }}

  /* Sidebar widgets: light blue look regardless of Streamlit theme */
  [data-baseweb="tag"], [data-testid="stMultiSelectTag"] {{
      background-color: {BLUE} !important; color: #fff !important; border-radius: 6px !important;
  }}
  [data-baseweb="tag"] * {{ color: #fff !important; fill: #fff !important; }}
  div[data-baseweb="select"] > div,
  div[data-baseweb="input"],
  div[data-baseweb="base-input"] {{
      background-color: {CARD} !important; color: {INK} !important;
      border: 1px solid {RULE} !important; border-radius: 10px !important;
  }}
  div[data-baseweb="input"] input, div[data-baseweb="base-input"] input {{
      color: {INK} !important; -webkit-text-fill-color: {INK} !important; background: transparent !important;
  }}
  div[data-baseweb="select"] svg, div[data-baseweb="input"] svg {{ color: {MUTED} !important; fill: {MUTED} !important; }}
  [data-baseweb="tag"] svg {{ color: #fff !important; fill: #fff !important; }}
  [data-testid="stWidgetLabel"] p, [data-testid="stWidgetLabel"] label {{
      color: {INK} !important; font-weight: 600 !important; opacity: 1 !important;
  }}

  /* ---------- Sidebar refresh button (blue, matches the app) ---------- */
  section[data-testid="stSidebar"] [data-testid="stButton"] > button,
  section[data-testid="stSidebar"] .stButton > button {{
      width: 100%;
      background: linear-gradient(135deg, {AZURE} 0%, {BLUE} 55%, {BLUE_DEEP} 100%) !important;
      color: #fff !important;
      border: none !important;
      border-radius: 12px !important;
      padding: 0.7rem 1rem !important;
      font-weight: 600 !important;
      letter-spacing: 0.01em;
      box-shadow: 0 4px 14px rgba(31, 95, 168, 0.28);
      transition: transform .15s ease, box-shadow .15s ease, filter .15s ease;
  }}
  section[data-testid="stSidebar"] [data-testid="stButton"] > button *,
  section[data-testid="stSidebar"] .stButton > button * {{
      color: #fff !important; fill: #fff !important;
  }}
  section[data-testid="stSidebar"] [data-testid="stButton"] > button:hover,
  section[data-testid="stSidebar"] .stButton > button:hover {{
      transform: translateY(-2px);
      box-shadow: 0 8px 20px rgba(31, 95, 168, 0.38);
      filter: brightness(1.06);
  }}
  section[data-testid="stSidebar"] [data-testid="stButton"] > button:active,
  section[data-testid="stSidebar"] .stButton > button:active {{
      transform: translateY(0); box-shadow: 0 2px 8px rgba(31, 95, 168, 0.3);
  }}
  section[data-testid="stSidebar"] [data-testid="stButton"] > button:focus-visible,
  section[data-testid="stSidebar"] .stButton > button:focus-visible {{
      outline: 3px solid {SKY} !important; outline-offset: 2px;
  }}

  /* ---------- Header ---------- */
  .eyebrow {{
      font-size: 0.75rem; font-weight: 600; letter-spacing: 0.14em;
      text-transform: uppercase; color: {BLUE}; margin-bottom: 0.5rem;
  }}
  .main-header {{
      font-size: 2.8rem; font-weight: 800; line-height: 1.1;
      color: {INK}; margin: 0 0 0.6rem 0; letter-spacing: -0.02em;
  }}
  .sub-header {{
      font-size: 1.05rem; line-height: 1.65; color: {MUTED};
      max-width: 720px; margin-bottom: 1.8rem;
  }}

  /* ---------- KPI strip ---------- */
  .kpi {{
      position: relative;
      overflow: hidden;
      box-sizing: border-box;
      height: 214px;
      background: {CARD};
      border: 1px solid {RULE};
      border-radius: 18px;
      padding: 1.1rem 1.2rem 1.15rem 1.2rem;
      box-shadow: 0 1px 2px rgba(14, 39, 71, 0.04), 0 6px 18px rgba(31, 95, 168, 0.06);
      transition: transform .18s ease, box-shadow .18s ease;
  }}
  .kpi:hover {{
      transform: translateY(-3px);
      box-shadow: 0 2px 4px rgba(14, 39, 71, 0.05), 0 12px 26px rgba(31, 95, 168, 0.12);
  }}
  .kpi-icon {{
      width: 2.5rem; height: 2.5rem; border-radius: 12px;
      display: flex; align-items: center; justify-content: center;
      background: {SAND}; color: {BLUE}; margin-bottom: 0.9rem;
  }}
  .kpi-icon svg {{
      width: 1.3rem; height: 1.3rem; fill: none; stroke: currentColor;
      stroke-width: 1.8; stroke-linecap: round; stroke-linejoin: round;
  }}
  .kpi-label {{
      font-size: 0.82rem; font-weight: 600; color: {MUTED};
  }}
  .kpi-value {{
      font-size: 2.25rem; font-weight: 800; line-height: 1.1; color: {INK};
      margin: 0.15rem 0 0.2rem 0; letter-spacing: -0.03em;
  }}
  .kpi-hint {{ font-size: 0.8rem; color: {MUTED}; }}

  /* critical card: warm tint so it stands apart from the blue ones */
  .kpi.alert {{
      background: linear-gradient(160deg, #FFF6F3 0%, #FDE9E3 100%);
      border-color: #F2CABF;
  }}
  .kpi.alert .kpi-icon {{ background: #FAD9D0; color: {TERRA}; }}
  .kpi.alert .kpi-value {{ color: {TERRA}; }}

  /* ---------- Section titles (neutral navy, numbered pill) ---------- */
  .section-title {{
      display: flex; align-items: center; gap: 0.8rem;
      font-size: 2rem; font-weight: 800; line-height: 1.15;
      letter-spacing: -0.02em; color: {INK};
      margin: 2.6rem 0 0.6rem 0;
      padding-top: 1.4rem; border-top: 1px solid {RULE};
  }}
  .section-num {{
      display: inline-flex; align-items: center; justify-content: center;
      min-width: 2.4rem; height: 2.4rem; padding: 0 0.6rem;
      border-radius: 999px; background: {INK}; color: #fff;
      font-size: 0.95rem; font-weight: 600; letter-spacing: 0;
  }}
  .stApp h2, .stApp h3 {{ color: {INK} !important; font-weight: 700 !important; letter-spacing: -0.01em; }}
  .section-intro {{ color: {MUTED}; font-size: 0.97rem; line-height: 1.6; margin: -0.2rem 0 1.2rem 0; max-width: 760px; }}
  .chart-title {{
      font-size: 0.78rem; font-weight: 600; letter-spacing: 0.08em;
      text-transform: uppercase; color: {MUTED}; margin: 0.6rem 0 0.2rem 0;
  }}

  /* ---------- Key finding ---------- */
  .finding {{
      background: {CARD};
      border: 1px solid {RULE};
      border-radius: 12px;
      padding: 1.2rem 1.4rem;
      margin: 1.4rem 0 0.4rem 0;
  }}
  .finding .tag {{
      font-size: 0.72rem; font-weight: 700; letter-spacing: 0.12em;
      text-transform: uppercase; color: {BLUE};
  }}
  .finding h4 {{
      font-size: 1.2rem; font-weight: 600; line-height: 1.3;
      margin: 0.3rem 0 0.4rem 0; color: {INK};
  }}
  .finding p {{ margin: 0; font-size: 0.97rem; line-height: 1.65; color: {MUTED}; }}

  /* ---------- Recommendation cards ---------- */
  /* Recommendations: one clean table-style panel instead of four boxes */
  .rec-table, .rec-table * {{ font-family: 'DM Sans', {FONT} !important; }}
  .rec-table {{
      background: {CARD};
      border: 1px solid {RULE};
      border-radius: 16px;
      overflow: hidden;
  }}
  .rec-grid {{
      display: grid;
      grid-template-columns: 3.2rem 1.15fr 1.2fr 1.3fr 1.1fr;
      column-gap: 1.6rem;
      align-items: start;
      padding: 1.25rem 1.6rem;
  }}
  .rec-header {{
      background: {SAND};
      padding-top: 0.75rem; padding-bottom: 0.75rem;
      font-size: 0.78rem; font-weight: 600; letter-spacing: 0.06em;
      text-transform: uppercase; color: {MUTED};
      align-items: center;
  }}
  .rec-item {{ border-top: 1px solid {RULE}; }}
  .rec-table .rec-no {{
      font-family: {FONT} !important;
      font-size: 1.5rem; font-weight: 800; line-height: 1;
      color: {INK}; letter-spacing: -0.02em;
      font-variant-numeric: tabular-nums;
  }}
  .rec-title {{
      font-size: 1.02rem; font-weight: 700; line-height: 1.3; color: {INK};
  }}
  .rec-cell {{ font-size: 0.9rem; line-height: 1.55; color: #33465F; }}
  .rec-cell.benefit {{ color: {BLUE_DEEP}; font-weight: 600; }}
  .rec-cell::before {{
      content: attr(data-label); display: none;
      font-size: 0.74rem; font-weight: 600; letter-spacing: 0.06em;
      text-transform: uppercase; color: {MUTED}; margin-bottom: 0.2rem;
  }}
  @media (max-width: 900px) {{
      .rec-header {{ display: none; }}
      .rec-grid {{ grid-template-columns: 2.6rem 1fr; row-gap: 0.7rem; }}
      .rec-no {{ grid-row: span 4; }}
      .rec-cell::before {{ display: block; }}
  }}

  /* ---------- Misc ---------- */
  div[data-testid="stDataFrame"] {{ border: 1px solid {RULE}; border-radius: 10px; overflow: hidden; }}
  [data-testid="stCaptionContainer"] {{ color: {MUTED}; }}
  hr {{ border-color: {RULE}; }}
</style>
""",
    unsafe_allow_html=True,
)


# -----------------------------------------------------------------------------
# Helpers
# -----------------------------------------------------------------------------
def style_fig(fig, height=360, legend=False):
    """Apply a consistent, quiet chart theme."""
    fig.update_layout(
        height=height,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family=FONT, color=INK, size=13),
        margin=dict(t=16, b=10, l=10, r=10),
        showlegend=legend,
        legend=dict(
            orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0,
            title=None, font=dict(size=12, family=FONT, color=INK),
        ),
        hoverlabel=dict(bgcolor=INK, font=dict(color="#fff", family=FONT)),
        coloraxis_showscale=False,
    )
    fig.update_xaxes(showgrid=False, linecolor=RULE, tickfont=dict(color=MUTED, family=FONT), title=None)
    fig.update_yaxes(gridcolor=GRID, zeroline=False, tickfont=dict(color=MUTED, family=FONT))
    return fig


KPI_ICONS = {
    "users": '<path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/>'
             '<path d="M22 21v-2a4 4 0 0 0-3-3.87"/><path d="M16 3.13a4 4 0 0 1 0 7.75"/>',
    "calendar": '<rect x="3" y="4" width="18" height="18" rx="2"/><path d="M16 2v4M8 2v4M3 10h18"/>'
                '<path d="M10 14l4 4M14 14l-4 4"/>',
    "clock": '<circle cx="12" cy="12" r="10"/><path d="M12 6v6l4 2"/>',
    "alert": '<path d="M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"/>'
             '<path d="M12 9v4M12 17h.01"/>',
    "file": '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><path d="M14 2v6h6"/>'
            '<path d="M10 13l4 4M14 13l-4 4"/>',
}


def kpi(label, value, hint="", alert=False, icon="users"):
    cls = "kpi alert" if alert else "kpi"
    svg = f'<svg viewBox="0 0 24 24" aria-hidden="true">{KPI_ICONS[icon]}</svg>'
    return (
        f'<div class="{cls}"><div class="kpi-icon">{svg}</div>'
        f'<div class="kpi-label">{label}</div>'
        f'<div class="kpi-value">{value}</div><div class="kpi-hint">{hint}</div></div>'
    )


def section_title(num, text):
    st.markdown(
        f'<div class="section-title"><span class="section-num">{num}</span>{text}</div>',
        unsafe_allow_html=True,
    )


def finding(title, body):
    st.markdown(
        f'<div class="finding"><div class="tag">Key finding</div><h4>{title}</h4><p>{body}</p></div>',
        unsafe_allow_html=True,
    )


def chart_title(text):
    st.markdown(f'<div class="chart-title">{text}</div>', unsafe_allow_html=True)


def rec_table(recs):
    # Built without indentation or blank lines: Markdown would treat them as a code block.
    html = (
        '<div class="rec-table">'
        '<div class="rec-grid rec-header"><div></div><div>Decision</div>'
        "<div>Evidence</div><div>Action</div><div>Expected benefit</div></div>"
    )
    for num, title, ev, act, ben in recs:
        html += (
            '<div class="rec-grid rec-item">'
            f'<div class="rec-no">{num}</div>'
            f'<div class="rec-title">{title}</div>'
            f'<div class="rec-cell" data-label="Evidence">{ev}</div>'
            f'<div class="rec-cell" data-label="Action">{act}</div>'
            f'<div class="rec-cell benefit" data-label="Expected benefit">{ben}</div>'
            "</div>"
        )
    return html + "</div>"


# All analytical chart categories use the same blue-family UI palette.
RISK_COLORS = {"CRITICAL": BLUE_DEEP, "WARNING": "#2A9DB8", "NORMAL": BLUE}

# Status labels come straight from the SQL (R1 / R2); only the display text and colour are chosen here.
STATUS_EN = {"SURCHARGE CRITIQUE": "Critical", "CHARGE ELEVEE": "Elevated", "CHARGE NORMALE": "Normal"}
STATUS_COLORS = {"Critical": BLUE_DEEP, "Elevated": "#2A9DB8", "Normal": BLUE}


def show_sql(*labels):
    """Expander that displays the analytical SQL behind a section."""
    with st.expander("SQL behind this section"):
        for lab in labels:
            st.caption(f"sql/scripts.sql, query {lab}")
            st.code(get_sql(lab), language="sql")


# -----------------------------------------------------------------------------
# Database connection check
# -----------------------------------------------------------------------------
_err = check_connection()
if _err:
    st.error("Cannot connect to PostgreSQL. Check your .env file (see .env.example) and that the database is running.")
    st.code(_err)
    st.stop()

# -----------------------------------------------------------------------------
# Sidebar
# -----------------------------------------------------------------------------
with st.sidebar:
    st.markdown(
        '<div class="brand"><small>People analytics</small>Workforce<br>Health Portal</div>',
        unsafe_allow_html=True,
    )
    st.markdown("<br>", unsafe_allow_html=True)
    st.button("Refresh from database", icon=":material/refresh:", width="stretch")


# -----------------------------------------------------------------------------
# Header
# -----------------------------------------------------------------------------
st.markdown('<div class="eyebrow">Executive briefing</div>', unsafe_allow_html=True)
st.markdown('<div class="main-header">Workforce Burnout And Absenteeism</div>', unsafe_allow_html=True)
st.markdown(
    '<div class="sub-header">How overtime pressure, burnout risk and unplanned absence connect, '
    "and where acting early makes the biggest difference.</div>",
    unsafe_allow_html=True,
)

# -----------------------------------------------------------------------------
# Run the analytical queries (each result is used exactly as PostgreSQL returns it)
# -----------------------------------------------------------------------------
r1 = run_script("R1")   # annual overtime by department
r2 = run_script("R2")   # quarterly overtime by department
r3 = run_script("R3")   # critical burnout count
r4 = run_script("R4")   # critical employees list
r5 = run_script("R5")   # burnout risk by department
r6 = run_script("R6")   # absence summary by department
r7 = run_script("R7")   # unplanned absences by weekday
DAY_EN = {"Lundi": "Mon", "Mardi": "Tue", "Mercredi": "Wed", "Jeudi": "Thu", "Vendredi": "Fri", "Samedi": "Sat", "Dimanche": "Sun"}
r7["day_name"] = r7["day_name"].map(DAY_EN).fillna(r7["day_name"])   # display labels only
r8 = run_script("R8")   # unplanned absences by department and reason

# -----------------------------------------------------------------------------
# KPI cards: values read directly from the query results (no recalculation)
# -----------------------------------------------------------------------------
top_abs = r6.iloc[0]      # R6 is sorted by unplanned rate, highest first
top_ot = r1.iloc[0]       # R1 is ranked by overtime, highest first
top_day = r7.loc[r7["total_unplanned_events"].idxmax()]

cols = st.columns(4, gap="medium")
cards = [
    kpi("Critical burnout risk", f"{int(r3.iloc[0, 0])}", "employees need action now", alert=True, icon="alert"),
    kpi("Highest unplanned absence", f"{top_abs['unplanned_absence_rate_pct']:.1f}%",
        f"{top_abs['department_name']}", icon="calendar"),
    kpi("Highest weekly overtime", f"{top_ot['avg_weekly_overtime_per_emp']:.2f} h",
        f"{top_ot['department_name']}, per employee", icon="clock"),
    kpi("Peak absence day", f"{top_day['day_name']}", f"{int(top_day['total_unplanned_events']):,} unplanned events",
        icon="users"),
]
for c, html in zip(cols, cards):
    c.markdown(html, unsafe_allow_html=True)

st.markdown("<div style='height:1.4rem'></div>", unsafe_allow_html=True)
show_sql("R3", "R1", "R6", "R7")

# -----------------------------------------------------------------------------
# Sections (all on ONE scrolling page)
# -----------------------------------------------------------------------------
tab1, tab2, tab3, tab4, tab5 = (st.container() for _ in range(5))

# ========== SECTION 1 ==========
with tab1:
    section_title("01", "Overview")
    st.subheader("Where absence hurts most")
    st.markdown(
        '<div class="section-intro">Unplanned absence is the clearest signal of operational disruption, '
        "so departments are ranked by its share of total absence days (query R6).</div>",
        unsafe_allow_html=True,
    )

    c1, c2 = st.columns([1.25, 1], gap="large")
    with c1:
        chart_title("Unplanned absence rate by department")
        fig = px.bar(
            r6,
            x="department_name",
            y="unplanned_absence_rate_pct",
            color="unplanned_absence_rate_pct",
            color_continuous_scale=BLUE_SCALE,
            text="unplanned_absence_rate_pct",
        )
        fig.update_traces(texttemplate="%{text:.1f}%", textposition="outside", marker_line_width=0, cliponaxis=False)
        fig.update_yaxes(title=None, ticksuffix="%")
        fig.update_layout(bargap=0.35)
        st.plotly_chart(style_fig(fig, 380), width="stretch")

    with c2:
        chart_title("Department detail")
        st.dataframe(
            r6[["department_name", "total_employees", "total_absence_days", "unplanned_absence_days",
                "unjustified_absence_days", "unplanned_absence_rate_pct"]].rename(
                columns={
                    "department_name": "Department",
                    "total_employees": "Employees",
                    "total_absence_days": "Absence days",
                    "unplanned_absence_days": "Unplanned days",
                    "unjustified_absence_days": "Unjustified days",
                    "unplanned_absence_rate_pct": "Unplanned %",
                }
            ),
            width="stretch",
            hide_index=True,
            height=330,
        )

    if len(r6) >= 2:
        top, second, low = r6.iloc[0], r6.iloc[1], r6.iloc[-1]
        finding(
            f"{top['department_name']} and {second['department_name']} carry the heaviest unplanned-absence load",
            f"{top['department_name']} ({top['unplanned_absence_rate_pct']:.1f}%) and {second['department_name']} "
            f"({second['unplanned_absence_rate_pct']:.1f}%) rank above {low['department_name']} "
            f"({low['unplanned_absence_rate_pct']:.1f}%). These teams account for most of the disruption risk.",
        )
    show_sql("R6")

# ========== SECTION 2 ==========
with tab2:
    section_title("02", "Overtime &amp; workload")
    st.subheader("Overtime pressure")
    st.markdown(
        '<div class="section-intro">Average weekly overtime per employee, ranked by department (query R1) and '
        "tracked by quarter (query R2). Status thresholds come from the SQL: "
        "<b>above 5 h is elevated, above 8.5 h is critical</b>.</div>",
        unsafe_allow_html=True,
    )

    r1d = r1.assign(status=r1["department_status"].map(STATUS_EN))
    r2d = r2.assign(status=r2["department_status"].map(STATUS_EN))

    c1, c2 = st.columns(2, gap="large")
    with c1:
        chart_title("Average weekly overtime per employee (annual)")
        fig = px.bar(
            r1d,
            x="department_name",
            y="avg_weekly_overtime_per_emp",
            color="status",
            color_discrete_map=STATUS_COLORS,
            category_orders={"status": ["Normal", "Elevated", "Critical"]},
            text="avg_weekly_overtime_per_emp",
        )
        fig.update_traces(texttemplate="%{text:.2f} h", textposition="outside", marker_line_width=0, cliponaxis=False)
        fig.add_hline(y=5, line_dash="dot", line_color="#2A9DB8", line_width=1,
                      annotation_text="5 h elevated", annotation_font_color="#2A9DB8", annotation_position="top right")
        fig.add_hline(y=8.5, line_dash="dot", line_color=BLUE_DEEP, line_width=1.5,
                      annotation_text="8.5 h critical", annotation_font_color=BLUE_DEEP, annotation_position="top right")
        fig.update_yaxes(title=None, ticksuffix=" h")
        fig.update_layout(bargap=0.35)
        st.plotly_chart(style_fig(fig, 390, legend=True), width="stretch")

    with c2:
        chart_title("Average weekly overtime per employee, by quarter")
        fig2 = px.line(
            r2d.sort_values("quarter"),
            x="quarter",
            y="avg_weekly_overtime_per_emp",
            color="department_name",
            markers=True,
            color_discrete_sequence=BLUE_SEQ,
        )
        fig2.update_traces(line=dict(width=2.5), marker=dict(size=8))
        fig2.update_yaxes(title=None, ticksuffix=" h")
        st.plotly_chart(style_fig(fig2, 390, legend=True), width="stretch")

    top = r1.iloc[0]
    finding(
        f"{top['department_name']} works under the heaviest sustained overtime",
        f"Employees there average {top['avg_weekly_overtime_per_emp']:.2f} h of overtime a week"
        + (
            f", followed by {r1.iloc[1]['department_name']} at {r1.iloc[1]['avg_weekly_overtime_per_emp']:.2f} h"
            if len(r1) > 1
            else ""
        )
        + ". Staying above the normal threshold week after week is an early indicator of burnout.",
    )
    show_sql("R1", "R2")

# ========== SECTION 3 ==========
with tab3:
    section_title("03", "Burnout risk")
    st.subheader("Who is already in the red zone")
    st.markdown(
        '<div class="section-intro"><b>Critical</b> means average weekly hours above 48, or a peak week above 58, '
        "combined with fewer than 10 days of annual leave taken (queries R3, R4, R5).</div>",
        unsafe_allow_html=True,
    )

    rb = r5.rename(columns={"critical_count": "CRITICAL", "warning_count": "WARNING", "normal_count": "NORMAL"})

    c1, c2 = st.columns([1, 1.2], gap="large")
    with c1:
        chart_title("Risk level by department")
        fig = px.bar(
            rb,
            x="department_name",
            y=["NORMAL", "WARNING", "CRITICAL"],
            barmode="stack",
            color_discrete_map=RISK_COLORS,
        )
        fig.update_traces(marker_line_width=0)
        fig.update_yaxes(title="Employees")
        fig.update_layout(bargap=0.35)
        st.plotly_chart(style_fig(fig, 370, legend=True), width="stretch")

    with c2:
        chart_title(f"{len(r4)} employees in the critical zone")
        st.dataframe(
            r4[["full_name", "department_name", "job_role", "avg_weekly_hours",
                "max_weekly_hours", "total_vacation_days"]].rename(
                columns={
                    "full_name": "Name",
                    "department_name": "Department",
                    "job_role": "Role",
                    "avg_weekly_hours": "Avg hrs/wk",
                    "max_weekly_hours": "Peak hrs",
                    "total_vacation_days": "Leave days",
                }
            ),
            width="stretch",
            hide_index=True,
            height=320,
            column_config={
                "Avg hrs/wk": st.column_config.NumberColumn(format="%.1f"),
                "Peak hrs": st.column_config.NumberColumn(format="%.0f"),
                "Leave days": st.column_config.NumberColumn(format="%.0f"),
            },
        )

    st.subheader("Critical-risk percentage by department")
    st.dataframe(
        rb[["department_name", "total_employees", "CRITICAL", "critical_burnout_rate_pct"]].rename(
            columns={
                "department_name": "Department",
                "total_employees": "Employees",
                "CRITICAL": "Critical employees",
                "critical_burnout_rate_pct": "Critical risk %",
            }
        ),
        width="stretch",
        hide_index=True,
        column_config={
            "Critical risk %": st.column_config.NumberColumn(format="%.2f%%"),
        },
    )

    finding(
        "A small group carries a large risk",
        f"{int(r3.iloc[0, 0])} employees combine extreme hours with too little recovery leave. "
        "Acting early on this group protects their health and keeps their teams running.",
    )
    show_sql("R3", "R4", "R5")

# ========== SECTION 4 ==========
with tab4:
    section_title("04", "Absence patterns")
    st.subheader("When and why people are absent")
    st.markdown(
        '<div class="section-intro">Timing (query R7) and reasons (query R8) behind unplanned absence, '
        "to separate genuine illness from avoidable patterns.</div>",
        unsafe_allow_html=True,
    )

    c1, c2 = st.columns(2, gap="large")

    with c1:
        chart_title("Unplanned absences by weekday")
        fig = px.bar(r7, x="day_name", y="total_unplanned_events", color="day_name",
                     color_discrete_map=DAY_COLORS, text="total_unplanned_events")
        fig.update_traces(textposition="outside", marker_line_width=0, cliponaxis=False)
        fig.update_xaxes(categoryorder="array", categoryarray=r7["day_name"].tolist())
        fig.update_yaxes(title=None)
        fig.update_layout(bargap=0.3)
        st.plotly_chart(style_fig(fig, 350), width="stretch")
        st.caption("Number of unplanned absence events per weekday, from query R7.")

    with c2:
        chart_title("Share of unplanned events by weekday (%)")
        fig = px.bar(r7, x="day_name", y="pct_of_total_unplanned_events", color="day_name",
                     color_discrete_map=DAY_COLORS, text="pct_of_total_unplanned_events")
        fig.update_traces(texttemplate="%{text:.1f}%", textposition="outside", marker_line_width=0, cliponaxis=False)
        fig.update_xaxes(categoryorder="array", categoryarray=r7["day_name"].tolist())
        fig.update_yaxes(title=None, ticksuffix="%")
        fig.update_layout(bargap=0.3)
        st.plotly_chart(style_fig(fig, 350), width="stretch")

    st.subheader("Absence reasons in each department")
    st.markdown(
        '<div class="section-intro">What drives unplanned absence in every department: '
        "lost days by reason, as returned by query R8.</div>",
        unsafe_allow_html=True,
    )
    r81, r82 = st.columns([1, 1], gap="medium")
    with r81:
        chart_title("Unplanned lost days by reason, per department")
        figr = px.bar(
            r8, x="department_name", y="total_lost_days", color="reason", barmode="group",
            color_discrete_map=ABSENCE_REASON_COLORS,
        )
        figr.update_traces(marker_line_width=0)
        figr.update_yaxes(title=None)
        figr.update_layout(bargap=0.25)
        st.plotly_chart(style_fig(figr, 400, legend=True), width="stretch")
    with r82:
        chart_title("Detail by department and reason")
        st.dataframe(
            r8.rename(columns={
                "department_name": "Department",
                "reason": "Reason",
                "total_absence_events": "Events",
                "total_lost_days": "Lost days",
                "avg_duration_per_event_days": "Avg days / event",
            }),
            width="stretch", hide_index=True, height=400,
        )
    show_sql("R7", "R8")

# ========== SECTION 5 ==========
with tab5:
    section_title("05", "Recommendations")
    st.subheader("Decisions to take, and what to expect")
    st.markdown(
        '<div class="section-intro">Four actions, ordered by urgency. Each is tied to evidence '
        "from this dashboard.</div>",
        unsafe_allow_html=True,
    )

    hot_depts = " &amp; ".join(r6["department_name"].head(2).tolist())

    recs = [
        (
            "01",
            f"Rebalance workload in {hot_depts}",
            f"Highest unplanned-absence rates, and {top_ot['department_name']} leads on overtime "
            f"({top_ot['avg_weekly_overtime_per_emp']:.1f} h/week).",
            "Share capacity across teams or bring in contractor support during the busiest quarters.",
            "10–15% fewer unplanned absence days within 6 months.",
        ),
        (
            "02",
            "Protect the critical-risk group now",
            f"{int(r3.iloc[0, 0])} employees show sustained extreme hours and little annual leave.",
            "Schedule recovery leave, coach their managers and audit their workload.",
            "Prevents long-term absences or resignations in the highest-risk group.",
        ),
        (
            "03",
            "Pilot wellbeing programmes where pressure is highest",
            f"{top_day['day_name']} is the peak unplanned-absence day "
            f"({int(top_day['total_unplanned_events']):,} events).",
            "Stress-management workshops, flexible Fridays, and a clearer absence-justification process.",
            "Fewer Monday and Friday spikes and better engagement scores.",
        ),
        (
            "04",
            "Make this a monthly leadership review",
            "Risk builds quietly; a monthly rhythm catches it before it becomes absence.",
            "Refresh the data monthly and review the critical list and department ranking together.",
            "A shift from reactive firefighting to proactive capacity planning.",
        ),
    ]

    st.markdown(rec_table(recs), unsafe_allow_html=True)
