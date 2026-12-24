# Data quality

| Step | Issue | Rows before | Rows affected | Rows after | Fix |
|---|---|---|---|---|---|
| 1 | Timestamps in UTC | 340,249 | 102,224 | 340,249 | Added 5h30m |
| 2 | Non-standard city spellings | 340,249 | 102,359 | 340,249 | Trimmed and mapped to 4 cities |
| 3 | Duplicate rows | 340,249 | 3,702 | 336,547 | Kept one row per order_id |
| 4 | Test orders (after dedup) | 336,547 | 900 | 335,647 | Removed |
| 5 | Refunds as negative rows | 335,647 | 10,005 | 325,642 | Moved to refund_amount on the original order |
| 6 | Cancelled orders | 325,642 | 8,661 | 316,981 | Excluded |

Test orders number 917 in the raw file, including duplicate copies.
