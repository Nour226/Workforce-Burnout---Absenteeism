import streamlit as st
import pandas as pd
import psycopg2
import plotly.express as px
import plotly.graph_objects as go

st.set_page_config(page_title="Workforce Pulse", layout="wide")
DB_CONFIG = dict(st.secrets["postgres"])

@st.cache_data(ttl=60)
def load_view(view_name: str) -> pd.DataFrame:
    """Load a precomputed analytics view from PostgreSQL."""
    with psycopg2.connect(**DB_CONFIG) as conn:
        return pd.read_sql_query(f"SELECT * FROM analytics.{view_name};", conn)

# ---------------- STYLE ----------------
INK, MUTED, PAPER = "#202D49", "#596780", "#F4F6FC"
RULE, GRID, TERRA = "#DCE3F0", "#E4E9F4", "#D95D79"
BLUE, AZURE, SKY, CYAN = "#5266C7", "#69A8D7", "#B8CDF5", "#E9AA62"
INDIGO = "#8874C8"
PALETTE = [BLUE, CYAN, INDIGO, AZURE, SKY, "#83B9B0"]
FONT = "'Instrument Sans', system-ui, sans-serif"
DISPLAY = "'Bricolage Grotesque', 'Instrument Sans', sans-serif"

st.markdown(f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Bricolage+Grotesque:opsz,wght@12..96,500;12..96,700&family=Instrument+Sans:wght@400;500;600&display=swap');
.stApp, .stApp p, .stApp div, .stApp span, .stApp small {{
    font-family:{FONT};
}}
.stApp {{background-color:{PAPER}; background-image:none; color:{INK};}}
header[data-testid="stHeader"] {{display:none!important;}}
[data-testid="stToolbar"], [data-testid="stDecoration"],
[data-testid="stStatusWidget"], [data-testid="stMainMenu"],
#MainMenu, .stDeployButton, [data-testid="stDeployButton"],
footer {{display:none!important; visibility:hidden!important;}}
section[data-testid="stSidebar"],
[data-testid="stSidebarCollapsedControl"],
[data-testid="stExpandSidebarButton"] {{display:none!important;}}
.block-container {{max-width:1250px; padding:2rem 1.5rem 4rem;}}
.stApp .hero {{
    display:grid; grid-template-columns:1.4fr 1fr;
    gap:2rem; align-items:center;
    background:linear-gradient(120deg,#253665,#4358A6 65%,#6579D4);
    border-radius:24px; padding:2.6rem;
    box-shadow:0 12px 28px rgba(51,68,135,.15);
}}
.stApp .hero * {{color:#F8FAFF;}}
.stApp .hero h1 {{
    font-family:{DISPLAY}; font-size:clamp(2rem,4vw,3.1rem);
    line-height:1.12; letter-spacing:-.035em;
    margin:.4rem 0 1rem; padding:0;
}}
.stApp .hero p {{font-size:1rem; line-height:1.6; opacity:.92; margin:0;}}
.hero .eyebrow {{font-size:.75rem; font-weight:700; letter-spacing:.15em; color:#C7D4FF;}}
.hero .metric-panel {{
    background:rgba(255,255,255,.12);
    border:1px solid rgba(255,255,255,.22);
    border-radius:18px; padding:1.5rem;
}}
.hero .metric-value {{font-family:{DISPLAY}; font-size:3.4rem; font-weight:800; line-height:1.1;}}
.hero .metric-label {{font-size:.95rem; font-weight:600; margin:.4rem 0 1rem;}}
.hero .track {{height:12px; border-radius:20px; background:rgba(255,255,255,.22); overflow:hidden;}}
.hero .fill {{height:100%; background:#FFCE91; border-radius:20px;}}
.hero .metric-note {{font-size:.8rem; margin-top:.8rem; color:#DCE5FF; line-height:1.5;}}
.stats {{display:flex; flex-wrap:wrap; gap:1rem; margin:1.4rem 0;}}
.stats .stat {{
    flex:1; min-width:160px; padding:1.3rem 1.4rem;
    border:1px solid rgba(255,255,255,.85);
    border-radius:20px; box-shadow:0 8px 22px rgba(55,65,125,.09);
    display:flex; align-items:center; gap:1rem;
}}
.stats .stat-people, .stats .stat-hours, .stats .stat-overtime {{
    background:linear-gradient(135deg,#F0F5FF 0%,#E8EFFF 50%,#EDE7FF 100%);
}}
.stats .stat-icon {{
    display:flex; align-items:center; justify-content:center;
    width:52px; height:52px; flex-shrink:0;
    border-radius:16px; color:white;
    background:linear-gradient(145deg,#5266C7,#8874C8);
    box-shadow:0 5px 14px rgba(82,102,199,.22);
}}
.stApp .stats b {{
    display:block; font-family:{DISPLAY}; font-size:2.3rem;
    color:#4358A6; letter-spacing:-.03em; line-height:1.2;
}}
.stApp .stats span {{color:{MUTED}; font-size:.9rem;}}
.stApp .section-title {{
    margin:3rem 0 1.1rem; display:flex;
    align-items:center; gap:1rem; scroll-margin-top:90px;
}}
.stApp .section-number {{
    display:flex; align-items:center; justify-content:center;
    flex-shrink:0; width:3.2rem; height:3.2rem;
    border-radius:15px; background:linear-gradient(145deg,#5266C7,#8874C8);
    color:white; font-family:{DISPLAY}; font-size:1.1rem;
    font-weight:700; box-shadow:0 5px 14px rgba(82,102,199,.22);
}}
.stApp .section-title h2 {{
    font-family:{DISPLAY}; font-size:1.8rem;
    letter-spacing:-.025em; margin:0; padding:0;
}}
.stApp .section-title p {{color:{MUTED}; margin:.3rem 0 0;}}
.stApp .chart-title {{font-family:{DISPLAY}; font-size:1.15rem; font-weight:700; color:{INK};}}
[class*="st-key-card_"] {{
    background:#FFFFFF; border:1px solid {RULE}!important;
    border-radius:20px; padding:1.4rem;
    box-shadow:0 4px 16px rgba(42,57,110,.04);
}}
.stApp .big {{font-family:{DISPLAY}; font-size:2.3rem!important; font-weight:800; color:{BLUE}; margin:0;}}
.mini {{display:flex; gap:1rem; border-bottom:1px solid {RULE}; padding-bottom:.8rem;}}
.mini div {{flex:1; font-size:.82rem; color:{MUTED};}}
.stApp .mini b {{display:block; font-family:{DISPLAY}; font-size:1.7rem; color:{BLUE};}}
@media(max-width:750px) {{
    .stApp .hero {{grid-template-columns:1fr; padding:1.5rem; gap:1rem;}}
    .block-container {{padding:2rem .8rem 3rem;}}
}}
</style>
""", unsafe_allow_html=True)

# ---------------- HELPERS ----------------
SECTIONS = {
    "01": ("Who works here", "Headcount by department and seniority."),
    "02": ("How heavy is the work", "Hours, overtime and remote days."),
    "03": ("Who is away, and recorded reasons", "Unplanned absence and how often it repeats."),
    "04": ("How people are doing", "Survey answers on stress and support."),
    "05": ("Can we trust the data", "Pipeline runs and rows rejected by quality rules."),
    "06": ("What changes over time", "Trends, and how stress differs by working hours."),
    "07": ("What goes together", "Workload, stress, satisfaction and absence, employee by employee, 2025.")
}

def section_title(num):
    heading, description = SECTIONS[num]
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

def big(value, note=""):
    st.markdown(f'<p class="big">{value}</p><small>{note}</small>', unsafe_allow_html=True)

def fmt(value, decimals=1, suffix=""):
    return "N/A" if pd.isna(value) else f"{value:,.{decimals}f}{suffix}"

def show(fig, height, legend=False, side=5, left=None):
    fig.update_layout(
        height=height, margin=dict(l=left or side, r=max(side, 30), t=20, b=15),
        showlegend=legend, paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family=FONT, color=INK, size=13)
    )
    fig.update_xaxes(automargin=True)
    fig.update_yaxes(automargin=True, gridcolor=GRID)
    st.plotly_chart(fig, use_container_width=True, theme=None, config={"displayModeBar": False})

def donut(df, names, values, center, height=250):
    fig = go.Figure(go.Pie(
        labels=df[names], values=df[values], hole=.62, sort=False,
        textinfo="none", marker=dict(colors=PALETTE),
        hovertemplate="%{label}: %{value:,} (%{percent})<extra></extra>"
    ))
    fig.add_annotation(text=f"<b>{df[values].sum():,.0f}</b><br>{center}", showarrow=False, font_size=15)
    fig.update_layout(legend=dict(orientation="h", y=-.05))
    show(fig, height, legend=True)

def by_dimension(df, dimension):
    return df[df["dimension"] == dimension]

def stat_icon(paths):
    return (
        f'<svg width="26" height="26" viewBox="0 0 24 24" fill="none" '
        f'stroke="currentColor" stroke-width="1.8" stroke-linecap="round" '
        f'stroke-linejoin="round" aria-hidden="true">{paths}</svg>'
    )

def stat_card(style, icon, value, label):
    return (
        f'<div class="stat stat-{style}"><div class="stat-icon">{icon}</div>'
        f'<div><b>{value}</b><span>{label}</span></div></div>'
    )

def link_bar(df, x, y, color, x_title, y_title):
    fig = px.bar(df, x=x, y=y, text=y, color_discrete_sequence=[color])
    fig.update_traces(texttemplate="%{text:.2f}")
    fig.update_layout(xaxis_title=x_title, yaxis_title=y_title)
    show(fig, 320, left=60)

# ---------------- DATA ----------------
total_employees = int(load_view("vw_kpi_total_employees").iloc[0]["total_employees"])
avg_hours = load_view("vw_kpi_avg_weekly_hours").iloc[0]["avg_weekly_hours"]
overload = load_view("vw_kpi_sustained_overload").iloc[0]
workforce = load_view("vw_dashboard_workforce")
overtime = load_view("vw_kpi_avg_overtime")
exceed = load_view("vw_dashboard_exceedance")
remote = load_view("vw_kpi_remote_work")
absence = load_view("vw_kpi_absence_reasons").sort_values("absence_records", ascending=False)
repeat = load_view("vw_kpi_repeat_absences")
repeat_frequency = load_view("vw_dashboard_repeat_absences")
stress_stats = load_view("vw_dashboard_stress_stats").iloc[0]
stress_bubbles = load_view("vw_dashboard_stress_bubbles")
wellbeing_scores = load_view("vw_kpi_department_wellbeing_scores")
pipeline = load_view("vw_dashboard_pipeline").iloc[0]
quarantine = load_view("vw_dashboard_quarantine")
runs = load_view("vw_data_health_pipeline_status")
weekly = load_view("vw_extra_weekly_hours").sort_values("week_start")
monthly = load_view("vw_extra_monthly_absence").sort_values("month")
scores = load_view("vw_extra_stress_scores").sort_values("stress_score")
bands = load_view("vw_extra_workload_stress").sort_values("hours_band")
high_stress = load_view("vw_dashboard_high_stress").iloc[0]
workload_groups = load_view("vw_dashboard_workload_groups").sort_values("sort_order")
stress_groups = load_view("vw_dashboard_stress_groups").sort_values("sort_order")
department_risks = load_view("vw_dashboard_department_risks").sort_values("low_satisfaction_percentage")
avg_overtime = by_dimension(overtime, "overall").iloc[0]["avg_overtime_hours"]

# ---------------- HERO + KEY FIGURES ----------------
pct = overload["sustained_overload_percentage"]
count = int(overload["employees_with_sustained_overload"])
complete = int(overload["employees_with_complete_data"])
pct_label = fmt(pct, 1, "%")
fill_width = 0 if pd.isna(pct) else max(0, min(100, float(pct)))
st.markdown(
    f'<div class="hero"><div><div class="eyebrow">WORKFORCE PULSE</div>'
    f'<h1>Sustained workload overload</h1>'
    f'<p>Employees who worked at least 5 hours above their contracted hours '
    f'in each of the last four weeks.</p></div>'
    f'<div class="metric-panel"><div class="metric-value">{pct_label}</div>'
    f'<div class="metric-label">of employees with complete data</div>'
    f'<div class="track"><div class="fill" style="width:{fill_width}%"></div></div>'
    f'<div class="metric-note">{count:,} out of {complete:,} employees met the overload threshold.</div>'
    f'</div></div>', unsafe_allow_html=True
)
people_icon = stat_icon(
    '<path d="M16 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2"/>'
    '<circle cx="10" cy="7" r="4"/><path d="M20 21v-2a4 4 0 0 0-3-3.87M16 3.13a4 4 0 0 1 0 7.75"/>'
)
hours_icon = stat_icon('<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>')
overtime_icon = stat_icon('<path d="M13 2 4 14h7l-1 8 10-13h-7l1-7z"/>')
stats_html = (
    stat_card("people", people_icon, f"{total_employees:,}", "active employees")
    + stat_card("hours", hours_icon, fmt(avg_hours, 1, " h"), "average working week")
    + stat_card("overtime", overtime_icon, fmt(avg_overtime, 2, " h"), "average weekly overtime")
)
st.markdown(f'<div class="stats">{stats_html}</div>', unsafe_allow_html=True)

# ---------------- 01: WORKFORCE ----------------
section_title("01")
with card("profile"):
    title("Workforce Distribution", "profile")
    c1, c2 = st.columns(2, gap="large")
    with c1:
        st.caption("Employees by Department")
        dept = by_dimension(workforce, "department").sort_values("employee_count")
        fig = px.bar(
            dept, x="employee_count", y="category", orientation="h",
            color="employee_count", color_continuous_scale=[SKY, BLUE]
        )
        fig.update_traces(
            texttemplate="%{x:,.0f} (%{customdata[0]:.1f}%)",
            textposition="outside", cliponaxis=False, customdata=dept[["percentage"]].values,
            hovertemplate="%{y}: %{x:,.0f} employees (%{customdata[0]:.1f}%)<extra></extra>"
        )
        fig.update_layout(coloraxis_showscale=False, xaxis_title=None, yaxis_title=None)
        show(fig, 300, left=150)
    with c2:
        st.caption("Employees by Seniority")
        donut(by_dimension(workforce, "seniority"), "category", "employee_count", "Total", 300)

# ---------------- 02: WORKLOAD ----------------
section_title("02")
with card("workload"):
    title("Workload & Overtime", "workload")
    c1, c2 = st.columns(2, gap="large")
    with c1:
        big(fmt(avg_overtime, 2, " h"), "Average weekly overtime")
        d = by_dimension(overtime, "department").sort_values("avg_overtime_hours")
        fig = px.bar(d, x="avg_overtime_hours", y="category", orientation="h",
                     color_discrete_sequence=[BLUE])
        fig.update_traces(texttemplate="%{x:.2f} h", textposition="outside", cliponaxis=False)
        fig.update_layout(xaxis_title=None, yaxis_title=None)
        show(fig, 300, left=150)
    with c2:
        rate = by_dimension(exceed, "overall").iloc[0]["exceedance_percentage"]
        big(fmt(rate, 1, "%"), "Employee-weeks at least 5 h above contract")
        d = by_dimension(exceed, "department").sort_values("exceedance_percentage")
        fig = go.Figure()
        fig.add_bar(name="≥ 5h above contract", x=d["exceedance_percentage"].astype(float),
                    y=d["category"], orientation="h", marker_color=BLUE,
                    texttemplate="%{x:.1f}%", textposition="inside", textfont=dict(color="#fff"))
        fig.add_bar(name="Below threshold", x=d["below_threshold_percentage"],
            y=d["category"], orientation="h", marker_color="#DDE6FA",
            texttemplate="", hoverinfo="skip")
        fig.update_layout(barmode="stack", xaxis_visible=False,
                          legend=dict(orientation="h", y=-.05, traceorder="normal"))
        show(fig, 320, legend=True, left=150)
with card("remote"):
    title("Remote Work Intensity")
    avg_remote = by_dimension(remote, "overall").iloc[0]["avg_remote_days"]
    big(fmt(avg_remote, 1, " days"), "Average remote-work days per employee, per week")
    d = by_dimension(remote, "department").sort_values("avg_remote_days")
    fig = px.bar(d, x="avg_remote_days", y="category", orientation="h",
                 color_discrete_sequence=[INDIGO])
    fig.update_traces(texttemplate="%{x:.2f}", textposition="outside", cliponaxis=False)
    fig.update_layout(xaxis_title=None, yaxis_title=None)
    show(fig, 280, left=150)

# ---------------- 03: ABSENCE ----------------
section_title("03")
with card("absence"):
    title("Unplanned Absence Reasons", "absence")
    fig = px.bar(absence.iloc[::-1], x="absence_records", y="absence_reason",
                 orientation="h", color_discrete_sequence=[BLUE])
    fig.update_traces(texttemplate="%{x:,}", textposition="outside", cliponaxis=False)
    fig.update_layout(xaxis_title=None, yaxis_title=None)
    show(fig, 300, left=170)
with card("repeat"):
    title("Repeat Unplanned Absences")
    row = by_dimension(repeat, "overall").iloc[0]
    st.markdown(
        f'<div class="mini"><div><b>{fmt(row["repeat_absence_rate"], 1, "%")}</b>Repeat Rate</div>'
        f'<div><b>{int(row["repeat_employees"]):,}</b>Employees</div>'
        f'<div><b>{int(row["employees_3plus"]):,}</b>With 3+ Events</div></div>',
        unsafe_allow_html=True
    )
    d = repeat_frequency.sort_values("sort_order")
    fig = px.bar(d, x="employee_count", y="category", orientation="h",
                 color="employee_count", color_continuous_scale=[SKY, CYAN])
    fig.update_traces(
        texttemplate="%{x:,.0f} (%{customdata[0]:.1f}%)", textposition="outside",
        cliponaxis=False, customdata=d[["percentage"]].values,
        hovertemplate="%{y}: %{x:,.0f} employees (%{customdata[0]:.1f}%)<extra></extra>"
    )
    fig.update_layout(coloraxis_showscale=False, xaxis_title=None, yaxis_title=None)
    show(fig, max(190, len(d) * 44), left=120)

# ---------------- 04: WELLBEING ----------------
section_title("04")
with card("stress"):
    title("Stress vs Manager Support", "wellbeing")
    fig = go.Figure(go.Scatter(
        x=stress_bubbles["manager_support_score"], y=stress_bubbles["stress_score"],
        mode="markers+text", text=stress_bubbles["employees"],
        textfont=dict(size=12, color=INK),
        marker=dict(size=stress_bubbles["employees"], sizemode="area",
                    sizeref=max(stress_bubbles["employees"].max(), 1) / 40 ** 2,
                    sizemin=18, color=AZURE, opacity=.55),
        hovertemplate="Support %{x}, stress %{y}: %{text} employees<extra></extra>"
    ))
    slope = stress_stats["regression_slope"]
    intercept = stress_stats["regression_intercept"]
    if pd.notna(slope) and pd.notna(intercept):
        ends = [float(stress_stats["min_support"]), float(stress_stats["max_support"])]
        fig.add_scatter(x=ends, y=[float(intercept) + float(slope) * v for v in ends],
                        mode="lines", line=dict(color=BLUE, width=3), hoverinfo="skip")
    fig.update_xaxes(title="Manager Support Score", range=[.3, 10.7], dtick=1)
    fig.update_yaxes(title="Stress Score", range=[.3, 10.7], dtick=1)
    show(fig, 620, left=70)
    st.caption("Correlation")
    corr = stress_stats["correlation"]
    big(fmt(corr, 2))
    if pd.isna(corr):
        st.caption("Correlation unavailable.")
    elif abs(corr) < .1:
        st.caption("Almost no linear relationship between manager support and stress.")
    else:
        direction = "lower" if corr < 0 else "higher"
        st.caption(f"Higher manager support is associated with {direction} stress.")
    st.caption(f'{int(stress_stats["surveyed_employees"]):,} surveyed. Average stress '
               f'{fmt(stress_stats["avg_stress"], 2)}/10. Employee surveys, 2025-Q4. Association, not causation.')
with card("matrix"):
    title("Department Wellbeing Matrix")
    columns = ["stress_score", "satisfaction_score", "manager_support_score",
               "weekly_hours_score", "overtime_score", "absence_score"]
    labels = ["Stress ↓", "Satisfaction ↑", "Manager Support ↑",
              "Weekly Hours ↓", "Overtime ↓", "Absences ↓"]
    fig = go.Figure(go.Heatmap(
        z=wellbeing_scores[columns].astype(float).values,
        x=labels, y=wellbeing_scores["department_name"],
        zmin=-2, zmax=2, colorscale=[[0, TERRA], [.5, PAPER], [1, BLUE]],
        xgap=2, ygap=3, colorbar=dict(title="Relative<br>score", thickness=12),
        hovertemplate="%{y}, %{x}: %{z:.2f}<extra></extra>"
    ))
    fig.update_layout(xaxis=dict(side="top", title=None), yaxis_title=None)
    show(fig, 340, left=150)
    st.caption("Standardized across departments, not an absolute burnout score. "
               "Covers employees in the Q4 2025 workload population only.")

# ---------------- 05: DATA HEALTH ----------------
section_title("05")
with card("health"):
    title("Data Health", "health")
    st.markdown(
        f'<div class="mini"><div><b>{fmt(pipeline["success_rate"], 1, "%")}</b>Pipeline Success Rate</div>'
        f'<div><b>{int(pipeline["failed_runs"]):,}</b>Failed Runs</div>'
        f'<div><b>{int(quarantine["rejected_rows"].sum()):,}</b>Quarantined Rows</div></div>',
        unsafe_allow_html=True
    )
    if not quarantine.empty:
        st.caption("Quarantined rows by source")
        d = quarantine.sort_values("rejected_rows")
        fig = px.bar(d, x="rejected_rows", y="source_table", orientation="h",
                     color_discrete_sequence=[BLUE])
        fig.update_traces(texttemplate="%{x:,}", textposition="outside", cliponaxis=False)
        fig.update_layout(xaxis_title=None, yaxis_title=None)
        show(fig, 280, side=60, left=180)
    if pipeline["total_runs"]:
        st.caption("Pipeline runs by status")
        donut(runs, "status", "execution_count", "Runs")
    st.caption("All logged runs, including reruns. Quarantine covers only rows "
               "checked in KNIME (batch 1).")

# ---------------- 06: TRENDS ----------------
section_title("06")
with card("trend_hours"):
    title("Average weekly working hours over time")
    fig = px.line(weekly, x="week_start", y="avg_hours", color_discrete_sequence=[BLUE])
    fig.update_layout(xaxis_title=None, yaxis_title="Hours")
    show(fig, 300, left=60)
with card("trend_absence"):
    title("Planned vs unplanned absence by month")
    fig = px.bar(monthly, x="month", y="days", color="absence_type",
                 color_discrete_map={"Planned": SKY, "Unplanned": INDIGO})
    fig.update_layout(xaxis_title=None, yaxis_title="Absence days",
                      legend=dict(orientation="h", y=1.1, title=None))
    show(fig, 320, legend=True, left=60)
    st.caption("The first and last months may be incomplete.")
with card("stress_level"):
    c1, c2 = st.columns(2, gap="large")
    with c1:
        title("High-stress prevalence")
        big(fmt(high_stress["high_stress_percentage"], 1, "%"),
            "Q4 2025 respondents with stress of 7 or more")
        fig = px.bar(scores, x="stress_score", y="responses", color_discrete_sequence=[BLUE])
        fig.update_layout(xaxis_title="Stress score", yaxis_title=None, xaxis_dtick=1)
        show(fig, 280)
    with c2:
        title("Workload vs stress")
        fig = px.bar(bands, x="hours_band", y="avg_stress", text="avg_stress",
                     hover_data=["employees"], color_discrete_sequence=[BLUE])
        fig.update_traces(texttemplate="%{text:.2f}")
        fig.update_layout(xaxis_title=None, yaxis_title="Average stress", yaxis_range=[0, 10])
        show(fig, 360, left=60)
        st.caption("Average Q4 2025 stress by average weekly hours. Association, not causation.")

# ---------------- 07: RELATIONSHIPS ----------------
section_title("07")
with card("link_load"):
    title("How often people are overloaded (share of weeks 5 h or more above contract)")
    c1, c2 = st.columns(2, gap="large")
    with c1:
        st.caption("Average stress")
        link_bar(workload_groups, "workload_group", "avg_stress", BLUE, "Overloaded", None)
    with c2:
        st.caption("Unplanned absences per employee")
        link_bar(workload_groups, "workload_group", "avg_unplanned_absences", INDIGO, "Overloaded", None)
with card("link_stress"):
    title("Unplanned absences by stress level")
    link_bar(stress_groups, "stress_group", "avg_unplanned_absences", BLUE,
             "Average stress score", "Absences per employee")
with card("link_department"):
    title("Low satisfaction and low manager support by department")
    fig = go.Figure()
    fig.add_bar(name="Low satisfaction", x=department_risks["low_satisfaction_percentage"],
                y=department_risks["department_name"], orientation="h", marker_color=BLUE)
    fig.add_bar(name="Low manager support", x=department_risks["low_support_percentage"],
                y=department_risks["department_name"], orientation="h", marker_color=INDIGO)
    fig.update_layout(barmode="group", xaxis_title="% of employees with a yearly average of 4 or less",
                      yaxis_title=None, legend=dict(orientation="h", y=1.1, title=None))
    show(fig, 380, legend=True, left=170)
    st.caption("Synthetic data. These are associations, not proof of cause.")