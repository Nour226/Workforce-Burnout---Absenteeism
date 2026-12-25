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
NAVY, TEAL, AQUA, SKY, ORANGE, PURPLE = (
    "#0B2447", "#087E8B", "#5BC0CE", "#D6EAF5", "#F4975A", "#8F7AD6")
PALETTE = [TEAL, AQUA, ORANGE, PURPLE, "#3A78C2"]

st.markdown(f"""
<style>
.stApp {{background:#F1F6FB; color:{NAVY};}}
header[data-testid="stHeader"] {{background:transparent;}}
.block-container {{max-width:1500px; padding:1.2rem 1.4rem 2rem;}}
h1,h2,h3,h4,p {{color:{NAVY};}}
section[data-testid="stSidebar"] {{background:linear-gradient(180deg,#062448,#0A3A62 75%,#087E8B);}}
section[data-testid="stSidebar"] * {{color:#fff;}}
.brand {{font-size:1.5rem; font-weight:800; line-height:1.15;}}
.tag {{color:#8FE3EC!important; font-style:italic; margin:.4rem 0 1.4rem;}}
.hero {{background:linear-gradient(100deg,#fff 45%,#CFE4F3); border-radius:14px; padding:1rem 1.4rem; margin-bottom:1.5rem;}}
.hero h1 {{margin:0; padding:0; font-size:2.4rem;}}
.hero p {{margin:0; font-style:italic;}}
.kpi {{display:flex; gap:.9rem; align-items:center; background:#fff; border:1px solid #DCE7F2;
       border-radius:14px; padding:1rem; height:160px; box-sizing:border-box; box-shadow:0 2px 8px #0b244710;}}
.kpi i {{font-style:normal; font-size:1.7rem; width:56px; height:56px; flex:none; border-radius:50%;
         display:flex; align-items:center; justify-content:center;}}
.kpi span {{display:block; font-weight:600; font-size:.92rem; line-height:1.3;}}
.kpi b {{display:block; font-size:1.8rem;}}
[class*="st-key-card_"] {{background:#fff; border-radius:14px; box-shadow:0 2px 8px #0b244710;}}
.big {{font-size:2rem!important; font-weight:800; margin:0;}}
.mini {{display:flex; gap:.5rem; text-align:center;}}
.mini div {{flex:1; background:#EAF3FB; border-radius:8px; padding:.5rem; font-size:.75rem;}}
.mini b {{display:block; font-size:1.25rem;}}
</style>
""", unsafe_allow_html=True)


def card(key):
    return st.container(border=True, key=f"card_{key}")


def title(text, anchor=None):
    tag = f' id="{anchor}"' if anchor else ""
    st.markdown(f"<div{tag}><b>{text}</b></div>", unsafe_allow_html=True)


def big(value, note=""):
    st.markdown(f'<p class="big">{value}</p><small>{note}</small>', unsafe_allow_html=True)


def show(fig, height, legend=False, side=5, left=None):
    fig.update_layout(
        height=height, margin=dict(l=left or side, r=max(side, 30), t=20, b=15), showlegend=legend,
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font=dict(color=NAVY, size=14))
    fig.update_xaxes(automargin=True)
    fig.update_yaxes(automargin=True)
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

# ---------------- SIDEBAR ----------------
with st.sidebar:
    st.markdown("""
<div class="brand">📶 Workforce<br>Pulse</div>
<div class="tag">HR Analytics &amp;<br>Burnout Prevention</div>
""", unsafe_allow_html=True)

# ---------------- HEADER + KPI CARDS ----------------
st.markdown('<div class="hero" id="overview"><h1>Workforce Pulse 〰️</h1>'
              '<p>HR Analytics &amp; Burnout Prevention</p></div>', unsafe_allow_html=True)

kpis = [
    ("👥", "#D5F1F0", "Total Employees", f"{total_employees:,}"),
    ("🕒", SKY, "Average Weekly Working Hours", f"{avg_hours:.1f} h"),
    ("⚠️", "#FDE4D8", "Sustained Workload Overload",
     f"{float(overload['sustained_overload_percentage']):.1f}%"),
    ("💼", "#E7E0F8", "Average Weekly Overtime", f"{avg_overtime:.2f} h"),
]
for col, (icon, bg, label, value) in zip(st.columns(4), kpis):
    col.markdown(f'<div class="kpi"><i style="background:{bg}">{icon}</i>'
                 f'<div><span>{label}</span><b>{value}</b></div></div>', unsafe_allow_html=True)
st.caption(
    f"Sustained overload: {int(overload['employees_with_sustained_overload']):,} of "
    f"{int(overload['employees_with_complete_data']):,} employees with complete data were at least "
    "5 h above contract in all four recorded weeks.")

# ---------------- ROW 1 ----------------
with card("profile"):
    title("👥 Workforce Distribution", "profile")
    c1, c2 = st.container(), st.container()
    with c1:
        st.caption("Employees by Department")
        dept = by_dimension(workforce, "department")
        fig = px.treemap(dept, path=["category"], values="employee_count",
                         color="employee_count",
                         color_continuous_scale=["#A9DCF5", "#4A9BD9", "#064B7F"])
        fig.update_traces(texttemplate="%{label}<br><b>%{value:,}</b><br>%{percentRoot:.1%}",
                          hovertemplate="%{label}: %{value:,}<extra></extra>")
        fig.update_layout(coloraxis_showscale=False)
        show(fig, 300)
    with c2:
        st.caption("Employees by Seniority")
        donut(by_dimension(workforce, "seniority"), "category", "employee_count", "Total", 300)

with card("workload"):
    title("🕒 Workload & Overtime", "workload")
    c1, c2 = st.container(), st.container()
    with c1:
        big(f"{avg_overtime:.2f} h", "Average overtime by department")
        d = by_dimension(overtime, "department").sort_values("avg_overtime_hours")
        fig = px.bar(d, x="avg_overtime_hours", y="category", orientation="h",
                     color_discrete_sequence=[TEAL], text="avg_overtime_hours")
        fig.update_traces(texttemplate="%{text:.2f} h", textposition="outside", cliponaxis=False)
        fig.update_layout(xaxis_title=None, yaxis_title=None,
                          xaxis_range=[0, max(d["avg_overtime_hours"].max() * 1.3, .5)])
        show(fig, 300, left=150)
    with c2:
        rate = float(by_dimension(exceed, "overall").iloc[0]["exceedance_percentage"])
        big(f"{rate:.1f}%", "Employee-weeks at least 5 h above contract")
        d = by_dimension(exceed, "department").sort_values("exceedance_percentage")
        fig = go.Figure()
        for name, values, color in [
            ("≥ 5h above contract", d["exceedance_percentage"].astype(float), ORANGE),
            ("Below threshold", 100 - d["exceedance_percentage"].astype(float), SKY),
        ]:
            fig.add_bar(name=name, x=values, y=d["category"], orientation="h",
                        marker_color=color, text=values, texttemplate="%{text:.1f}%",
                        textposition="inside")
        fig.update_layout(barmode="stack", xaxis_visible=False,
                          legend=dict(orientation="h", y=-.05, traceorder="normal"))
        show(fig, 320, legend=True, left=150)

# ---------------- ROW 2 ----------------
with card("remote"):
    title("💻 Remote Work Intensity")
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
            line_color=TEAL, hovertemplate="%{theta}: %{r:.2f} days<extra></extra>"))
        fig.update_layout(polar=dict(bgcolor="rgba(0,0,0,0)",
                                     radialaxis=dict(range=[0, max(r + [1]) * 1.2])))
        show(fig, 260, side=60)  # room for department names

with card("absence"):
    title("📅 Unplanned Absence Reasons", "absence")
    donut(absence, "absence_reason", "absence_records", "Records", 260)

with card("repeat"):
    title("🔁 Repeat Unplanned Absences")
    row = by_dimension(repeat, "overall").iloc[0]
    st.markdown(
        f'<div class="mini"><div><b>{float(row["repeat_absence_rate"]):.1f}%</b>Repeat Rate</div>'
        f'<div><b>{int(row["repeat_employees"]):,}</b>Employees</div>'
        f'<div><b>{int(row["employees_3plus"]):,}</b>With 3+ Events</div></div>',
        unsafe_allow_html=True)
    d = by_dimension(repeat, "frequency").sort_values("sort_order")
    fig = go.Figure(go.Treemap(
        labels=d["category"], parents=[""] * len(d), values=d["employee_count"], sort=False,
        marker_colors=["#EE7D47", "#FDB475", "#FDD3A0"][:len(d)],
        texttemplate="<b>%{label}</b><br>%{percentRoot:.1%}",
        hovertemplate="%{label}: %{value:,} employees<extra></extra>"))
    show(fig, 190)

# ---------------- ROW 3 ----------------
with card("stress"):
    title("🧠 Stress vs Manager Support", "wellbeing")
    corr = stress["manager_support_score"].corr(stress["stress_score"])
    a, b = st.container(), st.container()
    with a:
        counts = (stress.groupby(["manager_support_score", "stress_score"])
                  .size().reset_index(name="employees"))
        fig = go.Figure(go.Scatter(
            x=counts["manager_support_score"], y=counts["stress_score"],
            mode="markers+text", text=counts["employees"],
            textfont=dict(size=12, color=NAVY),
            marker=dict(size=counts["employees"], sizemode="area",
                        sizeref=counts["employees"].max() / 40 ** 2, sizemin=18,
                        color=AQUA, opacity=.55),
            hovertemplate="Support %{x}, stress %{y}: %{text} employees<extra></extra>"))
        # Trend line fitted on every survey answer, not on the bubbles
        means_x = stress["manager_support_score"].astype(float)
        means_y = stress["stress_score"].astype(float)
        slope = means_x.cov(means_y) / means_x.var()
        ends = [means_x.min(), means_x.max()]
        fig.add_scatter(x=ends, mode="lines", line=dict(color="#D9534F", width=3),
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
    title("🧩 Department Wellbeing Matrix")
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
                    color_continuous_scale=["#E5735F", "#FBE9B0", "#2E9C86"])
    fig.update_traces(xgap=2, ygap=3,
                      hovertemplate="%{y}, %{x}: %{z:.2f}<extra></extra>")
    fig.update_layout(xaxis=dict(side="top", title=None), yaxis_title=None,
                      coloraxis_colorbar=dict(title="Relative<br>score", thickness=12))
    show(fig, 340, left=150)
    st.caption("Standardized across five departments, not an absolute burnout score. "
               "Covers employees in the Q4 2025 workload population only.")
