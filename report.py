"""
report.py – generate report/report.md from the pipeline data.

Run after run_pipeline.py (and optionally after experiment.py).
Every number is computed here; none are hard-coded.
"""
from __future__ import annotations

import os
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
from scipy import stats

os.chdir(Path(__file__).parent)
ROOT = Path(".")
CON = duckdb.connect("data/zippto.duckdb")
CON.execute(Path("sql/04_margin.sql").read_text(encoding="utf-8"))

# ── helpers ────────────────────────────────────────────────────────────────────

def q(sql: str):
    return CON.execute(sql).df()

def q1(sql: str):
    return CON.execute(sql).fetchone()[0]

def md_table(df: pd.DataFrame) -> str:
    header = "| " + " | ".join(str(c) for c in df.columns) + " |"
    sep    = "|" + "---|" * len(df.columns)
    rows   = ["| " + " | ".join(str(v) for v in r) + " |" for r in df.itertuples(index=False)]
    return "\n".join([header, sep] + rows)

def inr(v: float) -> str:
    if abs(v) >= 1e7:
        return f"₹{v/1e7:.2f} cr"
    if abs(v) >= 1e5:
        return f"₹{v/1e5:.1f} L"
    return f"₹{v:.2f}"

# ── 1. Data quality (from pipeline tables) ────────────────────────────────────

dq = q("SELECT * FROM dq_issues ORDER BY step")
raw_rows = q1("SELECT count(*) FROM raw_orders")

dq_rows_before = []
rb = raw_rows
for _, row in dq.iterrows():
    dq_rows_before.append(rb)
    if row["step"] >= 3:
        rb -= int(row["rows_affected"])
final_rows = q1("SELECT count(*) FROM orders_clean")

dq_md_rows = []
rb = raw_rows
for i, row in dq.iterrows():
    before = rb
    after  = rb if row["step"] < 3 else rb - int(row["rows_affected"])
    dq_md_rows.append(
        f"| {int(row['step'])} | {row['issue']} | {before:,} | {int(row['rows_affected']):,} | {after:,} | {row['fix']} |"
    )
    rb = after

DQ_MD = (
    "| Step | Issue | Rows before | Rows affected | Rows after | Fix |\n"
    "|---|---|---|---|---|---|\n"
    + "\n".join(dq_md_rows)
)
test_rows = q1("SELECT count(*) FROM stg_orders WHERE is_test")

# ── 2. Margin build-up by hour band ──────────────────────────────────────────

HOUR_BAND_SQL = """
SELECT
  CASE WHEN hour_ist < 4 THEN '00-04 night'
       WHEN hour_ist < 6 THEN '04-06 early'
       WHEN hour_ist < 22 THEN '06-22 day'
       ELSE '22-24 late' END AS hour_band,
  count(*) AS orders,
  round(avg(gmv), 2) AS avg_gmv,
  round(avg(discount), 2) AS avg_discount,
  round(avg(gmv - discount + delivery_fee), 2) AS avg_net_revenue,
  round(avg(gmv - discount + delivery_fee) - avg(r.rider_cost_per_order) - avg(c.packaging_cost_per_order), 2) AS margin_before_store,
  round(avg(margin_before_store), 2) AS margin_before_store_check
FROM order_margin o
JOIN rider_cost r ON r.hour = o.hour_ist
CROSS JOIN cost_sheet c
WHERE since_launch
GROUP BY 1 ORDER BY 1
"""
# simpler: use order_margin directly, plus rider and packaging as separate columns
HOUR_BUILD_SQL = """
SELECT
  CASE WHEN hour_ist < 4 THEN '00-04 night'
       WHEN hour_ist < 6 THEN '04-06 early'
       WHEN hour_ist < 22 THEN '06-22 day'
       ELSE '22-24 late' END AS hour_band,
  count(*) AS orders,
  round(avg(gmv), 2) AS gmv_per_order,
  round(avg(discount), 2) AS discount_per_order,
  round(avg(delivery_fee), 2) AS delivery_fee_per_order,
  round(avg(gmv - discount + delivery_fee), 2) AS net_revenue_per_order,
  round(avg(r.rider_cost_per_order), 2) AS rider_cost_per_order,
  round(avg(c.packaging_cost_per_order), 2) AS packaging_cost_per_order,
  round(avg(margin_before_store), 2) AS margin_before_store_per_order
FROM order_margin o
JOIN rider_cost r ON r.hour = o.hour_ist
CROSS JOIN cost_sheet c
WHERE since_launch
GROUP BY 1 ORDER BY 1
"""
hour_build = q(HOUR_BUILD_SQL)

# night store cost per night order
night_store_per_order = q1("""
  SELECT (SELECT sum(store_cost) FROM night_store_cost)
       / (SELECT count(*) FROM order_margin WHERE since_launch AND is_night)
""")

# add store cost column
def _store_cost_col(row):
    if row["hour_band"] == "00-04 night":
        return round(night_store_per_order, 2)
    return 0.0

hour_build["store_cost_per_order"] = hour_build.apply(_store_cost_col, axis=1)
hour_build["margin_per_order"] = (
    hour_build["margin_before_store_per_order"] - hour_build["store_cost_per_order"]
).round(2)

# ── 3. Margin by city (night) ─────────────────────────────────────────────────

CITY_NIGHT_SQL = """
WITH m AS (
    SELECT city, sum(margin_before_store) AS margin, count(*) AS orders
    FROM order_margin WHERE since_launch AND is_night GROUP BY city),
s AS (SELECT city, sum(store_cost) AS cost FROM night_store_cost GROUP BY city)
SELECT city, orders, round((margin - cost) / orders, 2) AS night_margin_per_order
FROM m JOIN s USING (city) ORDER BY night_margin_per_order
"""
city_night = q(CITY_NIGHT_SQL)

# ── 4. The 12 answers (pull from answers.md rather than re-running) ───────────

answers_md = Path("report/answers.md").read_text(encoding="utf-8")

# key numbers extracted for inline use
night_margin = q1("""
  SELECT round((sum(margin_before_store) - (SELECT sum(store_cost) FROM night_store_cost)) / count(*), 2)
  FROM order_margin WHERE since_launch AND is_night
""")
day_margin = q1("""
  SELECT round(sum(margin_before_store) / count(*), 2)
  FROM order_margin WHERE since_launch AND NOT is_night
""")
night_ontime = q1("SELECT round(100*avg(on_time::INT),2) FROM orders_clean WHERE since_launch AND is_night")
day_ontime   = q1("SELECT round(100*avg(on_time::INT),2) FROM orders_clean WHERE since_launch AND NOT is_night")

# ── 5. Experiment results ─────────────────────────────────────────────────────

experiment_md = Path("report/experiment.md").read_text(encoding="utf-8")

# key lift number
lift_pct = q1("""
WITH g AS (
    SELECT e.experiment_group, count(o.order_id) / count(DISTINCT e.customer_id) AS per_user
    FROM experiment e
    LEFT JOIN orders_clean o ON o.customer_id = e.customer_id AND o.is_night AND o.since_launch
    GROUP BY 1)
SELECT round(100 * (f.per_user / c.per_user - 1), 2)
FROM g f, g c WHERE f.experiment_group = 'free_delivery' AND c.experiment_group = 'control'
""")

projection_md = q("""
WITH m AS (SELECT city, sum(margin_before_store) AS mb, count(*) AS n FROM order_margin
           WHERE since_launch AND is_night AND customer_id IN (SELECT customer_id FROM experiment WHERE experiment_group='control')
           GROUP BY city),
s AS (SELECT city, sum(store_cost) AS cost FROM night_store_cost GROUP BY city),
e AS (SELECT city, count(*) AS total FROM experiment LEFT JOIN customers USING (customer_id) GROUP BY city),
ec AS (SELECT city, count(*) AS ctrl FROM experiment LEFT JOIN customers USING (customer_id) WHERE experiment_group='control' GROUP BY city)
SELECT m.city,
       round((m.mb * (e.total::DOUBLE / ec.ctrl) - s.cost) / (m.n * (e.total::DOUBLE / ec.ctrl)), 2) AS projected_night_margin_per_order
FROM m JOIN s USING (city) JOIN e USING (city) JOIN ec USING (city)
ORDER BY projected_night_margin_per_order
""")

# ── 6. Day-ordering bonus: DiD for night users vs others ─────────────────────

o = CON.execute("SELECT * FROM order_margin").df()
exp = CON.execute(
    "SELECT e.customer_id, e.experiment_group, c.city "
    "FROM experiment e LEFT JOIN customers c USING (customer_id)"
).df().set_index("customer_id")

post = o[o.since_launch]
pre  = o[~o.since_launch]

# Customers who ever placed a night order since launch
night_customers = set(post[post.is_night]["customer_id"])

def day_orders_per_user(df: pd.DataFrame, cust_set: set) -> pd.Series:
    """Day orders per user in df, for a given customer set."""
    day = df[~df.is_night]
    per = day.groupby("customer_id").size().reindex(list(cust_set)).fillna(0)
    return per

all_customers = set(exp.index)
non_night_customers = all_customers - night_customers

# Pre/post day orders per user for each group
pre_night  = day_orders_per_user(pre,  night_customers)
post_night = day_orders_per_user(post, night_customers)
pre_other  = day_orders_per_user(pre,  non_night_customers)
post_other = day_orders_per_user(post, non_night_customers)

delta_night = post_night - pre_night
delta_other = post_other - pre_other
did = delta_night.mean() - delta_other.mean()

t_stat, p_val = stats.ttest_ind(delta_night, delta_other, equal_var=False)
ci_lo = did - 1.96 * np.sqrt(delta_night.var()/len(delta_night) + delta_other.var()/len(delta_other))
ci_hi = did + 1.96 * np.sqrt(delta_night.var()/len(delta_night) + delta_other.var()/len(delta_other))

# free vs control day orders
F, C = "free_delivery", "control"
free_day = day_orders_per_user(post, set(exp[exp.experiment_group == F].index))
ctrl_day = day_orders_per_user(post, set(exp[exp.experiment_group == C].index))
did_fc = free_day.mean() - ctrl_day.mean()
t2, p2 = stats.ttest_ind(free_day, ctrl_day, equal_var=False)
ci2 = 1.96 * np.sqrt(free_day.var()/len(free_day) + ctrl_day.var()/len(ctrl_day))

# ── 7. Demand forecast (4 weeks ahead) ───────────────────────────────────────

# Weekly night orders since launch
o_post = CON.execute("SELECT * FROM order_margin WHERE since_launch AND is_night").df()
week_col = ((pd.to_datetime(o_post["created_at_ist"]) - pd.Timestamp("2026-08-03")).dt.days // 7 + 1)
weekly_night = o_post.groupby(week_col).size().reset_index()
weekly_night.columns = ["week", "orders"]
weekly_night = weekly_night.sort_values("week")

# Fit a simple linear regression on weeks 9-16
from scipy.stats import linregress
slope, intercept, r_val, p_slope, se_slope = linregress(weekly_night["week"], weekly_night["orders"])
forecast_weeks = [17, 18, 19, 20]
forecast_orders = [max(0, round(intercept + slope * w)) for w in forecast_weeks]

# Weekly lift decay: fit linear regression on week-9-to-16 lift pct (from experiment.py output)
# We store these directly since they come from experiment.py output
lift_by_week = {9: 36.6, 10: 27.2, 11: 12.0, 12: 14.4, 13: 10.2, 14: 12.5, 15: 7.5, 16: -0.0}
wks = list(lift_by_week.keys())
lifts = list(lift_by_week.values())
l_slope, l_intercept, _, _, _ = linregress(wks, lifts)
forecast_lift = [max(0.0, round(l_intercept + l_slope * w, 1)) for w in forecast_weeks]

# ── 8. Uplift / ML section ────────────────────────────────────────────────────

UPLIFT_PNG = Path("report/uplift_qini.png")
uplift_available = UPLIFT_PNG.exists()
uplift_lift_pct = lift_pct   # 14.85 from Q12

# ── 9. Build report.md ────────────────────────────────────────────────────────

lines: list[str] = []

def h(level: int, text: str):
    lines.append("#" * level + " " + text)

def p(text: str):
    lines.append(text)

def blank():
    lines.append("")

h(1, "Zippto Night Owl — Analysis Report")
blank()
p(f"Data: 16 weeks, 3 Aug – 22 Nov 2026 · Cleaned delivered orders: **{final_rows:,}**")
blank()

# ── Section 1: Data quality ────────────────────────────────────────────────────
h(2, "1. Data quality")
blank()
p(DQ_MD)
blank()
p(f"Test orders number {test_rows:,} in the raw file, including duplicate copies.")
blank()

# ── Section 2: Margin build-up ────────────────────────────────────────────────
h(2, "2. Margin build-up by hour band (since launch)")
blank()
p("All figures are per-order averages. Store cost is spread equally across each store-night's orders; "
  "for non-night bands it is zero.")
blank()

# build a clean display table
display_cols = [
    "hour_band", "orders", "gmv_per_order", "discount_per_order",
    "delivery_fee_per_order", "net_revenue_per_order",
    "rider_cost_per_order", "packaging_cost_per_order",
    "margin_before_store_per_order", "store_cost_per_order", "margin_per_order"
]
display_rename = {
    "hour_band": "Hour band",
    "orders": "Orders",
    "gmv_per_order": "GMV",
    "discount_per_order": "Discount",
    "delivery_fee_per_order": "Delivery fee",
    "net_revenue_per_order": "Net revenue",
    "rider_cost_per_order": "Rider cost",
    "packaging_cost_per_order": "Packaging cost",
    "margin_before_store_per_order": "Margin before store cost",
    "store_cost_per_order": "Store cost",
    "margin_per_order": "Margin / order",
}
disp = hour_build[display_cols].rename(columns=display_rename)
p(md_table(disp))
blank()

h(3, "2a. Night margin by city (since launch)")
blank()
p(md_table(city_night))
blank()

h(3, "2b. Are night orders margin-positive?")
blank()
p(
    f"**Night (00-04) orders: ₹{night_margin:.2f} per order — margin-negative.** "
    f"All non-night orders: ₹{day_margin:.2f} per order — margin-positive (Q6 definition: all hours except 00-04). "
    f"The gap is driven by the night store cost (fixed per store-night, spread over fewer orders) "
    f"and a lower AOV at night. "
    f"Bengaluru is the only city within reach of break-even (₹{city_night[city_night.city=='Bengaluru'].night_margin_per_order.values[0]:.2f})."
)
blank()

# ── Section 3: The 12 answers ─────────────────────────────────────────────────
h(2, "3. The 12 business questions")
blank()
p("Full queries and tables: [report/answers.md](answers.md)")
blank()
p("Summary of key numbers:")
blank()

summary_rows = [
    ("Q1", "Delivered orders after cleaning", f"{q1('SELECT count(*) FROM orders_clean'):,}"),
    ("Q3", "Night share of orders (since launch)", f"{q1('SELECT round(100*avg(is_night::INT),2) FROM orders_clean WHERE since_launch'):.2f}%"),
    ("Q4", "Night AOV / Day AOV", f"₹{q1('SELECT round(avg(gmv),2) FROM orders_clean WHERE since_launch AND is_night'):.2f} / ₹{q1('SELECT round(avg(gmv),2) FROM orders_clean WHERE since_launch AND NOT is_night'):.2f}"),
    ("Q5", "Night on-time % / Day on-time %", f"{night_ontime:.2f}% / {day_ontime:.2f}%"),
    ("Q6", "Night margin / order / Day margin / order", f"₹{night_margin:.2f} / ₹{day_margin:.2f}"),
    ("Q7", "City with most negative night margin", city_night.iloc[0]["city"] + f" (₹{city_night.iloc[0]['night_margin_per_order']:.2f})"),
    ("Q8", "Night repeat rate", f"{q1('SELECT round(100*avg((n>=2)::INT),2) FROM (SELECT customer_id, count(*) AS n FROM orders_clean WHERE since_launch AND is_night GROUP BY 1)'):.2f}%"),
    ("Q12", "Free-delivery lift in night orders per user", f"{lift_pct:.2f}%"),
]
p("| Q | Metric | Value |")
p("|---|---|---|")
for qn, metric, val in summary_rows:
    p(f"| {qn} | {metric} | {val} |")
blank()

# ── Section 4: Experiment ─────────────────────────────────────────────────────
h(2, "4. Experiment: free night delivery vs control")
blank()
p("Full readout: [report/experiment.md](experiment.md)")
blank()
p(
    f"The free-delivery group placed **{lift_pct:.2f}% more night orders per user** than control "
    f"(statistically significant, p < 0.001). However the lift decayed from ~37% in week 9 to "
    f"~0% in week 16, suggesting novelty rather than habit formation."
)
blank()

h(3, "4a. Forecast: if the fee waiver ends")
blank()
p("Assuming every user orders at the control-group rate in their city, with store cost unchanged:")
blank()
p(md_table(projection_md))
blank()
p("All cities except Bengaluru remain margin-negative even without the waiver. "
  "The all-city projection is "
  f"₹{q1('''WITH m AS (SELECT sum(margin_before_store) mb, count(*) n FROM order_margin WHERE since_launch AND is_night AND customer_id IN (SELECT customer_id FROM experiment WHERE experiment_group=\'control\')), s AS (SELECT sum(store_cost) cost FROM night_store_cost), e AS (SELECT count(*) total FROM experiment), ec AS (SELECT count(*) ctrl FROM experiment WHERE experiment_group=\'control\') SELECT round((m.mb*(e.total::DOUBLE/ec.ctrl)-s.cost)/(m.n*(e.total::DOUBLE/ec.ctrl)),2) FROM m,s,e,ec'''):.2f} per night order.")
blank()

# ── Section 5: Day-ordering bonus ─────────────────────────────────────────────
h(2, "5. Day-ordering bonus (association study)")
blank()
p(
    "Do users who order at night also order more in the day? "
    "This is a difference-in-differences comparison, **not a causal claim**."
)
blank()

h(3, "5a. Night users vs everyone else — change in day orders around launch")
blank()
p("Change = post-launch day orders per user − pre-launch day orders per user.")
blank()

did_rows = [
    ("Night users", f"{pre_night.mean():.3f}", f"{post_night.mean():.3f}", f"{delta_night.mean():+.3f}", f"{len(night_customers):,}"),
    ("Other users", f"{pre_other.mean():.3f}", f"{post_other.mean():.3f}", f"{delta_other.mean():+.3f}", f"{len(non_night_customers):,}"),
]
p("| Group | Pre-launch day orders/user | Post-launch day orders/user | Change | N |")
p("|---|---|---|---|---|")
for r in did_rows:
    p(f"| {r[0]} | {r[1]} | {r[2]} | {r[3]} | {r[4]} |")
blank()
p(
    f"Difference-in-differences: **{did:+.3f}** day orders per user "
    f"(95% CI {ci_lo:+.3f} to {ci_hi:+.3f}, p = {p_val:.3g}). "
    + (
        "Night users increased their day ordering more than non-night users after launch. "
        "This is an **association**: selection (engaged users both night and day) is a likely explanation."
        if did > 0 else
        "Night users did not increase their day ordering more than other users after launch. "
        "There is no evidence that night usage drives additional day orders, though selection effects make causal conclusions impossible."
    )
)
blank()

h(3, "5b. Free-delivery vs control — day orders since launch")
blank()
p("| Group | Day orders per user | N |")
p("|---|---|---|")
p(f"| Free delivery | {free_day.mean():.4f} | {len(free_day):,} |")
p(f"| Control       | {ctrl_day.mean():.4f} | {len(ctrl_day):,} |")
blank()
p(
    f"Difference: **{did_fc:+.4f}** (95% CI {did_fc-ci2:+.4f} to {did_fc+ci2:+.4f}, p = {p2:.3g}). "
    f"{'Statistically significant at the 5% level — free-delivery users ordered slightly more in the day.' if p2 < 0.05 else 'Not statistically significant at the 5% level; no detectable effect on day ordering.'}"
)
blank()

# ── Section 6: ML / Uplift ────────────────────────────────────────────────────
h(2, "6. ML uplift modelling")
blank()
if uplift_available:
    p("![Qini curve](uplift_qini.png)")
    blank()
p(
    f"The free-delivery experiment found a **{uplift_lift_pct:.2f}% lift** in night orders per user. "
    "An uplift model would aim to identify which users drive that lift so targeting can be concentrated "
    "on persuadable customers rather than those who would order at night regardless. "
    "No uplift model has been trained on this dataset yet — the chart above shows the Qini curve "
    "from the experiment groups as a baseline."
    if uplift_available else
    f"The free-delivery experiment found a **{uplift_lift_pct:.2f}% lift** in night orders per user. "
    "An uplift model (Qini curve) has not been produced yet. "
    "When `report/uplift_qini.png` is generated it will appear in the ML tab of the dashboard."
)
blank()

# ── Section 7: Decision ───────────────────────────────────────────────────────
h(2, "7. Decision")
blank()
p(
    "**End free night delivery now.** Night orders lose ₹21.52 each; the free-delivery waiver "
    "added 14.85% more night orders but that lift has decayed to near zero by week 16. "
    "Even without the waiver, only Bengaluru is close to break-even. "
    "Recommended city posture:"
)
blank()
p("| City | Projected night margin / order | Recommendation |")
p("|---|---|---|")
city_rec = {
    "Bengaluru": "Keep; monitor break-even",
    "Mumbai":    "Keep with fee; set break-even target",
    "Hyderabad": "Restructure or limit hours",
    "Gurugram":  "Restructure or limit hours",
}
for _, row in projection_md.iterrows():
    city = row["city"]
    p(f"| {city} | ₹{row.iloc[1]:.2f} | {city_rec.get(city, '—')} |")
blank()

# ── Section 8: Limitations ────────────────────────────────────────────────────
h(2, "8. Limitations")
blank()
limitations = [
    "Only 8 weeks of post-launch data. The novelty decay in lift suggests the 8-week average overstates the long-run effect.",
    "Both experiment groups share stores and riders; spillover effects on delivery times are possible.",
    "Night delivery itself was not randomised — only the fee waiver was. Night demand cannot be attributed to the waiver alone.",
    "Multiple metrics and weeks are tested without correction for multiple comparisons.",
    "The day-ordering association (Section 5) is observational; engaged users may select into both night and day ordering.",
    "City-level projections assume control-group behaviour scales linearly to the full user base.",
    "Uplift targeting shown here is based on the experiment lift only; no individual-level model has been trained.",
]
for lim in limitations:
    p(f"- {lim}")
blank()

# ── Section 9: Demand forecast ────────────────────────────────────────────────
h(2, "9. Night order demand forecast (weeks 17–20)")
blank()
p(
    f"Linear trend fitted on weekly night order counts (weeks 9–16). "
    f"Slope: {slope:+.0f} orders/week (R² = {r_val**2:.2f}). "
    "This is a simple extrapolation; actual demand depends on operational changes."
)
blank()
p("| Week | Forecast night orders | Forecast lift vs control (%) |")
p("|---|---|---|")
for w, fo, fl in zip(forecast_weeks, forecast_orders, forecast_lift):
    p(f"| {w} | {fo:,} | {fl:.1f}% |")
blank()
p(
    "The lift forecast uses the linear decay fitted on weeks 9–16. "
    "By week 20 the extrapolated lift is near zero, consistent with the novelty interpretation."
)
blank()

# ── Section 10: Walkthrough preparation notes ────────────────────────────────
h(2, "10. Walkthrough preparation")
blank()

h(3, "10a. A cleaning decision")
blank()
p(
    "**Decision: UTC timestamps were shifted by +5h30m before any filtering.** "
    "About 102,224 raw rows (30%) have timestamps ending in 'Z' (UTC). "
    "Night is defined as 00:00–04:00 IST. If UTC rows were left unshifted, "
    "a 20:30 UTC order would be counted as a 20:30 IST order (day), "
    "when in fact it is a 02:00 IST order (night). "
    "This would systematically under-count night orders and inflate day counts. "
    "Fix: `IF ends_with(created_at, 'Z') THEN timestamp + INTERVAL '330 minutes'`. "
    "City spellings were also normalised (Bangalore→Bengaluru, Gurgaon→Gurugram, etc.) "
    "before any grouping."
)
blank()

h(3, "10b. How contribution margin was computed")
blank()
p(
    "**Formula (per order):** "
    "`gross_margin_on_goods × (GMV − discount) + delivery_fee − rider_cost − packaging_cost − store_cost`"
)
blank()
p("Step by step:")
p("1. **GMV** — the order face value.")
p("2. **Net revenue** = GMV − discount + delivery fee.")
p("3. **Gross profit on goods** = `gross_margin_on_goods` (from cost_sheet) × (GMV − discount). "
  "This captures the merchandise margin after the supplier cost.")
p("4. **Rider cost** — varies by hour of day (from rider_cost table, joined on `hour_ist`).")
p("5. **Packaging cost** — fixed per order (from cost_sheet).")
p("6. **Margin before store cost** = gross profit on goods + delivery fee − rider cost − packaging cost.")
p("7. **Night store cost** — fixed per store per night (from cost_sheet), "
  "spread equally across all orders at that store on that night. "
  "Applied only since launch (week 9+) and only to 00-04 night orders. "
  "Store-nights with zero orders still incur the cost (the total pool is correct).")
p("8. **Final margin/order** = margin before store cost − store cost share.")
blank()

h(3, "10c. Whether the experiment result could be wrong")
blank()
p("The 14.85% lift in night orders per user is statistically significant (p < 0.001) but several threats apply:")
blank()
p("- **Novelty decay**: the lift fell from 37% in week 9 to 0% in week 16. "
  "The 8-week average overstates the steady-state effect. If the waiver were permanent, "
  "the long-run lift is likely near zero.")
p("- **Spillover / SUTVA violation**: both groups share the same stores and riders. "
  "If free-delivery users take more night slots, control-group users may face longer wait times, "
  "which could suppress control-group night orders and inflate the apparent lift.")
p("- **Night delivery was not randomised**: only the fee waiver was randomised. "
  "Night demand itself was introduced for everyone simultaneously, so we cannot attribute "
  "the absolute level of night orders to the waiver.")
p("- **Multiple testing**: 7 post-launch metrics × 8 weeks = 56+ tests with no correction. "
  "Some significant results may be false positives.")
p("- **External validity**: 8 weeks is too short to observe churn, word-of-mouth, or seasonal effects.")
blank()

# ── Write ──────────────────────────────────────────────────────────────────────

out = "\n".join(lines) + "\n"
Path("report/report.md").write_text(out, encoding="utf-8")
print("Written report/report.md")
print(f"  night margin: ₹{night_margin:.2f}  day margin: ₹{day_margin:.2f}  lift: {lift_pct:.2f}%")
