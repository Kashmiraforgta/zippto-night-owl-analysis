CREATE OR REPLACE TABLE dq_issues AS
SELECT 1 AS step, 'Timestamps in UTC' AS issue, (SELECT count(*) FROM stg_orders WHERE was_utc) AS rows_affected, 'Added 5h30m' AS fix
UNION ALL SELECT 2, 'Non-standard city spellings', (SELECT count(*) FROM stg_orders WHERE city_raw <> city), 'Trimmed and mapped to 4 cities'
UNION ALL SELECT 3, 'Duplicate rows', (SELECT count(*) FROM stg_orders) - (SELECT count(*) FROM dedup_orders), 'Kept one row per order_id'
UNION ALL SELECT 4, 'Test orders (after dedup)', (SELECT count(*) FROM dedup_orders WHERE is_test), 'Removed'
UNION ALL SELECT 5, 'Refunds as negative rows', (SELECT count(*) FROM dedup_orders WHERE status = 'REFUNDED' AND NOT is_test), 'Moved to refund_amount on the original order'
UNION ALL SELECT 6, 'Cancelled orders', (SELECT count(*) FROM dedup_orders WHERE status = 'CANCELLED' AND NOT is_test), 'Excluded';
