-- Step 1: fix types, timezones and city spellings (every raw row is kept).
CREATE OR REPLACE TABLE stg_orders AS
SELECT
    order_id, customer_id, store_id, rider_id,
    CASE lower(trim(city))
        WHEN 'bengaluru' THEN 'Bengaluru' WHEN 'bangalore' THEN 'Bengaluru' WHEN 'blr' THEN 'Bengaluru'
        WHEN 'mumbai' THEN 'Mumbai'       WHEN 'bombay' THEN 'Mumbai'
        WHEN 'gurugram' THEN 'Gurugram'   WHEN 'gurgaon' THEN 'Gurugram'
        WHEN 'hyderabad' THEN 'Hyderabad' WHEN 'hyd' THEN 'Hyderabad'
    END AS city,
    city AS city_raw,
    -- values ending in Z are UTC: add 5h30m. The others are already IST.
    CASE WHEN ends_with(created_at, 'Z')
         THEN replace(replace(created_at, 'T', ' '), 'Z', '')::TIMESTAMP + INTERVAL '330 minutes'
         ELSE created_at::TIMESTAMP END AS created_at_ist,
    ends_with(created_at, 'Z') AS was_utc,
    source_system, status,
    gmv::DOUBLE AS gmv, discount::DOUBLE AS discount, delivery_fee::DOUBLE AS delivery_fee,
    promo_code,
    promised_minutes::INTEGER AS promised_minutes,
    delivered_minutes::DOUBLE AS delivered_minutes,
    (is_test::BOOLEAN OR customer_id = 'C_TEST_QA') AS is_test
FROM raw_orders;

-- Step 2: one row per order_id. Copies match on all business fields once steps above are applied.
CREATE OR REPLACE TABLE dedup_orders AS
SELECT * FROM stg_orders
QUALIFY row_number() OVER (PARTITION BY order_id ORDER BY source_system) = 1;

-- Step 3: refunds, linked to the original order by stripping the -R suffix.
CREATE OR REPLACE TABLE refunds AS
SELECT regexp_replace(order_id, '-R$', '') AS order_id, -sum(gmv) AS refund_amount
FROM dedup_orders
WHERE status = 'REFUNDED' AND NOT is_test
GROUP BY 1;

-- Step 4: analysis table. Delivered, non-test orders; refunds sit on the original order's time.
CREATE OR REPLACE TABLE orders_clean AS
SELECT
    o.* EXCLUDE (city_raw, was_utc, is_test, status),
    coalesce(r.refund_amount, 0) AS refund_amount,
    hour(o.created_at_ist) AS hour_ist,
    hour(o.created_at_ist) < 4 AS is_night,
    o.created_at_ist >= TIMESTAMP '2026-09-28 00:00:00' AS since_launch,
    o.delivered_minutes <= o.promised_minutes AS on_time
FROM dedup_orders o
LEFT JOIN refunds r USING (order_id)
WHERE o.status = 'DELIVERED' AND NOT o.is_test;
