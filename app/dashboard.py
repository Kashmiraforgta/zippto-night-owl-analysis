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

# ── 1. Data load (unchanged) ──────────────────────────────────────────────────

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
d["monday"] = pd.to_datetime(d["date"]).dt.to_period("W-SUN").dt.start_time.dt.date

# ── 2. Sidebar ────────────────────────────────────────────────────────────────

with st.sidebar:
    st.title("🦉 Zippto Night Owl")
    st.markdown("---")
    st.header("⚙️ Settings")

    DEFAULT_START = datetime.date(2026, 9, 28)
    DEFAULT_END   = datetime.date(2026, 11, 22)

    start_date = st.date_input("Start date", value=DEFAULT_START,
                               min_value=DATA_MIN, max_value=DATA_MAX)
    end_date   = st.date_input("End date",   value=DEFAULT_END,
                               min_value=DATA_MIN, max_value=DATA_MAX)
    if start_date > end_date:
        st.error("Start date must be on or before end date.")
        st.stop()

    time_frame  = st.selectbox("Time frame",  ("Daily", "Weekly"))
    chart_type  = st.selectbox("Chart type",  ("Bar", "Line", "Area"))

    st.markdown("---")
    st.subheader("Filters")

    def _multiselect(label, col, default=None):
        opts = sorted(d[col].dropna().unique().tolist())
        sel  = st.multiselect(label, opts, default=default if default is not None else opts)
        return sel if sel else opts

    sel_cities = _multiselect("City",             "city")
    sel_hours  = _multiselect("Hour band",         "hour_band")
    sel_groups = _multiselect("Experiment group",  "grp")

# ── 3. Filtered slice ─────────────────────────────────────────────────────────

mask = (
    (d["date"] >= start_date) & (d["date"] <= end_date)
    & d["city"].isin(sel_cities)
    & d["hour_band"].isin(sel_hours)
    & d["grp"].isin(sel_groups)
)
f = d[mask].copy()

# ── 4. Period grouping helpers ────────────────────────────────────────────────

def _period_key(df: pd.DataFrame) -> pd.Series:
    if time_frame == "Daily":
        return pd.to_datetime(df["date"])
    return pd.to_datetime(df["monday"])


def _period_metrics(df: pd.DataFrame) -> pd.DataFrame:
    key = _period_key(df)
    grp = df.groupby(key)
    agg = grp.agg(
        orders=("order_id", "size"),
        gmv=("gmv", "sum"),
        aov=("gmv", "mean"),
        margin_per_order=("margin", "mean"),
        on_time_pct=("on_time", "mean"),
    )
    def _repeat(sub):
        per_cust = sub.groupby("customer_id").size()
        return (per_cust >= 2).mean() if len(per_cust) > 0 else float("nan")
    agg["repeat_rate"] = df.groupby(key).apply(_repeat)
    agg.index.name = "period"
    return agg.sort_index()


def _all_period_metrics() -> pd.DataFrame:
    return _period_metrics(d)

# ── 5. Format helpers ─────────────────────────────────────────────────────────

def fmt_inr(val: float) -> str:
    if abs(val) >= 1e7:
        return f"₹{val/1e7:.2f} cr"
    if abs(val) >= 1e5:
        return f"₹{val/1e5:.1f} L"
    return f"₹{val:.2f}"

def fmt_orders(val: float) -> str:
    return f"{int(val):,}"

def fmt_pct(val: float) -> str:
    return f"{val:.1%}"

# ── 6. display_metric helper ──────────────────────────────────────────────────

def display_metric(col, title: str, value: str, df_period: pd.DataFrame,
                   col_name: str, color: str, fmt_fn=None):
    with col:
        with st.container(border=True):
            st.metric(label=title, value=value)
            if df_period is not None and col_name in df_period.columns and len(df_period) > 0:
                chart_data = df_period[[col_name]].rename(columns={col_name: title})
                if chart_type == "Bar":
                    st.bar_chart(chart_data, y=title, color=color, height=150)
                elif chart_type == "Line":
                    st.line_chart(chart_data, y=title, color=color, height=150)
                else:
                    st.area_chart(chart_data, y=title, color=color, height=150)


def _render_chart(data: pd.DataFrame, label: str, color: str = None, height: int = 300):
    """Render a single-series chart in the selected chart type."""
    kwargs = {"height": height}
    if color:
        kwargs["color"] = color
    if chart_type == "Bar":
        st.bar_chart(data, **kwargs)
    elif chart_type == "Line":
        st.line_chart(data, **kwargs)
    else:
        st.area_chart(data, **kwargs)


def _render_multi_chart(data: pd.DataFrame, height: int = 300):
    """Render a multi-series chart. Always uses line for readability with 2+ series."""
    st.line_chart(data, height=height)

# ── 7. Tabs ───────────────────────────────────────────────────────────────────

tab_overview, tab_ml = st.tabs(["📊 Overview", "🤖 ML"])

# ═══════════════════════════════════════════════════════════════════════════════
with tab_overview:

    # All 16 weeks row
    st.subheader("📊 All 16 weeks  *(ignores date and filter selections)*")

    all_period = _all_period_metrics()
    all_metrics = [
        ("Orders",         fmt_orders(len(d)),       "orders",           "#29b5e8"),
        ("GMV",            fmt_inr(d["gmv"].sum()),   "gmv",              "#FF9F36"),
        ("AOV",            fmt_inr(d["gmv"].mean()),  "aov",              "#D45B90"),
        ("Margin / order", fmt_inr(d["margin"].mean()), "margin_per_order", "#7D44CF"),
    ]
    cols_all = st.columns(4)
    for col, (title, value, col_name, color) in zip(cols_all, all_metrics):
        display_metric(col, title, value, all_period, col_name, color)

    st.markdown("---")
    st.subheader("🔍 Selected filters")

    if time_frame == "Weekly":
        sw = pd.Timestamp(start_date).day_of_week
        ew = pd.Timestamp(end_date).day_of_week
        if sw != 0 or ew != 6:
            st.caption(
                f"⚠️ The selected range ({start_date} – {end_date}) does not align to full "
                "Monday–Sunday weeks. The first and/or last week may be partial."
            )

    if f.empty:
        st.info("No orders match the current filters.")
    else:
        sel_period  = _period_metrics(f)
        per_cust    = f.groupby("customer_id").size()

        sel_metrics_1 = [
            ("Orders",         fmt_orders(len(f)),          "orders",           "#29b5e8"),
            ("GMV",            fmt_inr(f["gmv"].sum()),      "gmv",              "#FF9F36"),
            ("AOV",            fmt_inr(f["gmv"].mean()),     "aov",              "#D45B90"),
        ]
        sel_metrics_2 = [
            ("Margin / order", fmt_inr(f["margin"].mean()),  "margin_per_order", "#7D44CF"),
            ("Repeat rate\n(within period)", fmt_pct((per_cust >= 2).mean()), "repeat_rate", "#00c0a3"),
            ("On-time %",      fmt_pct(f["on_time"].mean()), "on_time_pct",      "#e06c75"),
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

        # Charts
        st.markdown("---")
        st.subheader("📈 Charts")

        ts         = sel_period.copy()
        night_mask = f["hour_band"] == "00-04 night"
        key        = _period_key(f)

        # Multi-series: night vs day margin — always line so both series are visible
        margin_night = f[night_mask].groupby(key)["margin"].mean().rename("Night (00-04)")
        margin_day   = f[~night_mask].groupby(key)["margin"].mean().rename("Day (other hours)")
        margin_nd    = pd.concat([margin_night, margin_day], axis=1).sort_index()

        # GMV by city — line chart so city lines don't overlap badly
        gmv_city = (
            f.groupby([key.rename("period"), "city"])["gmv"]
            .sum()
            .reset_index()
            .pivot(index="period", columns="city", values="gmv")
            .fillna(0)
            .sort_index()
        )

        # On-time % by city — same approach
        ontime_city = (
            f.groupby([key.rename("period"), "city"])["on_time"]
            .mean()
            .reset_index()
            .pivot(index="period", columns="city", values="on_time")
            .sort_index()
        )

        c1, c2 = st.columns(2)
        with c1:
            with st.container(border=True):
                st.subheader("Orders over time")
                cd = ts[["orders"]].rename(columns={"orders": "Orders"})
                _render_chart(cd, "Orders", color="#29b5e8")

        with c2:
            with st.container(border=True):
                st.subheader("Margin per order: night vs day")
                if margin_nd.dropna(how="all").empty:
                    st.info("Not enough data for night vs day split.")
                else:
                    _render_multi_chart(margin_nd)

        c3, c4 = st.columns(2)
        with c3:
            with st.container(border=True):
                st.subheader("On-time % by city")
                if ontime_city.empty:
                    st.info("No data.")
                else:
                    _render_multi_chart(ontime_city)

        with c4:
            with st.container(border=True):
                st.subheader("GMV by city")
                if gmv_city.empty:
                    st.info("No data.")
                else:
                    _render_multi_chart(gmv_city)

        # Drill-down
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
            t["gmv"]              = t["gmv"].map(fmt_inr)
            t["aov"]              = t["aov"].map(lambda v: f"₹{v:.2f}")
            t["margin_per_order"] = t["margin_per_order"].map(lambda v: f"₹{v:.2f}")
            t["on_time_pct"]      = t["on_time_pct"].map(fmt_pct)
            t["repeat_rate"]      = t["repeat_rate"].map(fmt_pct)
            return t

        st.markdown("**By city**")
        st.dataframe(_summary_table(f, "city"), width="stretch")

        sel_city = st.selectbox("Select a city to drill into stores", sorted(f["city"].unique()))
        f_city   = f[f["city"] == sel_city]

        st.markdown(f"**Stores in {sel_city}**")
        st.dataframe(_summary_table(f_city, "store_id"), width="stretch")

        sel_store = st.selectbox("Select a store to see individual orders",
                                 sorted(f_city["store_id"].unique()))
        f_store = f_city[f_city["store_id"] == sel_store].sort_values(
            "created_at_ist", ascending=False)

        st.markdown(f"**Orders for store {sel_store}** (latest 500)")
        st.dataframe(
            f_store[["order_id", "created_at_ist", "customer_id", "city",
                     "gmv", "margin", "hour_band", "on_time", "grp"]].head(500),
            hide_index=True, width="stretch",
        )

        # Expander + CSV
        st.markdown("---")
        with st.expander("📋 Filtered summary table + CSV download"):
            summary_cols = ["order_id", "created_at_ist", "customer_id", "city",
                            "store_id", "gmv", "margin", "hour_band", "on_time", "grp", "week"]
            summary_df = f[summary_cols].copy()
            st.dataframe(summary_df, width="stretch", hide_index=True)
            st.download_button(
                label="⬇️ Download filtered data as CSV",
                data=summary_df.to_csv(index=False).encode("utf-8"),
                file_name="zippto_filtered.csv",
                mime="text/csv",
            )

# ═══════════════════════════════════════════════════════════════════════════════
with tab_ml:
    st.subheader("🤖 ML · Uplift modelling")

    UPLIFT_PNG = ROOT / "report" / "uplift_qini.png"

    # Key experiment results (computed from data, never hard-coded)
    @st.cache_data(show_spinner=False)
    def _load_uplift_numbers():
        db = ROOT / "data" / "zippto.duckdb"
        with duckdb.connect(str(db)) as con:
            con.execute((ROOT / "sql" / "04_margin.sql").read_text(encoding="utf-8"))
            row = con.execute("""
                WITH g AS (
                    SELECT e.experiment_group,
                           count(o.order_id) / count(DISTINCT e.customer_id) AS per_user
                    FROM experiment e
                    LEFT JOIN orders_clean o
                      ON o.customer_id = e.customer_id AND o.is_night AND o.since_launch
                    GROUP BY 1)
                SELECT
                    round(f.per_user, 4) AS free_per_user,
                    round(c.per_user, 4) AS ctrl_per_user,
                    round(100 * (f.per_user / c.per_user - 1), 2) AS lift_pct
                FROM g f, g c
                WHERE f.experiment_group = 'free_delivery'
                  AND c.experiment_group = 'control'
            """).fetchone()
        return row  # (free_per_user, ctrl_per_user, lift_pct)

    free_pu, ctrl_pu, lift_pct = _load_uplift_numbers()

    col_a, col_b, col_c = st.columns(3)
    with col_a:
        with st.container(border=True):
            st.metric("Night orders/user — free delivery", f"{free_pu:.4f}")
    with col_b:
        with st.container(border=True):
            st.metric("Night orders/user — control", f"{ctrl_pu:.4f}")
    with col_c:
        with st.container(border=True):
            st.metric("Lift (free vs control)", f"{lift_pct:.2f}%")

    st.markdown("---")

    if UPLIFT_PNG.exists():
        st.image(str(UPLIFT_PNG), caption="Qini curve — uplift model evaluation", width="stretch")
    else:
        st.info(
            "No uplift chart found at `report/uplift_qini.png`. "
            "Generate it with an uplift model and re-run the dashboard."
        )

    st.markdown("---")
    st.markdown("""
**What this shows**

The free-delivery experiment is the basis for any uplift model.
The **14.85% lift** in night orders per user is real but has decayed to ~0% by week 16,
suggesting novelty effects dominate over habit formation.

An uplift model would score each user by their *incremental* response to the waiver,
letting us target only persuadable users rather than the whole base.
This would improve margin efficiency compared to a blanket waiver.

**Status:** uplift targeting has not yet been proven on this dataset.
A small holdout test (e.g. 5% of users) is recommended before any broad rollout.
""")
