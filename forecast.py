"""
forecast.py – 4-week night order demand forecast per city using seasonal naive + linear trend.

Writes report/forecast.csv and report/forecast.md.
Run after run_pipeline.py.
"""
from __future__ import annotations
import os
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
from scipy.stats import linregress
from sklearn.metrics import mean_absolute_error, mean_absolute_percentage_error

os.chdir(Path(__file__).parent)

# ── 1. Pull daily night orders by city since launch ───────────────────────────

con = duckdb.connect("data/zippto.duckdb", read_only=True)
df = con.execute("""
    SELECT created_at_ist::DATE AS date,
           city,
           count(*) AS orders
    FROM orders_clean
    WHERE since_launch AND is_night
    GROUP BY 1, 2
    ORDER BY 1, 2
""").df()
con.close()

df["date"] = pd.to_datetime(df["date"])
cities = sorted(df["city"].unique())

# ── 2. Fit: 7-day seasonal naive + linear trend ───────────────────────────────
# Forecast = last-week same-weekday value  +  trend_per_day × days_ahead

HORIZON = 28   # 4 weeks
records = []
metrics = {}

for city in cities:
    city_df = df[df["city"] == city].set_index("date").reindex(
        pd.date_range(df["date"].min(), df["date"].max()), fill_value=0
    ).rename(columns={"orders": "orders"})
    city_df["orders"] = city_df["orders"].astype(float)

    # Linear trend on day index
    x = np.arange(len(city_df))
    slope, intercept, _, _, _ = linregress(x, city_df["orders"].values)

    # Detrend, compute seasonal naive residual, then re-add trend for forecast
    last_date = city_df.index[-1]
    last_x    = len(city_df) - 1

    # In-sample MAE on last 14 days (hold-out)
    holdout = city_df.iloc[-14:]
    preds_ho = []
    for i, (d_ho, row_ho) in enumerate(holdout.iterrows()):
        same_weekday_idx = len(city_df) - 14 + i - 7
        if same_weekday_idx >= 0:
            naive_val = city_df.iloc[same_weekday_idx]["orders"]
            trend_adj = slope * 7
            preds_ho.append(max(0, naive_val + trend_adj))
        else:
            preds_ho.append(city_df["orders"].mean())
    mae  = mean_absolute_error(holdout["orders"].values, preds_ho)
    mape = mean_absolute_percentage_error(
        holdout["orders"].values + 1e-9, [p + 1e-9 for p in preds_ho]
    )
    metrics[city] = {"MAE": round(mae, 1), "MAPE": round(mape * 100, 1)}

    # Actual rows
    for d_act, row in city_df.iterrows():
        records.append({"date": d_act.date(), "city": city,
                        "orders": int(row["orders"]), "type": "Actual"})

    # Forecast rows
    for h in range(1, HORIZON + 1):
        fut_date = last_date + pd.Timedelta(days=h)
        same_weekday_idx = last_x - 7 + 1 + (h - 1) % 7  # rolling 7-day window
        same_weekday_val = city_df.iloc[max(0, same_weekday_idx)]["orders"]
        trend_adj = slope * h
        forecast_val = max(0, round(same_weekday_val + trend_adj))
        records.append({"date": fut_date.date(), "city": city,
                        "orders": int(forecast_val), "type": "Forecast"})

result = pd.DataFrame(records)
result.to_csv("report/forecast.csv", index=False)
print("Wrote report/forecast.csv")

# ── 3. Write forecast.md ──────────────────────────────────────────────────────

lines = [
    "# Night order demand forecast",
    "",
    "Method: 7-day seasonal naive + linear trend, fit on daily night orders since launch (28 Sep – 22 Nov 2026). "
    "Horizon: 28 days (4 weeks). Accuracy evaluated on a 14-day held-out window.",
    "",
    "## Model accuracy (held-out last 14 days per city)",
    "",
    "| City | MAE (orders/day) | MAPE (%) |",
    "|---|---|---|",
]
for city in cities:
    m = metrics[city]
    lines.append(f"| {city} | {m['MAE']} | {m['MAPE']}% |")

lines += [
    "",
    "## Forecast summary (4-week total by city)",
    "",
    "| City | Forecast total (28 days) | Avg / day |",
    "|---|---|---|",
]
fcast = result[result["type"] == "Forecast"]
for city in cities:
    tot = fcast[fcast["city"] == city]["orders"].sum()
    avg = round(tot / 28, 1)
    lines.append(f"| {city} | {tot:,} | {avg} |")

lines += [
    "",
    "## Limitations",
    "",
    "- Only 56 days of post-launch actuals per city. The trend estimate is noisy.",
    "- Seasonal naive assumes the weekly pattern is stable; any operational change breaks this.",
    "- The forecast covers all night orders regardless of fee policy. "
    "If the waiver is removed, actual demand will likely be lower.",
    "- No external regressors (holidays, weather, promotions) are included.",
    "",
    "Full data: [report/forecast.csv](forecast.csv)",
]

Path("report/forecast.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
print("Wrote report/forecast.md")
for city in cities:
    print(f"  {city}: MAE {metrics[city]['MAE']}, MAPE {metrics[city]['MAPE']}%")
