"""Zippto Night Owl · Streamlit Dashboard"""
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

# ── 1. Data load ──────────────────────────────────────────────────────────────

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
d["date"]   = pd.to_datetime(d["created_at_ist"]).dt.date
DATA_MIN    = d["date"].min()
DATA_MAX    = d["date"].max()
d["monday"] = pd.to_datetime(d["date"]).dt.to_period("W-SUN").dt.start_time.dt.date

# ── 2. Sidebar ────────────────────────────────────────────────────────────────

LAUNCH_WEEK = 9

with st.sidebar:
    st.title("Zippto Night Owl")
    st.markdown("---")
    st.header("Settings")

    DEFAULT_START = datetime.date(2026, 9, 28)
    DEFAULT_END   = datetime.date(2026, 11, 22)

    start_date = st.date_input("Start date", value=DEFAULT_START,
                               min_value=DATA_MIN, max_value=DATA_MAX)
    end_date   = st.date_input("End date",   value=DEFAULT_END,
                               min_value=DATA_MIN, max_value=DATA_MAX)
    if start_date > end_date:
        st.error("Start date must be on or before end date.")
        st.stop()

    time_frame = st.selectbox("Time frame", ("Daily", "Weekly"))
    chart_type = st.selectbox("Chart type", ("Bar", "Line", "Area"))

    st.markdown("---")
    st.header("Filters")

    def _ms(label, col, default=None):
        opts = sorted(d[col].dropna().unique().tolist())
        sel  = st.multiselect(label, opts, default=default if default is not None else opts)
        return sel if sel else opts

    sel_cities = _ms("City", "city")
    sel_hours  = _ms("Hour band", "hour_band")
    sel_groups = _ms("Experiment group", "grp")

    all_weeks    = sorted(d["week"].dropna().unique().astype(int).tolist())
    launch_weeks = [w for w in all_weeks if w >= LAUNCH_WEEK]
    sel_weeks    = st.multiselect("Week (1 = 3 Aug 2026, 9 = launch)",
                                  all_weeks, default=launch_weeks)
    if not sel_weeks:
        sel_weeks = all_weeks

# ── 3. Filtered slice ─────────────────────────────────────────────────────────

mask = (
    (d["date"] >= start_date) & (d["date"] <= end_date)
    & d["city"].isin(sel_cities)
    & d["hour_band"].isin(sel_hours)
    & d["grp"].isin(sel_groups)
    & d["week"].isin(sel_weeks)
)
f = d[mask].copy()

# ── 4. Period grouping ────────────────────────────────────────────────────────

def _period_key(df: pd.DataFrame) -> pd.Series:
    if time_frame == "Daily":
        return pd.to_datetime(df["date"])
    return pd.to_datetime(df["monday"])


def _period_metrics(df: pd.DataFrame) -> pd.DataFrame:
    key = _period_key(df)
    agg = df.groupby(key).agg(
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

# ── 6. Chart helpers ──────────────────────────────────────────────────────────

def _sparkline(col, col_name: str, df_period: pd.DataFrame, color: str):
    if df_period is None or col_name not in df_period.columns or len(df_period) == 0:
        return
    chart_data = df_period[[col_name]]
    if chart_type == "Bar":
        col.bar_chart(chart_data, y=col_name, color=color, height=150)
    elif chart_type == "Line":
        col.line_chart(chart_data, y=col_name, color=color, height=150)
    else:
        col.area_chart(chart_data, y=col_name, color=color, height=150)


def _metric_card(col, title: str, value: str, col_name: str,
                 df_period: pd.DataFrame, color: str):
    with col:
        with st.container(border=True):
            st.metric(label=title, value=value)
            _sparkline(col, col_name, df_period, color)


def _chart(data: pd.DataFrame, color: str = None, height: int = 300):
    kw = {"height": height}
    if color:
        kw["color"] = color
    if chart_type == "Bar":
        st.bar_chart(data, **kw)
    elif chart_type == "Line":
        st.line_chart(data, **kw)
    else:
        st.area_chart(data, **kw)


def _multi_chart(data: pd.DataFrame, height: int = 320):
    st.line_chart(data, height=height)

# ── 7. Tabs ───────────────────────────────────────────────────────────────────

tab_overview, tab_ml, tab_ask = st.tabs(["Overview", "ML & Forecast", "Ask the data"])

# ═══════════════════════════════════════════════════════════════════════════════
with tab_overview:

    if f.empty:
        st.info("No orders match the current filters.")
        st.stop()

    if time_frame == "Weekly":
        if pd.Timestamp(start_date).day_of_week != 0 or pd.Timestamp(end_date).day_of_week != 6:
            st.caption(
                f"The selected range ({start_date} to {end_date}) does not align to full "
                "Monday–Sunday weeks. The first or last week may be partial."
            )

    sel_period = _period_metrics(f)
    per_cust   = f.groupby("customer_id").size()

    st.subheader("Key metrics")
    r1 = st.columns(3)
    _metric_card(r1[0], "Orders",    fmt_orders(len(f)),         "orders",           sel_period, "#29b5e8")
    _metric_card(r1[1], "GMV",       fmt_inr(f["gmv"].sum()),    "gmv",              sel_period, "#FF9F36")
    _metric_card(r1[2], "AOV",       fmt_inr(f["gmv"].mean()),   "aov",              sel_period, "#D45B90")

    r2 = st.columns(3)
    _metric_card(r2[0], "Margin per order", fmt_inr(f["margin"].mean()),        "margin_per_order", sel_period, "#7D44CF")
    _metric_card(r2[1], "Repeat rate",      fmt_pct((per_cust >= 2).mean()),    "repeat_rate",      sel_period, "#00c0a3")
    _metric_card(r2[2], "On-time %",        fmt_pct(f["on_time"].mean()),       "on_time_pct",      sel_period, "#e06c75")

    st.caption(
        "Night store cost (week 9 onward) is split equally across each store-night's orders. "
        "Hour-band and group filters show a cost allocation. Every store-night had orders."
    )

    st.markdown("---")
    st.subheader("Charts")

    key = _period_key(f)
    night_mask = f["hour_band"] == "00-04 night"
    margin_nd  = pd.concat([
        f[night_mask].groupby(key)["margin"].mean().rename("Night (00-04)"),
        f[~night_mask].groupby(key)["margin"].mean().rename("Day (other hours)"),
    ], axis=1).sort_index()

    gmv_city = (
        f.groupby([key.rename("period"), "city"])["gmv"]
        .sum().reset_index()
        .pivot(index="period", columns="city", values="gmv")
        .fillna(0).sort_index()
    )
    ontime_city = (
        f.groupby([key.rename("period"), "city"])["on_time"]
        .mean().reset_index()
        .pivot(index="period", columns="city", values="on_time")
        .sort_index()
    )

    c1, c2 = st.columns(2)
    with c1:
        with st.container(border=True):
            st.subheader("Orders over time")
            _chart(sel_period[["orders"]].rename(columns={"orders": "Orders"}), color="#29b5e8")
    with c2:
        with st.container(border=True):
            st.subheader("Margin per order: night vs day")
            if margin_nd.dropna(how="all").empty:
                st.info("Not enough data for night vs day split.")
            else:
                _multi_chart(margin_nd)

    c3, c4 = st.columns(2)
    with c3:
        with st.container(border=True):
            st.subheader("On-time % by city")
            _multi_chart(ontime_city) if not ontime_city.empty else st.info("No data.")
    with c4:
        with st.container(border=True):
            st.subheader("GMV by city")
            _multi_chart(gmv_city) if not gmv_city.empty else st.info("No data.")

    st.markdown("---")
    st.subheader("Drill-down: city → store → orders")

    def _summary_table(df: pd.DataFrame, by: str) -> pd.DataFrame:
        t = df.groupby(by).agg(
            orders=("order_id", "size"),
            gmv=("gmv", "sum"),
            aov=("gmv", "mean"),
            margin_per_order=("margin", "mean"),
            on_time_pct=("on_time", "mean"),
        )
        def _rep(sub):
            per = sub.groupby("customer_id").size()
            return (per >= 2).mean() if len(per) > 0 else float("nan")
        t["repeat_rate"] = df.groupby(by).apply(_rep)
        t = t.round(3)
        t["gmv"]              = t["gmv"].map(fmt_inr)
        t["aov"]              = t["aov"].map(lambda v: f"₹{v:.2f}")
        t["margin_per_order"] = t["margin_per_order"].map(lambda v: f"₹{v:.2f}")
        t["on_time_pct"]      = t["on_time_pct"].map(fmt_pct)
        t["repeat_rate"]      = t["repeat_rate"].map(fmt_pct)
        return t

    st.markdown("**By city**")
    st.dataframe(_summary_table(f, "city"), width="stretch")

    sel_city = st.selectbox("Select a city", sorted(f["city"].unique()))
    f_city   = f[f["city"] == sel_city]
    st.markdown(f"**Stores in {sel_city}**")
    st.dataframe(_summary_table(f_city, "store_id"), width="stretch")

    sel_store = st.selectbox("Select a store", sorted(f_city["store_id"].unique()))
    f_store   = f_city[f_city["store_id"] == sel_store].sort_values("created_at_ist", ascending=False)
    st.markdown(f"**Orders — store {sel_store}** (latest 500)")
    st.dataframe(
        f_store[["order_id", "created_at_ist", "customer_id", "city",
                 "gmv", "margin", "hour_band", "on_time", "grp"]].head(500),
        hide_index=True, width="stretch",
    )

    st.markdown("---")
    with st.expander("Filtered summary table and CSV download"):
        cols = ["order_id", "created_at_ist", "customer_id", "city",
                "store_id", "gmv", "margin", "hour_band", "on_time", "grp", "week"]
        summary_df = f[cols].copy()
        st.dataframe(summary_df, width="stretch", hide_index=True)
        st.download_button(
            label="Download filtered data as CSV",
            data=summary_df.to_csv(index=False).encode("utf-8"),
            file_name="zippto_filtered.csv",
            mime="text/csv",
        )

# ═══════════════════════════════════════════════════════════════════════════════
with tab_ml:
    st.subheader("ML — Uplift & Forecast")

    # ── Uplift numbers ────────────────────────────────────────────────────────
    @st.cache_data(show_spinner=False)
    def _load_uplift_numbers():
        db = ROOT / "data" / "zippto.duckdb"
        with duckdb.connect(str(db)) as con:
            con.execute((ROOT / "sql" / "04_margin.sql").read_text(encoding="utf-8"))
            return con.execute("""
                WITH g AS (
                    SELECT e.experiment_group,
                           count(o.order_id) / count(DISTINCT e.customer_id) AS per_user
                    FROM experiment e
                    LEFT JOIN orders_clean o
                      ON o.customer_id = e.customer_id AND o.is_night AND o.since_launch
                    GROUP BY 1)
                SELECT round(f.per_user,4), round(c.per_user,4),
                       round(100*(f.per_user/c.per_user-1),2)
                FROM g f, g c
                WHERE f.experiment_group='free_delivery'
                  AND c.experiment_group='control'
            """).fetchone()

    free_pu, ctrl_pu, lift_pct = _load_uplift_numbers()

    st.markdown("### Experiment lift")
    col_a, col_b, col_c = st.columns(3)
    with col_a:
        with st.container(border=True):
            st.metric("Night orders/user — free", f"{free_pu:.4f}")
    with col_b:
        with st.container(border=True):
            st.metric("Night orders/user — control", f"{ctrl_pu:.4f}")
    with col_c:
        with st.container(border=True):
            st.metric("Lift (free vs control)", f"{lift_pct:.2f}%")

    UPLIFT_PNG = ROOT / "report" / "uplift_qini.png"
    if UPLIFT_PNG.exists():
        st.image(str(UPLIFT_PNG), caption="Qini curve — uplift model", width="stretch")

    UPLIFT_MD = ROOT / "report" / "uplift.md"
    if UPLIFT_MD.exists():
        with st.expander("Uplift model details"):
            st.markdown(UPLIFT_MD.read_text(encoding="utf-8"))

    st.markdown(
        "The lift decayed from ~37% (week 9) to ~0% (week 16), suggesting novelty rather than habit. "
        "An uplift model would target only persuadable users. "
        "No individual-level model has been trained yet — a small holdout test is recommended first."
    )

    # ── Forecast ──────────────────────────────────────────────────────────────
    st.markdown("---")
    st.markdown("### 4-week night order forecast")

    FORECAST_CSV = ROOT / "report" / "forecast.csv"
    FORECAST_MD  = ROOT / "report" / "forecast.md"

    if FORECAST_CSV.exists():
        fc = pd.read_csv(FORECAST_CSV, parse_dates=["date"])
        fc_cities = sorted(fc["city"].unique())
        sel_fc_city = st.selectbox("City", fc_cities, key="fc_city")
        city_fc = fc[fc["city"] == sel_fc_city].set_index("date")

        actual   = city_fc[city_fc["type"] == "Actual"][["orders"]].rename(columns={"orders": "Actual"})
        forecast = city_fc[city_fc["type"] == "Forecast"][["orders"]].rename(columns={"orders": "Forecast"})
        combined = pd.concat([actual, forecast], axis=1).sort_index()

        with st.container(border=True):
            st.markdown(f"**Night orders — {sel_fc_city}** (Actual + 28-day forecast)")
            st.line_chart(combined, height=300)

        if FORECAST_MD.exists():
            with st.expander("Forecast methodology and accuracy"):
                st.markdown(FORECAST_MD.read_text(encoding="utf-8"))
    else:
        st.info("Run `python forecast.py` to generate report/forecast.csv.")

# ═══════════════════════════════════════════════════════════════════════════════
with tab_ask:
    st.subheader("Ask the data")
    st.caption(
        "Ask a question in plain English. The model writes SQL, runs it against the live database, "
        "and returns a plain-English answer with the query shown below."
    )

    # Load API key from Streamlit secrets or environment
    import os
    try:
        api_key = st.secrets.get("LLM_API_KEY", "")
    except FileNotFoundError:  # no secrets file at all
        api_key = ""
    if not api_key:
        api_key = os.environ.get("LLM_API_KEY", "")

    if not api_key:
        st.warning(
            "No API key found. Add `LLM_API_KEY` to your Streamlit secrets "
            "(Settings → Secrets on Streamlit Cloud, or `.streamlit/secrets.toml` locally)."
        )
    else:
        question = st.text_input(
            "Question",
            placeholder="e.g. What is the average margin per order for night orders in Bengaluru?",
        )
        if st.button("Ask", disabled=not question):
            with st.spinner("Querying…"):
                try:
                    sys.path.insert(0, str(ROOT))
                    from ask import ask as _ask, _extract_sql, _chat, _SYSTEM
                    import re

                    # Run ask() but also capture the SQL for display
                    messages = [
                        {"role": "system", "content": _SYSTEM},
                        {"role": "user",   "content": question},
                    ]
                    first_reply = _chat(messages)
                    sql_shown   = _extract_sql(first_reply)

                    answer = _ask(question)
                    st.markdown("**Answer**")
                    st.write(answer)

                    if sql_shown:
                        with st.expander("SQL used"):
                            st.code(sql_shown, language="sql")
                except Exception as e:
                    st.error(f"Error: {e}")
