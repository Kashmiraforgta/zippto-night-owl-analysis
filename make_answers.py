"""Run the 12 questions on data/zippto.duckdb (after run_pipeline.py) and write report/answers.md."""
import os
from pathlib import Path
import duckdb

os.chdir(Path(__file__).parent)
con = duckdb.connect("data/zippto.duckdb")
con.execute(Path("sql/04_margin.sql").read_text(encoding="utf-8"))

S = "FROM orders_clean WHERE since_launch"
Q = [
 ("Delivered orders after cleaning", "SELECT count(*) AS orders FROM orders_clean"),
 ("Net GMV by city since launch, ranked", f"SELECT city, round(sum(gmv - refund_amount), 2) AS net_gmv {S} GROUP BY city ORDER BY net_gmv DESC"),
 ("Night share of orders (%)", f"SELECT round(100 * avg(is_night::INT), 2) AS night_share_pct {S}"),
 ("Average order value, night and day", f"SELECT is_night, round(avg(gmv), 2) AS aov {S} GROUP BY 1 ORDER BY 1 DESC"),
 ("On-time %, night and day", f"SELECT is_night, round(100 * avg(on_time::INT), 2) AS on_time_pct {S} GROUP BY 1 ORDER BY 1 DESC"),
 ("Contribution margin per order, night and day", """SELECT is_night,
    round((sum(margin_before_store) - CASE WHEN is_night THEN (SELECT sum(store_cost) FROM night_store_cost) ELSE 0 END) / count(*), 2) AS cm_per_order
FROM order_margin WHERE since_launch GROUP BY is_night ORDER BY is_night DESC"""),
 ("Night margin per order by city (first row is the most negative)", """WITH m AS (
    SELECT city, sum(margin_before_store) AS margin, count(*) AS orders
    FROM order_margin WHERE since_launch AND is_night GROUP BY city),
s AS (SELECT city, sum(store_cost) AS cost FROM night_store_cost GROUP BY city)
SELECT city, round((margin - cost) / orders, 2) AS cm_per_order
FROM m JOIN s USING (city) ORDER BY cm_per_order"""),
 ("Night repeat rate (%)", f"""SELECT round(100 * avg((n >= 2)::INT), 2) AS repeat_pct
FROM (SELECT customer_id, count(*) AS n {S} AND is_night GROUP BY 1)"""),
 ("Refund rate (% of GMV), night and day", f"SELECT is_night, round(100 * sum(refund_amount) / sum(gmv), 2) AS refund_pct {S} GROUP BY 1 ORDER BY 1 DESC"),
 ("Duplicate order rows removed", "SELECT (SELECT count(*) FROM stg_orders) - (SELECT count(*) FROM dedup_orders) AS duplicates"),
 ("Raw rows stamped in UTC", "SELECT count(*) AS utc_rows FROM raw_orders WHERE ends_with(created_at, 'Z')"),
 ("Night orders per assigned user, and lift", """WITH g AS (
    SELECT e.experiment_group, count(o.order_id) / count(DISTINCT e.customer_id) AS per_user
    FROM experiment e
    LEFT JOIN orders_clean o ON o.customer_id = e.customer_id AND o.is_night AND o.since_launch
    GROUP BY 1)
SELECT round(f.per_user, 4) AS free_delivery, round(c.per_user, 4) AS control,
       round(100 * (f.per_user / c.per_user - 1), 2) AS lift_pct
FROM g f, g c WHERE f.experiment_group = 'free_delivery' AND c.experiment_group = 'control'"""),
]

out = ["# The 12 questions", "",
       "Night = 00:00-04:00 IST. Since launch = from 28 Sep 2026 00:00 IST. Cleaned, delivered orders.",
       "Queries use the tables built by sql/01-04."]
for i, (title, sql) in enumerate(Q, 1):
    rel = con.sql(sql)
    cols, rows = rel.columns, rel.fetchall()
    out += ["", f"## Q{i}. {title}", "", "```sql", sql, "```", "",
            "| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    out += ["| " + " | ".join(str(v) for v in r) + " |" for r in rows]
    print(i, rows)
Path("report/answers.md").write_text("\n".join(out) + "\n", encoding="utf-8")
