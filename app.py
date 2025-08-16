import os
import pandas as pd
import plotly.express as px
import streamlit as st
from datetime import date
from db import load_csv_to_table, query
from processing import ensure_types, filter_by_controls, aggregate_by_period, compute_growth_quarterly, compute_growth_yearly

st.set_page_config(page_title="Vahan Investor Dashboard", page_icon="🚗", layout="wide")

st.title("🚗 Vahan Investor Dashboard")
st.caption("Investor-focused insights on vehicle registrations — category & manufacturer trends with YoY and QoQ growth.")

# ---------------- Load data ----------------
DATA_PATH = os.environ.get("VAHAN_DATA_PATH", "data/vahan_registrations.csv")
SAMPLE_PATH = "sample_data/sample_vahan_registrations.csv"

if not os.path.exists(DATA_PATH):
    st.warning("Live data file not found at 'data/vahan_registrations.csv'. Using bundled sample dataset for demo.")
    DATA_PATH = SAMPLE_PATH

# Load CSV into DuckDB table
con = load_csv_to_table(DATA_PATH, table_name="registrations")

# Ensure table exists before querying
try:
    base_df = query("SELECT * FROM registrations")
except Exception:
    import pandas as pd
    base_df = pd.read_csv(DATA_PATH)  # fallback


if base_df.empty:
    st.error("No data available. Please run the scraper or provide a CSV with columns: date,state,category,manufacturer,registrations")
    st.stop()

df = ensure_types(base_df)

# ---------------- Sidebar controls ----------------
st.sidebar.header("Filters")
min_d, max_d = df["date"].min().date(), df["date"].max().date()
start_date, end_date = st.sidebar.date_input("Date range", value=(min_d, max_d), min_value=min_d, max_value=max_d)

categories = sorted([c for c in df["category"].dropna().unique() if c])
manufacturers = sorted([m for m in df["manufacturer"].dropna().unique() if m])
states = sorted([s for s in df["state"].dropna().unique() if s])

selected_categories = st.sidebar.multiselect("Vehicle Category", options=categories, default=categories)
selected_manufacturers = st.sidebar.multiselect("Manufacturer", options=manufacturers, default=[])
selected_states = st.sidebar.multiselect("State", options=states, default=[])

filtered = filter_by_controls(df, start_date, end_date, selected_categories, selected_manufacturers, selected_states)

# ---------------- KPIs ----------------
total_regs = int(filtered["registrations"].sum())
st.subheader("Key Metrics")
col1, col2, col3 = st.columns(3)
# QoQ and YoY overall at the category level aggregated
q_by_cat, y_by_cat = aggregate_by_period(filtered, level="category")
q_growth = compute_growth_quarterly(q_by_cat, key="category")
y_growth = compute_growth_yearly(y_by_cat, key="category")

# Overall QoQ: sum of last two quarters
latest_q = q_growth["quarter"].max() if not q_growth.empty else None
prev_q = None
if latest_q is not None:
    # infer prev quarter by sorting unique quarters
    uniq_q = sorted(q_growth["quarter"].unique())
    if len(uniq_q) >= 2:
        prev_q = uniq_q[-2]

def safe_pct(a, b):
    if b == 0:
        return None
    return (a - b) / b * 100.0

overall_qoq = None
if latest_q and prev_q:
    a = q_growth[q_growth["quarter"] == latest_q]["registrations_q"].sum()
    b = q_growth[q_growth["quarter"] == prev_q]["registrations_q"].sum()
    overall_qoq = safe_pct(a, b)

# Overall YoY: sum of last two years
latest_y = y_growth["year"].max() if not y_growth.empty else None
prev_y = None
if latest_y is not None:
    uniq_y = sorted(y_growth["year"].unique())
    if len(uniq_y) >= 2:
        prev_y = uniq_y[-2]
overall_yoy = None
if latest_y and prev_y:
    a = y_growth[y_growth["year"] == latest_y]["registrations_y"].sum()
    b = y_growth[y_growth["year"] == prev_y]["registrations_y"].sum()
    overall_yoy = safe_pct(a, b)

col1.metric("Total Registrations (Filtered)", f"{total_regs:,}")
col2.metric("Overall QoQ %", "N/A" if overall_qoq is None else f"{overall_qoq:.2f}%")
col3.metric("Overall YoY %", "N/A" if overall_yoy is None else f"{overall_yoy:.2f}%")

st.divider()

# ---------------- Charts: Category trends ----------------
st.subheader("Category Trends — Quarterly")
if not q_growth.empty:
    qt_plot = q_growth.copy()
    qt_plot["quarter_str"] = qt_plot["quarter"].astype(str)
    fig_q_cat = px.line(qt_plot, x="quarter_str", y="registrations_q", color="category",
                        markers=True, title="Quarterly Registrations by Category")
    st.plotly_chart(fig_q_cat, use_container_width=True)

    # % change bar for QoQ
    fig_qoq = px.bar(qt_plot, x="quarter_str", y="QoQ_%", color="category",
                     title="QoQ % by Category (Quarterly)")
    st.plotly_chart(fig_qoq, use_container_width=True)

    # YoY % for quarters
    fig_yoy_q = px.bar(qt_plot, x="quarter_str", y="YoY_%", color="category",
                       title="YoY % by Category (Quarterly vs same quarter last year)")
    st.plotly_chart(fig_yoy_q, use_container_width=True)
else:
    st.info("Insufficient data for quarterly category trends.")

# ---------------- Manufacturer trends ----------------
st.subheader("Manufacturer Trends — Quarterly")
q_by_manu, y_by_manu = aggregate_by_period(filtered, level="manufacturer")
q_growth_m = compute_growth_quarterly(q_by_manu, key="manufacturer")
y_growth_m = compute_growth_yearly(y_by_manu, key="manufacturer")

if not q_growth_m.empty:
    qt_m = q_growth_m.copy()
    qt_m["quarter_str"] = qt_m["quarter"].astype(str)

    # if too many manufacturers selected, let user choose top-N by latest quarter
    latest_q = qt_m["quarter"].max()
    latest_slice = qt_m[qt_m["quarter"] == latest_q].sort_values("registrations_q", ascending=False).head(10)
    top_manu = latest_slice["manufacturer"].tolist()
    qt_m_top = qt_m[qt_m["manufacturer"].isin(top_manu)]

    fig_q_manu = px.line(qt_m_top, x="quarter_str", y="registrations_q", color="manufacturer",
                         markers=True, title="Quarterly Registrations — Top 10 Manufacturers (latest quarter)")
    st.plotly_chart(fig_q_manu, use_container_width=True)

    fig_qoq_manu = px.bar(qt_m_top, x="manufacturer", y="QoQ_%", facet_col="quarter_str",
                           title="QoQ % by Manufacturer (Top 10) — by Quarter")
    st.plotly_chart(fig_qoq_manu, use_container_width=True)

    fig_yoy_manu = px.bar(qt_m_top, x="manufacturer", y="YoY_%", facet_col="quarter_str",
                           title="YoY % by Manufacturer (Top 10) — by Quarter vs same quarter last year")
    st.plotly_chart(fig_yoy_manu, use_container_width=True)
else:
    st.info("Insufficient data for manufacturer trends.")

# ---------------- Insights ----------------
st.subheader("📈 Investor Insights (auto-generated)")
insights = []
# Top QoQ growers (latest quarter)
if not q_growth_m.empty:
    latest_q = q_growth_m["quarter"].max()
    latest_q_df = q_growth_m[q_growth_m["quarter"] == latest_q].dropna(subset=["QoQ_%"])
    top_qoq = latest_q_df.sort_values("QoQ_%", ascending=False).head(5)
    for _, r in top_qoq.iterrows():
        insights.append(f"{r['manufacturer']} QoQ growth of {r['QoQ_%']:.1f}% in {str(latest_q)} (registrations: {int(r['registrations_q']):,}).")

# Top YoY growers (latest quarter YoY vs same quarter last year)
if not q_growth_m.empty:
    latest_q = q_growth_m["quarter"].max()
    latest_q_df = q_growth_m[q_growth_m["quarter"] == latest_q].dropna(subset=["YoY_%"])
    top_yoy = latest_q_df.sort_values("YoY_%", ascending=False).head(5)
    for _, r in top_yoy.iterrows():
        insights.append(f"{r['manufacturer']} YoY growth of {r['YoY_%']:.1f}% in {str(latest_q)} vs same quarter last year.")

if insights:
    for s in insights:
        st.write("- " + s)
else:
    st.write("No standout growth patterns detected in the current filter — try expanding the date range or categories.")

st.divider()
st.caption("Data source: Vahan Dashboard. Replace the sample CSV with live scraped data in `data/vahan_registrations.csv`.")
