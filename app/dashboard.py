"""
Zippto Night Owl · Streamlit Dashboard
Layout inspired by dataprofessor/dashboard-kit; all code and branding our own.
"""
import sys
from pathlib import Path
import datetime

import duckdb
import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import run_pipeline

st.set_page_config(page_title="Zippto Night Owl", layout="wide")

# ── 1. Data load (unchanged from original) ─────────────────────────────────────

@st.cache_data(show_spinner="Building data (first run only)…")
def load():
    db = ROOT / "data" / "zippto.duckdb"
    if not db.exists():
        run_pipeline.main()
    with duckdb.connect(str(db)) as con:
        return con.sql("""
        SELECT o.order_id, o.customer_id, o.city, o.store_id, o.created_at_ist, o.gmv, o.on_time,
          date_diff('day', DATE '2026-08-03', o.created_at_ist::DATE) // 7 + 1 AS week,
          CASE WHEN hour_ist < 4 THEN '00-04 night' WHEN hour_ist < 6 THEN '04-06 early'
               WHEN hour_ist < 22 THEN '06-22 day' ELSE '22-24 late' END AS hour_band,
          e.experiment_group AS grp,
          margin_before_store - CASE WHEN since_launch AND is_night THEN
            s.store_cost / count(*) OVER (PARTITION BY o.store_id, o.created_at_ist::DATE, is_night) ELSE 0 END AS margin
        FROM order_margin o
        LEFT JOIN night_store_cost s ON s.store_id = o.store_id AND s.night = o.created_at_ist::DATE
        LEFT JOIN experiment e ON e.customer_id = o.customer_id""").df()


d = load()
d["date"] = pd.to_datetime(d["created_at_ist"]).dt.date
DATA_MIN = d["date"].min()
DATA_MAX = d["date"].max()
# Monday of each week (for Weekly label alignment)
d["monday"] = pd.to_datetime(d["date"]).dt.to_period("W-SUN").dt.start_time.dt.date

# ── 2. Sidebar ─────────────────────────────────────────────────────────────────

with st.sidebar:
    st.title("🦉 Zippto Night Owl")
    st.markdown("---")
    st.header("⚙️ Settings")

    DEFAULT_START = datetime.date(2026, 9, 28)
    DEFAULT_END = datetime.date(2026, 11, 22)

    start_date = st.date_input(
        "Start date", value=DEFAULT_START,
        min_value=DATA_MIN, max_value=DATA_MAX,
    )
    end_date = st.date_input(
        "End date", value=DEFAULT_END,
        min_value=DATA_MIN, max_value=DATA_MAX,
    )
    if start_date > end_date:
        st.error("Start date must be on or before end date.")
        st.stop()

    time_frame = st.selectbox("Time frame", ("Daily", "Weekly"))
    chart_type = st.selectbox("Chart type", ("Area", "Bar"))

    st.markdown("---")
    st.subheader("Filters")

    def _multiselect(label, col, default=None):
        opts = sorted(d[col].dropna().unique().tolist())
        sel = st.multiselect(label, opts, default=default if default is not None else opts)
        return sel if sel else opts   # treat empty as "all"

    sel_cities = _multiselect("City", "city")
    sel_hours  = _multiselect("Hour band", "hour_band")
    sel_groups = _multiselect("Experiment group", "grp")

# ── 3. Filtered slice ──────────────────────────────────────────────────────────

mask = (
    (d["date"] >= start_date) & (d["date"] <= end_date)
    & d["city"].isin(sel_cities)
    & d["hour_band"].isin(sel_hours)
    & d["grp"].isin(sel_groups)
)
f = d[mask].copy()

# ── 4. Period grouping helpers ─────────────────────────────────────────────────

def _period_key(df: pd.DataFrame) -> pd.Series:
    """Return the period label column for the chosen time frame."""
    if time_frame == "Daily":
        return pd.to_datetime(df["date"])
    else:  # Weekly – label by Monday
        return pd.to_datetime(df["monday"])


def _period_metrics(df: pd.DataFrame) -> pd.DataFrame:
    """
    Group df by period, computing metrics directly from order rows.
    AOV, margin/order, repeat rate, on-time % are never summed across periods.
    """
    key = _period_key(df)
    grp = df.groupby(key)

    agg = grp.agg(
        orders=("order_id", "size"),
        gmv=("gmv", "sum"),
        aov=("gmv", "mean"),
        margin_per_order=("margin", "mean"),
        on_time_pct=("on_time", "mean"),
    )

    # Repeat rate: computed within each period
    def _repeat(sub):
        per_cust = sub.groupby("customer_id").size()
        return (per_cust >= 2).mean() if len(per_cust) > 0 else float("nan")

    repeat = df.groupby(key).apply(_repeat)
    agg["repeat_rate"] = repeat

    agg.index.name = "period"
    return agg.sort_index()


def _all_period_metrics() -> pd.DataFrame:
    """Period metrics over the entire dataset (ignores filters)."""
    return _period_metrics(d)


# ── 5. Format helpers ──────────────────────────────────────────────────────────

def fmt_inr(val: float) -> str:
    """Format ₹ value: crore (cr) for ≥1 cr, lakh (L) for ≥1 L, else plain ₹."""
    if abs(val) >= 1e7:
        return f"₹{val/1e7:.2f} cr"
    if abs(val) >= 1e5:
        return f"₹{val/1e5:.1f} L"
    return f"₹{val:.2f}"


def fmt_orders(val: float) -> str:
    return f"{int(val):,}"


def fmt_pct(val: float) -> str:
    return f"{val:.1%}"


# ── 6. display_metric helper ───────────────────────────────────────────────────

def display_metric(col, title: str, value: str, df_period: pd.DataFrame,
                   col_name: str, color: str, fmt_fn=None):
    """
    Bordered card: st.metric headline + 150 px sparkline.
    df_period must be indexed by period with col_name as a column.
    fmt_fn is used only for the delta string.
    """
    with col:
        with st.container(border=True):
            st.metric(label=title, value=value)
            if df_period is not None and col_name in df_period.columns and len(df_period) > 0:
                chart_data = df_period[[col_name]].rename(columns={col_name: title})
                if chart_type == "Area":
                    st.area_chart(chart_data, y=title, color=color, height=150)
                else:
                    st.bar_chart(chart_data, y=title, color=color, height=150)


# ── 7. "All 16 weeks" row (ignores all filters) ────────────────────────────────

st.subheader("📊 All 16 weeks  *(ignores date and filter selections)*")

all_period = _all_period_metrics()

all_orders   = len(d)
all_gmv      = d["gmv"].sum()
all_aov      = d["gmv"].mean()
all_margin   = d["margin"].mean()

all_metrics = [
    ("Orders",          fmt_orders(all_orders), "orders",          "#29b5e8"),
    ("GMV",             fmt_inr(all_gmv),        "gmv",             "#FF9F36"),
    ("AOV",             fmt_inr(all_aov),         "aov",             "#D45B90"),
    ("Margin / order",  fmt_inr(all_margin),      "margin_per_order","#7D44CF"),
]

cols_all = st.columns(4)
for col, (title, value, col_name, color) in zip(cols_all, all_metrics):
    display_metric(col, title, value, all_period, col_name, color)

# ── 8. "Selected filters" row ──────────────────────────────────────────────────

st.markdown("---")
st.subheader("🔍 Selected filters")

# Warn if the date range cuts a week short (Weekly mode)
if time_frame == "Weekly":
    start_weekday = pd.Timestamp(start_date).day_of_week  # 0 = Mon
    end_weekday   = pd.Timestamp(end_date).day_of_week
    if start_weekday != 0 or end_weekday != 6:
        st.caption(
            f"⚠️ The selected date range ({start_date} – {end_date}) does not align to full "
            "Monday–Sunday weeks. The first and/or last week in the sparklines may be partial."
        )

if f.empty:
    st.info("No orders match the current filters.")
else:
    sel_period = _period_metrics(f)

    sel_orders  = len(f)
    sel_gmv     = f["gmv"].sum()
    sel_aov     = f["gmv"].mean()
    sel_margin  = f["margin"].mean()
    per_cust    = f.groupby("customer_id").size()
    sel_repeat  = (per_cust >= 2).mean()
    sel_ontime  = f["on_time"].mean()

    sel_metrics_1 = [
        ("Orders",         fmt_orders(sel_orders), "orders",           "#29b5e8"),
        ("GMV",            fmt_inr(sel_gmv),         "gmv",              "#FF9F36"),
        ("AOV",            fmt_inr(sel_aov),          "aov",              "#D45B90"),
    ]
    sel_metrics_2 = [
        ("Margin / order", fmt_inr(sel_margin),       "margin_per_order", "#7D44CF"),
        ("Repeat rate\n(within period)", fmt_pct(sel_repeat), "repeat_rate", "#00c0a3"),
        ("On-time %",      fmt_pct(sel_ontime),        "on_time_pct",      "#e06c75"),
    ]

    row1 = st.columns(3)
    for col, (title, value, col_name, color) in zip(row1, sel_metrics_1):
        display_metric(col, title, value, sel_period, col_name, color)

    row2 = st.columns(3)
    for col, (title, value, col_name, color) in zip(row2, sel_metrics_2):
        display_metric(col, title, value, sel_period, col_name, color)

    st.caption(
        "Night store cost (week 9 onward) is split equally across each store-night's orders. "
        "Hour-band and group filters therefore show a cost allocation. Every store-night had orders."
    )

    # ── 9. Charts (two per row, bordered) ─────────────────────────────────────

    st.markdown("---")
    st.subheader("📈 Charts")

    # Prepare time-series data
    ts = sel_period.copy()

    # Night vs day margin time-series (from raw filtered rows)
    night_mask = f["hour_band"] == "00-04 night"
    key = _period_key(f)
    margin_night = f[night_mask].groupby(key)["margin"].mean().rename("Night")
    margin_day   = f[~night_mask].groupby(key)["margin"].mean().rename("Day")
    margin_nd    = pd.concat([margin_night, margin_day], axis=1)

    # GMV by city time-series
    gmv_city = f.groupby([key, "city"])["gmv"].sum().unstack(fill_value=0)

    c1, c2 = st.columns(2)

    with c1:
        with st.container(border=True):
            st.subheader("Orders over time")
            chart_data = ts[["orders"]].rename(columns={"orders": "Orders"})
            if chart_type == "Area":
                st.area_chart(chart_data, y="Orders", color="#29b5e8")
            else:
                st.bar_chart(chart_data, y="Orders", color="#29b5e8")

    with c2:
        with st.container(border=True):
            st.subheader("Margin per order: night vs day")
            if margin_nd.empty or margin_nd.dropna(how="all").empty:
                st.info("Not enough data for night vs day split.")
            elif chart_type == "Area":
                st.area_chart(margin_nd)
            else:
                st.bar_chart(margin_nd)

    c3, c4 = st.columns(2)

    with c3:
        with st.container(border=True):
            st.subheader("On-time %")
            chart_data = ts[["on_time_pct"]].rename(columns={"on_time_pct": "On-time %"})
            if chart_type == "Area":
                st.area_chart(chart_data, y="On-time %", color="#e06c75")
            else:
                st.bar_chart(chart_data, y="On-time %", color="#e06c75")

    with c4:
        with st.container(border=True):
            st.subheader("GMV by city")
            if gmv_city.empty:
                st.info("No data.")
            elif chart_type == "Area":
                st.area_chart(gmv_city)
            else:
                st.bar_chart(gmv_city)

    # ── 10. Drill-down tables ──────────────────────────────────────────────────

    st.markdown("---")
    st.subheader("🔎 Drill-down: city → store → orders")

    def _summary_table(df: pd.DataFrame, by: str) -> pd.DataFrame:
        grp = df.groupby(by)
        t = grp.agg(
            orders=("order_id", "size"),
            gmv=("gmv", "sum"),
            aov=("gmv", "mean"),
            margin_per_order=("margin", "mean"),
            on_time_pct=("on_time", "mean"),
        )
        def _repeat(sub):
            per = sub.groupby("customer_id").size()
            return (per >= 2).mean() if len(per) > 0 else float("nan")
        t["repeat_rate"] = df.groupby(by).apply(_repeat)
        t = t.round(3)
        t["gmv"] = t["gmv"].map(lambda v: fmt_inr(v))
        t["aov"] = t["aov"].map(lambda v: f"₹{v:.2f}")
        t["margin_per_order"] = t["margin_per_order"].map(lambda v: f"₹{v:.2f}")
        t["on_time_pct"] = t["on_time_pct"].map(fmt_pct)
        t["repeat_rate"] = t["repeat_rate"].map(fmt_pct)
        return t

    st.markdown("**By city**")
    st.dataframe(_summary_table(f, "city"), use_container_width=True)

    sel_city = st.selectbox("Select a city to drill into stores", sorted(f["city"].unique()))
    f_city = f[f["city"] == sel_city]

    st.markdown(f"**Stores in {sel_city}**")
    st.dataframe(_summary_table(f_city, "store_id"), use_container_width=True)

    sel_store = st.selectbox("Select a store to see individual orders", sorted(f_city["store_id"].unique()))
    f_store = f_city[f_city["store_id"] == sel_store].sort_values("created_at_ist", ascending=False)

    st.markdown(f"**Orders for store {sel_store}** (latest 500)")
    st.dataframe(
        f_store[["order_id", "created_at_ist", "customer_id", "city",
                 "gmv", "margin", "hour_band", "on_time", "grp"]].head(500),
        hide_index=True,
        use_container_width=True,
    )

    # ── 11. Summary expander + CSV download ───────────────────────────────────

    st.markdown("---")
    with st.expander("📋 Filtered summary table + CSV download"):
        summary_cols = ["order_id", "created_at_ist", "customer_id", "city", "store_id",
                        "gmv", "margin", "hour_band", "on_time", "grp", "week"]
        summary_df = f[summary_cols].copy()
        st.dataframe(summary_df, use_container_width=True, hide_index=True)
        csv = summary_df.to_csv(index=False).encode("utf-8")
        st.download_button(
            label="⬇️ Download filtered data as CSV",
            data=csv,
            file_name="zippto_filtered.csv",
            mime="text/csv",
        )
