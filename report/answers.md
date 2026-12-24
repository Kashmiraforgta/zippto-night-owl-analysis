# The 12 questions

Night = 00:00-04:00 IST. Since launch = from 28 Sep 2026 00:00 IST. Cleaned, delivered orders.
Queries use the tables built by sql/01-04.

## Q1. Delivered orders after cleaning

```sql
SELECT count(*) AS orders FROM orders_clean
```

| orders |
|---|
| 316981 |

## Q2. Net GMV by city since launch, ranked

```sql
SELECT city, round(sum(gmv - refund_amount), 2) AS net_gmv FROM orders_clean WHERE since_launch GROUP BY city ORDER BY net_gmv DESC
```

| city | net_gmv |
|---|---|
| Bengaluru | 32123771.74 |
| Mumbai | 29164027.49 |
| Gurugram | 17017372.66 |
| Hyderabad | 16815852.52 |

## Q3. Night share of orders (%)

```sql
SELECT round(100 * avg(is_night::INT), 2) AS night_share_pct FROM orders_clean WHERE since_launch
```

| night_share_pct |
|---|
| 16.89 |

## Q4. Average order value, night and day

```sql
SELECT is_night, round(avg(gmv), 2) AS aov FROM orders_clean WHERE since_launch GROUP BY 1 ORDER BY 1 DESC
```

| is_night | aov |
|---|---|
| True | 475.08 |
| False | 575.3 |

## Q5. On-time %, night and day

```sql
SELECT is_night, round(100 * avg(on_time::INT), 2) AS on_time_pct FROM orders_clean WHERE since_launch GROUP BY 1 ORDER BY 1 DESC
```

| is_night | on_time_pct |
|---|---|
| True | 80.31 |
| False | 66.58 |

## Q6. Contribution margin per order, night and day

```sql
SELECT is_night,
    round((sum(margin_before_store) - CASE WHEN is_night THEN (SELECT sum(store_cost) FROM night_store_cost) ELSE 0 END) / count(*), 2) AS cm_per_order
FROM order_margin WHERE since_launch GROUP BY is_night ORDER BY is_night DESC
```

| is_night | cm_per_order |
|---|---|
| True | -21.52 |
| False | 97.17 |

## Q7. Night margin per order by city (first row is the most negative)

```sql
WITH m AS (
    SELECT city, sum(margin_before_store) AS margin, count(*) AS orders
    FROM order_margin WHERE since_launch AND is_night GROUP BY city),
s AS (SELECT city, sum(store_cost) AS cost FROM night_store_cost GROUP BY city)
SELECT city, round((margin - cost) / orders, 2) AS cm_per_order
FROM m JOIN s USING (city) ORDER BY cm_per_order
```

| city | cm_per_order |
|---|---|
| Hyderabad | -52.14 |
| Gurugram | -50.65 |
| Mumbai | -9.41 |
| Bengaluru | -1.77 |

## Q8. Night repeat rate (%)

```sql
SELECT round(100 * avg((n >= 2)::INT), 2) AS repeat_pct
FROM (SELECT customer_id, count(*) AS n FROM orders_clean WHERE since_launch AND is_night GROUP BY 1)
```

| repeat_pct |
|---|
| 85.72 |

## Q9. Refund rate (% of GMV), night and day

```sql
SELECT is_night, round(100 * sum(refund_amount) / sum(gmv), 2) AS refund_pct FROM orders_clean WHERE since_launch GROUP BY 1 ORDER BY 1 DESC
```

| is_night | refund_pct |
|---|---|
| True | 2.72 |
| False | 1.81 |

## Q10. Duplicate order rows removed

```sql
SELECT (SELECT count(*) FROM stg_orders) - (SELECT count(*) FROM dedup_orders) AS duplicates
```

| duplicates |
|---|
| 3702 |

## Q11. Raw rows stamped in UTC

```sql
SELECT count(*) AS utc_rows FROM raw_orders WHERE ends_with(created_at, 'Z')
```

| utc_rows |
|---|
| 102224 |

## Q12. Night orders per assigned user, and lift

```sql
WITH g AS (
    SELECT e.experiment_group, count(o.order_id) / count(DISTINCT e.customer_id) AS per_user
    FROM experiment e
    LEFT JOIN orders_clean o ON o.customer_id = e.customer_id AND o.is_night AND o.since_launch
    GROUP BY 1)
SELECT round(f.per_user, 4) AS free_delivery, round(c.per_user, 4) AS control,
       round(100 * (f.per_user / c.per_user - 1), 2) AS lift_pct
FROM g f, g c WHERE f.experiment_group = 'free_delivery' AND c.experiment_group = 'control'
```

| free_delivery | control | lift_pct |
|---|---|---|
| 0.7467 | 0.6501 | 14.85 |
