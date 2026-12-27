import streamlit as st
import pandas as pd
import psycopg2
import plotly.express as px
import plotly.graph_objects as go

st.set_page_config(page_title="Workforce Pulse", layout="wide")

DB_CONFIG = dict(st.secrets["postgres"])


@st.cache_data(ttl=60)
def load_view(view_name: str) -> pd.DataFrame:
    """Load a view from the PostgreSQL analytics schema."""
    # view_name is supplied only by the fixed calls below.
    with psycopg2.connect(**DB_CONFIG) as conn:
        return pd.read_sql_query(f"SELECT * FROM analytics.{view_name};", conn)


# ---------------- STYLE ----------------
# Softer palette: the old near-navy ink (#0E2747) and deep blue (#12407A)
# have been replaced with a lighter slate ink and brighter, airier blues.
INK, MUTED, PAPER, SAND = "#24344E", "#64748B", "#F6F9FC", "#EEF3F9"
RULE, GRID, TERRA = "#DCE6F1", "#E6EEF6", "#C05A44"
BLUE, AZURE, SKY, CYAN = "#4A90D9", "#6FA8DC", "#A8C8EC", "#38B2AC"
INDIGO = "#7C8CF0"
PALETTE = [BLUE, CYAN, AZURE, INDIGO, SKY, "#94A3B8"]
FONT = "'Inter', system-ui, -apple-system, 'Segoe UI', sans-serif"

st.markdown(f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');
.stApp, .stApp p, .stApp div, .stApp span, .stApp button, .stApp small {{font-family:{FONT};}}
.stApp {{background:{PAPER}; color:{INK};}}
header[data-testid="stHeader"] {{background:transparent;}}
.block-container {{max-width:1280px; padding:2.2rem 1.4rem 3rem;}}
.eyebrow {{display:block; font-size:.75rem; font-weight:600; letter-spacing:.14em;
    text-transform:uppercase; color:{BLUE}; margin-bottom:.5rem;}}
/* Sidebar removed entirely */
section[data-testid="stSidebar"] {{display:none!important;}}
[data-testid="stSidebarCollapsedControl"] {{display:none!important;}}
[data-testid="stExpandSidebarButton"] {{display:none!important;}}
.main-header {{font-size:2.8rem; font-weight:800; line-height:1.1; letter-spacing:-.02em; margin-bottom:.6rem;}}
.sub-header {{font-size:1.05rem; color:{MUTED}; margin-bottom:1.8rem;}}
.kpi {{box-sizing:border-box; min-height:172px; background:#fff; border:1px solid {RULE}; border-radius:18px;
    padding:1.1rem 1.2rem; box-shadow:0 6px 18px rgba(74,144,217,.06);}}
.kpi span {{display:block; font-size:.82rem; font-weight:600; color:{MUTED};}}
.kpi b {{display:block; font-size:2.25rem; font-weight:800; letter-spacing:-.03em;}}
.kpi.alert {{background:linear-gradient(160deg,#FFF8F5,#FDECE8); border-color:#F2CFC4;}}
.kpi.alert b {{color:{TERRA};}}
.section-title {{display:flex; align-items:center; gap:.8rem; font-size:2rem; font-weight:800;
    margin:2rem 0 .6rem; padding-top:1.4rem; border-top:1px solid {RULE};}}
.section-title span {{display:inline-flex; align-items:center; justify-content:center; width:2.4rem;
    height:2.4rem; border-radius:999px; background:{INK}; color:#fff; font-size:.95rem;}}
.chart-title {{font-size:.78rem; font-weight:600; letter-spacing:.08em; text-transform:uppercase; color:{MUTED};}}
[class*="st-key-card_"] {{background:#fff; border-color:{RULE}; border-radius:16px;}}
.big {{font-size:2rem!important; font-weight:800; margin:0;}}
.mini {{display:flex; gap:.5rem; text-align:center;}}
.mini div {{flex:1; background:{SAND}; border-radius:10px; padding:.6rem; font-size:.75rem;}}
.mini b {{display:block; font-size:1.25rem;}}
</style>
""", unsafe_allow_html=True)


def section_title(num, text):
    st.markdown(f'<div class="section-title"><span>{num}</span>{text}</div>', unsafe_allow_html=True)


def card(key):
    return st.container(border=True, key=f"card_{key}")


def title(text, anchor=None):
    tag = f' id="{anchor}"' if anchor else ""
    st.markdown(f'<div{tag} class="chart-title">{text}</div>', unsafe_allow_html=True)


def big(value, note=""):
    st.markdown(f'<p class="big">{value}</p><small>{note}</small>', unsafe_allow_html=True)


def show(fig, height, legend=False, side=5, left=None):
    fig.update_layout(
        height=height, margin=dict(l=left or side, r=max(side, 30), t=20, b=15), showlegend=legend,
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family=FONT, color=INK, size=13))
    fig.update_xaxes(automargin=True)
    fig.update_yaxes(automargin=True, gridcolor=GRID)
    st.plotly_chart(fig, use_container_width=True, theme=None,
                    config={"displayModeBar": False})


def donut(df, names, values, center, height=250):
    fig = go.Figure(go.Pie(
        labels=df[names], values=df[values], hole=.62, sort=False,
        textinfo="none", marker=dict(colors=PALETTE),
        hovertemplate="%{label}: %{value:,} (%{percent})<extra></extra>"))
    total = df[values].sum()
    share = df[values] / total * 100
    fig.data[0].labels = [f"{n}  {p:.1f}%" for n, p in zip(df[names], share)]
    fig.add_annotation(text=f"<b>{total:,.0f}</b><br>{center}", showarrow=False, font_size=15)
    fig.update_layout(legend=dict(orientation="h", y=-.05))
    show(fig, height, legend=True)


def by_dimension(df, dimension):
    return df[df["dimension"] == dimension]


# ---------------- DATA ----------------
total_employees = int(load_view("vw_kpi_total_employees").iloc[0]["total_employees"])
avg_hours = float(load_view("vw_kpi_avg_weekly_hours").iloc[0]["avg_weekly_hours"])
overload = load_view("vw_kpi_sustained_overload").iloc[0]
workforce = load_view("vw_workforce_distribution")
overtime = load_view("vw_kpi_avg_overtime")
exceed = load_view("vw_kpi_workload_exceedance")
remote = load_view("vw_kpi_remote_work")
absence = load_view("vw_kpi_absence_reasons").sort_values("absence_records", ascending=False)
repeat = load_view("vw_kpi_repeat_absences")
stress = load_view("vw_kpi_stress_support")
wellbeing = load_view("vw_kpi_department_wellbeing")

avg_overtime = float(by_dimension(overtime, "overall").iloc[0]["avg_overtime_hours"])

# ---------------- HEADER + KPI CARDS ----------------
st.markdown('<div class="eyebrow">Executive briefing</div>'
            '<div class="main-header">Workforce Pulse</div>'
            '<div class="sub-header">HR analytics and burnout prevention, built on validated pipeline data.</div>',
            unsafe_allow_html=True)

kpis = [
    ("Total Employees", f"{total_employees:,}"),
    ("Average Weekly Working Hours", f"{avg_hours:.1f} h"),
    ("Sustained Workload Overload",
     "n/a" if pd.isna(overload['sustained_overload_percentage'])
     else f"{float(overload['sustained_overload_percentage']):.1f}%"),
    ("Average Weekly Overtime", f"{avg_overtime:.2f} h"),
]
for col, (label, value) in zip(st.columns(4, gap="medium"), kpis):
    cls = "kpi alert" if label == "Sustained Workload Overload" else "kpi"
    col.markdown(f'<div class="{cls}"><span>{label}</span><b>{value}</b></div>',
                 unsafe_allow_html=True)
st.caption(
    f"Sustained overload: {int(overload['employees_with_sustained_overload']):,} of "
    f"{int(overload['employees_with_complete_data']):,} employees with complete data were at least "
    "5 h above contract in all four recorded weeks.")

# ---------------- ROW 1 ----------------
section_title("01", "Workforce")
with card("profile"):
    title("Workforce Distribution", "profile")
    c1, c2 = st.columns(2, gap="large")
    with c1:
        st.caption("Employees by Department")
        # Redesigned: a sorted horizontal bar chart replaces the treemap.
        # Treemap tiles clipped long department names and made sizes hard
        # to compare; bars are sorted largest-first with count + share.
        dept = by_dimension(workforce, "department").copy()
        dept["employee_count"] = dept["employee_count"].astype(float)
        dept_total = dept["employee_count"].sum()
        dept["share"] = dept["employee_count"] / dept_total * 100 if dept_total else 0
        dept["label"] = dept.apply(
            lambda r: f"{r['employee_count']:,.0f} ({r['share']:.1f}%)", axis=1)
        dept = dept.sort_values("employee_count", ascending=True)  # largest ends up on top
        fig = px.bar(dept, x="employee_count", y="category", orientation="h",
                     color="employee_count",
                     color_continuous_scale=["#B9D2F0", BLUE],
                     text="label")
        fig.update_traces(
            texttemplate="%{text}", textposition="outside", cliponaxis=False,
            hovertemplate="%{y}: %{x:,.0f} employees (%{customdata[0]:.1f}%)<extra></extra>",
            customdata=dept[["share"]].values)
        fig.update_layout(coloraxis_showscale=False, xaxis_title=None, yaxis_title=None,
                          xaxis_range=[0, max(dept["employee_count"].max() * 1.35, .5)])
        show(fig, max(280, len(dept) * 42), left=150)
    with c2:
        st.caption("Employees by Seniority")
        donut(by_dimension(workforce, "seniority"), "category", "employee_count", "Total", 300)

section_title("02", "Workload &amp; overtime")
with card("workload"):
    title("Workload & Overtime", "workload")
    c1, c2 = st.columns(2, gap="large")
    with c1:
        big(f"{avg_overtime:.2f} h", "Average overtime by department")
        d = by_dimension(overtime, "department").sort_values("avg_overtime_hours")
        fig = px.bar(d, x="avg_overtime_hours", y="category", orientation="h",
                     color_discrete_sequence=[BLUE], text="avg_overtime_hours")
        fig.update_traces(texttemplate="%{text:.2f} h", textposition="outside", cliponaxis=False)
        fig.update_layout(xaxis_title=None, yaxis_title=None,
                          xaxis_range=[0, max(d["avg_overtime_hours"].max() * 1.3, .5)])
        show(fig, 300, left=150)
    with c2:
        rate = float(by_dimension(exceed, "overall").iloc[0]["exceedance_percentage"])
        big(f"{rate:.1f}%", "Employee-weeks at least 5 h above contract")
        d = by_dimension(exceed, "department").sort_values("exceedance_percentage")
        fig = go.Figure()
        for name, values, color, text_color in [
            ("≥ 5h above contract", d["exceedance_percentage"].astype(float), BLUE, "#fff"),
            ("Below threshold", 100 - d["exceedance_percentage"].astype(float), "#C7DFF5", INK),
        ]:
            fig.add_bar(name=name, x=values, y=d["category"], orientation="h",
                        marker_color=color, text=values, texttemplate="%{text:.1f}%",
                        textposition="inside", textfont=dict(color=text_color))
        fig.update_layout(barmode="stack", xaxis_visible=False,
                          legend=dict(orientation="h", y=-.05, traceorder="normal"))
        show(fig, 320, legend=True, left=150)

# ---------------- ROW 2 ----------------
with card("remote"):
    title("Remote Work Intensity")
    a, b = st.container(), st.container()
    with a:
        avg_remote = float(by_dimension(remote, "overall").iloc[0]["avg_remote_days"])
        big(f"{avg_remote:.1f} days", "Average remote-work days per employee, per week")
    with b:
        d = by_dimension(remote, "department")
        r = d["avg_remote_days"].astype(float).tolist()
        theta = d["category"].tolist()
        fig = go.Figure(go.Scatterpolar(
            r=r + r[:1], theta=theta + theta[:1], fill="toself",
            fillcolor="rgba(74,144,217,0.18)",
            line=dict(color=BLUE, width=2.5), marker=dict(color=BLUE, size=5),
            hovertemplate="%{theta}: %{r:.2f} days<extra></extra>"))
        fig.update_layout(polar=dict(bgcolor="rgba(0,0,0,0)",
                                     radialaxis=dict(range=[0, max(r + [1]) * 1.2])))
        show(fig, 260, side=60)  # room for department names

section_title("03", "Absence patterns")
with card("absence"):
    title("Unplanned Absence Reasons", "absence")
    donut(absence, "absence_reason", "absence_records", "Records", 260)

with card("repeat"):
    title("Repeat Unplanned Absences")
    row = by_dimension(repeat, "overall").iloc[0]
    st.markdown(
        f'<div class="mini"><div><b>{float(row["repeat_absence_rate"]):.1f}%</b>Repeat Rate</div>'
        f'<div><b>{int(row["repeat_employees"]):,}</b>Employees</div>'
        f'<div><b>{int(row["employees_3plus"]):,}</b>With 3+ Events</div></div>',
        unsafe_allow_html=True)
    # Bar chart (was a treemap) so frequencies are easy to compare.
    d = by_dimension(repeat, "frequency").copy()
    d["employee_count"] = d["employee_count"].astype(float)
    repeat_total = d["employee_count"].sum()
    d["share"] = d["employee_count"] / repeat_total * 100 if repeat_total else 0
    d["label"] = d.apply(lambda r: f"{r['employee_count']:,.0f} ({r['share']:.1f}%)", axis=1)
    d = d.sort_values("employee_count", ascending=True)
    fig = px.bar(d, x="employee_count", y="category", orientation="h",
                 color="employee_count",
                 color_continuous_scale=["#BFE3DF", CYAN],
                 text="label")
    fig.update_traces(
        texttemplate="%{text}", textposition="outside", cliponaxis=False,
        hovertemplate="%{y}: %{x:,.0f} employees (%{customdata[0]:.1f}%)<extra></extra>",
        customdata=d[["share"]].values)
    fig.update_layout(coloraxis_showscale=False, xaxis_title=None, yaxis_title=None,
                      xaxis_range=[0, max(d["employee_count"].max() * 1.35, .5)])
    show(fig, max(190, len(d) * 44), left=120)

# ---------------- ROW 3 ----------------
section_title("04", "Wellbeing")
with card("stress"):
    title("Stress vs Manager Support", "wellbeing")
    corr = stress["manager_support_score"].corr(stress["stress_score"])
    a, b = st.container(), st.container()
    with a:
        counts = (stress.groupby(["manager_support_score", "stress_score"])
                  .size().reset_index(name="employees"))
        fig = go.Figure(go.Scatter(
            x=counts["manager_support_score"], y=counts["stress_score"],
            mode="markers+text", text=counts["employees"],
            textfont=dict(size=12, color=INK),
            marker=dict(size=counts["employees"], sizemode="area",
                        sizeref=counts["employees"].max() / 40 ** 2, sizemin=18,
                        color=AZURE, opacity=.55),
            hovertemplate="Support %{x}, stress %{y}: %{text} employees<extra></extra>"))
        # Trend line fitted on every survey answer, not on the bubbles
        means_x = stress["manager_support_score"].astype(float)
        means_y = stress["stress_score"].astype(float)
        slope = means_x.cov(means_y) / means_x.var()
        ends = [means_x.min(), means_x.max()]
        fig.add_scatter(x=ends, mode="lines", line=dict(color=BLUE, width=3),
                        y=[means_y.mean() + slope * (v - means_x.mean()) for v in ends],
                        hoverinfo="skip")
        fig.update_xaxes(title="Manager Support Score", range=[0.3, 10.7], dtick=1)
        fig.update_yaxes(title="Stress Score", range=[0.3, 10.7], dtick=1)
        show(fig, 620, left=70)
    with b:
        st.caption("Correlation")
        big(f"{corr:.2f}")
        if abs(corr) < 0.1:
            st.caption("Almost no linear relationship between manager support and stress.")
        else:
            direction = "lower" if corr < 0 else "higher"
            st.caption(f"Higher manager support is associated with {direction} stress.")
        st.caption(f"{len(stress):,} surveyed. Average stress "
                   f"{stress['stress_score'].mean():.2f}/10.")
    st.caption("Employee surveys, 2025-Q4. Association, not causation.")

with card("matrix"):
    title("Department Wellbeing Matrix")
    # +1: higher is favorable, -1: lower is favorable
    indicators = {
        "avg_stress": ("Stress ↓", -1),
        "avg_satisfaction": ("Satisfaction ↑", 1),
        "avg_manager_support": ("Manager Support ↑", 1),
        "avg_weekly_hours": ("Weekly Hours ↓", -1),
        "avg_weekly_overtime": ("Overtime ↓", -1),
        "unplanned_absences_per_100_employees": ("Absences ↓", -1),
    }
    z = pd.DataFrame(index=wellbeing["department_name"])
    for column, (label, sign) in indicators.items():
        values = wellbeing[column].astype(float)
        std = values.std(ddof=0)
        score = (values - values.mean()) / std * sign if std > 0 else values * 0
        z[label] = score.values
    fig = px.imshow(z, aspect="auto", zmin=-2, zmax=2,
                    color_continuous_scale=[TERRA, "#F1F5F9", BLUE])
    fig.update_traces(xgap=2, ygap=3,
                      hovertemplate="%{y}, %{x}: %{z:.2f}<extra></extra>")
    fig.update_layout(xaxis=dict(side="top", title=None), yaxis_title=None,
                      coloraxis_colorbar=dict(title="Relative<br>score", thickness=12))
    show(fig, 340, left=150)
    st.caption("Standardized across six departments, not an absolute burnout score. "
               "Covers employees in the Q4 2025 workload population only.")

# ---------------- DATA HEALTH ----------------
quarantine = load_view("vw_data_health_quarantine")
runs = load_view("vw_data_health_pipeline_status")

section_title("05", "Data health")
with card("health"):
    title("Data Health", "health")

    total_runs = int(runs["execution_count"].sum())
    failed = int(runs.loc[runs["status"] == "FAILED", "execution_count"].sum())
    success = int(runs.loc[runs["status"] == "SUCCESS", "execution_count"].sum())
    rejected = int(quarantine["rejected_rows"].sum())
    rate = f"{100 * success / total_runs:.1f}%" if total_runs else "n/a"
    st.markdown(
        f'<div class="mini"><div><b>{rate}</b>Pipeline Success Rate</div>'
        f'<div><b>{failed:,}</b>Failed Runs</div>'
        f'<div><b>{rejected:,}</b>Quarantined Rows</div></div>',
        unsafe_allow_html=True)

    if rejected:
        st.caption("Quarantined rows by source")
        d = quarantine.sort_values("rejected_rows")
        fig = px.bar(d, x="rejected_rows", y="source_table", orientation="h",
                     text="rejected_rows", color_discrete_sequence=[BLUE])
        fig.update_traces(textposition="outside", cliponaxis=False)
        fig.update_layout(xaxis_title=None, yaxis_title=None)
        show(fig, 280, side=60, left=180)

    if total_runs:
        st.caption("Pipeline runs by status")
        donut(runs, "status", "execution_count", "Runs")

    st.caption("All logged runs, including reruns. Quarantine covers only rows "
               "checked in KNIME (batch 1).")


# ---------------- TRENDS AND WORKLOAD LINKS ----------------
weekly = load_view("vw_extra_weekly_hours").sort_values("week_start")
monthly = load_view("vw_extra_monthly_absence").sort_values("month")
scores = load_view("vw_extra_stress_scores").sort_values("stress_score")
bands = load_view("vw_extra_workload_stress").sort_values("hours_band")

section_title("06", "Trends &amp; workload links")

with card("trend_hours"):
    title("Average weekly working hours over time")
    fig = px.line(weekly.astype({"avg_hours": float}), x="week_start", y="avg_hours",
                  color_discrete_sequence=[BLUE])
    fig.update_layout(xaxis_title=None, yaxis_title="Hours")
    show(fig, 300, left=60)

with card("trend_absence"):
    title("Planned vs unplanned absence by month")
    fig = px.bar(monthly.astype({"days": float}), x="month", y="days", color="absence_type",
                 color_discrete_map={"Planned": SKY, "Unplanned": INDIGO})
    fig.update_layout(xaxis_title=None, yaxis_title="Absence days",
                      legend=dict(orientation="h", y=1.1, title=None))
    show(fig, 320, legend=True, left=60)
    st.caption("The first and last months may be incomplete.")

with card("stress_level"):
    c1, c2 = st.columns(2, gap="large")
    with c1:
        title("High-stress prevalence")
        total = scores["responses"].sum()
        high = scores.loc[scores["stress_score"] >= 7, "responses"].sum()
        big(f"{100 * high / total:.1f}%" if total else "n/a",
            "Q4 2025 respondents with stress of 7 or more")
        fig = px.bar(scores, x="stress_score", y="responses", color_discrete_sequence=[BLUE])
        fig.update_layout(xaxis_title="Stress score", yaxis_title=None, xaxis_dtick=1)
        show(fig, 280)
    with c2:
        title("Workload vs stress")
        d = bands.astype({"avg_stress": float})
        fig = px.bar(d, x="hours_band", y="avg_stress", text="avg_stress",
                     hover_data=["employees"], color_discrete_sequence=[BLUE])
        fig.update_layout(xaxis_title=None, yaxis_title="Average stress", yaxis_range=[0, 10])
        show(fig, 360, left=60)
        st.caption("Average Q4 2025 stress by average weekly hours. Association, not causation.")