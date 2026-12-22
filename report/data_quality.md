# Data quality

| Issue | Rows affected | Fix |
|---|---|---|
| Timestamps in UTC | 102,224 | Added 5h30m |
| Non-standard city spellings | 102,359 | Trimmed and mapped to 4 cities |
| Duplicate rows | 3,702 | Kept one row per order_id |
| Test orders (after dedup) | 900 | Removed |
| Refunds as negative rows | 10,005 | Moved to refund_amount on the original order |
| Cancelled orders | 8,661 | Excluded |

| Stage | Rows |
|---|---|
| Raw | 340,249 |
| After dedup | 336,547 |
| Clean delivered | 316,981 |
