"""Experiment readout: writes report/experiment.md. Run after run_pipeline.py."""
import os
from pathlib import Path
import duckdb, numpy as np, pandas as pd
from scipy import stats

os.chdir(Path(__file__).parent)
con = duckdb.connect("data/zippto.duckdb")
e = con.sql("SELECT e.customer_id, e.experiment_group g, c.city, c.signup_date FROM experiment e LEFT JOIN customers c USING (customer_id)").df().set_index("customer_id")
o = con.sql("SELECT * FROM order_margin").df()
post, pre = o[o.since_launch], o[~o.since_launch]
night = post[post.is_night]
F, C = "free_delivery", "control"
def per_user(s): return s.reindex(e.index).fillna(0)
def split(s): return s[e.g == F].dropna(), s[e.g == C].dropna()
def row(name, s):
    a, b = split(s); d = a.mean() - b.mean()
    h = 1.96 * np.sqrt(a.var() / len(a) + b.var() / len(b))
    return f"| {name} | {a.mean():.4f} | {b.mean():.4f} | {d:+.4f} | {d-h:+.4f} to {d+h:+.4f} | {stats.ttest_ind(a, b, equal_var=False).pvalue:.3g} |"
def ratio(y, n):  # per-order metric, standard error clustered by customer
    r = y.sum() / n.sum()
    return r, (y - r * n).var() / (len(n) * n.mean() ** 2)
def ratio_row(name, y):
    n = per_user(night.groupby("customer_id").size())
    (a, va), (b, vb) = [ratio(y[e.g == g], n[e.g == g]) for g in (F, C)]
    d, se = a - b, np.sqrt(va + vb)
    return f"| {name} | {a:.2f} | {b:.2f} | {d:+.2f} | {d-1.96*se:+.2f} to {d+1.96*se:+.2f} | {2*stats.norm.sf(abs(d/se)):.3g} |"

nk = night.groupby("customer_id")
head = ["| Metric | Free | Control | Difference | 95% CI | p |", "|---|---|---|---|---|---|"]
sizes = e.g.value_counts()
out = ["# Experiment: free night delivery vs control", "", "## Balance checks",
       f"Group sizes {sizes[F]:,} / {sizes[C]:,}, chi-square p = {stats.chisquare(sizes).pvalue:.3f}. "
       f"City mix chi-square p = {stats.chi2_contingency(pd.crosstab(e.city, e.g)).pvalue:.3f}.", "", *head,
       row("Pre-launch orders per user", per_user(pre.groupby("customer_id").size())),
       row("Pre-launch spend per user", per_user(pre.groupby("customer_id").gmv.sum())),
       "", "## Effects since launch", "", *head,
       row("Night conversion", (per_user(nk.size()) > 0).astype(float)),
       row("Night orders per user", per_user(nk.size())),
       ratio_row("Night AOV", per_user(nk.gmv.sum())),
       ratio_row("Night margin per order, before store cost", per_user(nk.margin_before_store.sum())),
       row("Night margin per user, before store cost", per_user(nk.margin_before_store.sum())),
       row("All margin per user, before store cost", per_user(post.groupby("customer_id").margin_before_store.sum())),
       row("Day orders per user", per_user(post[~post.is_night].groupby("customer_id").size())),
       "", "## Novelty: weekly lift in night orders per user", "", "| Week | Lift % | 95% CI |", "|---|---|---|"]
week = (night.created_at_ist - pd.Timestamp("2026-08-03")).dt.days // 7 + 1
for w, x in night.groupby(week):
    a, b = split(per_user(x.groupby("customer_id").size()))
    r = a.mean() / b.mean()
    se = np.sqrt(a.var() / (len(a) * a.mean() ** 2) + b.var() / (len(b) * b.mean() ** 2))
    out.append(f"| {w} | {100*(r-1):+.1f} | {100*(r*np.exp(-1.96*se)-1):+.1f} to {100*(r*np.exp(1.96*se)-1):+.1f} |")

cost = con.sql("SELECT city, sum(store_cost) c FROM night_store_cost GROUP BY city").df().set_index("city").c
ctl = night[night.customer_id.map(e.g) == C]
out += ["", "## Projection: everyone pays the night fee",
        "Assumes every user orders like the control group in their city, with unchanged store cost. This is a projection, not a measurement.",
        "", "| City | Night margin per order |", "|---|---|"]
tm = to = 0
for city, x in ctl.groupby("city"):
    scale = (e.city == city).sum() / ((e.city == city) & (e.g == C)).sum()
    m, n = x.margin_before_store.sum() * scale, len(x) * scale
    tm, to = tm + m, to + n
    out.append(f"| {city} | {(m - cost[city]) / n:.2f} |")
out += [f"| All | {(tm - cost.sum()) / to:.2f} |", "", "## Why this could be wrong",
        "- Only 8 weeks, and the lift is fading, so the average overstates the long-run effect.",
        "- Both groups share stores and riders, so one group can affect the other's delivery times.",
        "- Several metrics and weeks are tested without correction.",
        "- Night delivery itself was not randomised, only the fee waiver."]
Path("report/experiment.md").write_text("\n".join(out) + "\n", encoding="utf-8")
print("\n".join(out))
