# Zippto Night Owl — Analysis Report

Data: 16 weeks, 3 Aug – 22 Nov 2026 · Cleaned delivered orders: **316,981**

## 1. Data quality

| Step | Issue | Rows before | Rows affected | Rows after | Fix |
|---|---|---|---|---|---|
| 1 | Timestamps in UTC | 340,249 | 102,224 | 340,249 | Added 5h30m |
| 2 | Non-standard city spellings | 340,249 | 102,359 | 340,249 | Trimmed and mapped to 4 cities |
| 3 | Duplicate rows | 340,249 | 3,702 | 336,547 | Kept one row per order_id |
| 4 | Test orders (after dedup) | 336,547 | 900 | 335,647 | Removed |
| 5 | Refunds as negative rows | 335,647 | 10,005 | 325,642 | Moved to refund_amount on the original order |
| 6 | Cancelled orders | 325,642 | 8,661 | 316,981 | Excluded |

Test orders number 917 in the raw file, including duplicate copies.

## 2. Margin build-up by hour band (since launch)

All figures are per-order averages. Store cost is spread equally across each store-night's orders; for non-night bands it is zero.

| Hour band | Orders | GMV | Discount | Delivery fee | Net revenue | Rider cost | Packaging cost | Margin before store cost | Store cost | Margin / order |
|---|---|---|---|---|---|---|---|---|---|---|
| 00-04 night | 29343 | 475.08 | 10.84 | 11.58 | 475.81 | 58.0 | 7.0 | 48.71 | 70.23 | -21.52 |
| 06-22 day | 129727 | 575.28 | 11.73 | 15.0 | 578.56 | 34.0 | 7.0 | 97.98 | 0.0 | 97.98 |
| 22-24 late | 14656 | 575.48 | 11.74 | 15.0 | 578.74 | 42.0 | 7.0 | 90.02 | 0.0 | 90.02 |

### 2a. Night margin by city (since launch)

| city | orders | night_margin_per_order |
|---|---|---|
| Hyderabad | 5061 | -52.14 |
| Gurugram | 5239 | -50.65 |
| Mumbai | 8973 | -9.41 |
| Bengaluru | 10070 | -1.77 |

### 2b. Are night orders margin-positive?

**Night (00-04) orders: ₹-21.52 per order — margin-negative.** All non-night orders: ₹97.17 per order — margin-positive (Q6 definition: all hours except 00-04). The gap is driven by the night store cost (fixed per store-night, spread over fewer orders) and a lower AOV at night. Bengaluru is the only city within reach of break-even (₹-1.77).

## 3. The 12 business questions

Full queries and tables: [report/answers.md](answers.md)

Summary of key numbers:

| Q | Metric | Value |
|---|---|---|
| Q1 | Delivered orders after cleaning | 316,981 |
| Q3 | Night share of orders (since launch) | 16.89% |
| Q4 | Night AOV / Day AOV | ₹475.08 / ₹575.30 |
| Q5 | Night on-time % / Day on-time % | 80.31% / 66.58% |
| Q6 | Night margin / order / Day margin / order | ₹-21.52 / ₹97.17 |
| Q7 | City with most negative night margin | Hyderabad (₹-52.14) |
| Q8 | Night repeat rate | 85.72% |
| Q12 | Free-delivery lift in night orders per user | 14.85% |

## 4. Experiment: free night delivery vs control

Full readout: [report/experiment.md](experiment.md)

The free-delivery group placed **14.85% more night orders per user** than control (statistically significant, p < 0.001). However the lift decayed from ~37% in week 9 to ~0% in week 16, suggesting novelty rather than habit formation.

### 4a. Forecast: if the fee waiver ends

Assuming every user orders at the control-group rate in their city, with store cost unchanged:

| city | projected_night_margin_per_order |
|---|---|
| Gurugram | -47.92 |
| Hyderabad | -43.85 |
| Mumbai | -0.74 |
| Bengaluru | 7.9 |

All cities except Bengaluru remain margin-negative even without the waiver. The all-city projection is ₹-13.49 per night order.

## 5. Day-ordering bonus (association study)

Do users who order at night also order more in the day? This is a difference-in-differences comparison, **not a causal claim**.

### 5a. Night users vs everyone else — change in day orders around launch

Change = post-launch day orders per user − pre-launch day orders per user.

| Group | Pre-launch day orders/user | Post-launch day orders/user | Change | N |
|---|---|---|---|---|
| Night users | 3.454 | 3.439 | -0.015 | 8,968 |
| Other users | 3.399 | 3.437 | +0.038 | 33,032 |

Difference-in-differences: **-0.053** day orders per user (95% CI -0.114 to +0.008, p = 0.0889). Night users did not increase their day ordering more than other users after launch. There is no evidence that night usage drives additional day orders, though selection effects make causal conclusions impossible.

### 5b. Free-delivery vs control — day orders since launch

| Group | Day orders per user | N |
|---|---|---|
| Free delivery | 3.4539 | 21,098 |
| Control       | 3.4213 | 20,902 |

Difference: **+0.0326** (95% CI -0.0260 to +0.0912, p = 0.275). Not statistically significant at the 5% level; no detectable effect on day ordering.

## 6. ML uplift modelling

The free-delivery experiment found a **14.85% lift** in night orders per user. An uplift model (Qini curve) has not been produced yet. When `report/uplift_qini.png` is generated it will appear in the ML tab of the dashboard.

## 7. Decision

**End free night delivery now.** Night orders lose ₹21.52 each; the free-delivery waiver added 14.85% more night orders but that lift has decayed to near zero by week 16. Even without the waiver, only Bengaluru is close to break-even. Recommended city posture:

| City | Projected night margin / order | Recommendation |
|---|---|---|
| Gurugram | ₹-47.92 | Restructure or limit hours |
| Hyderabad | ₹-43.85 | Restructure or limit hours |
| Mumbai | ₹-0.74 | Keep with fee; set break-even target |
| Bengaluru | ₹7.90 | Keep; monitor break-even |

## 8. Limitations

- Only 8 weeks of post-launch data. The novelty decay in lift suggests the 8-week average overstates the long-run effect.
- Both experiment groups share stores and riders; spillover effects on delivery times are possible.
- Night delivery itself was not randomised — only the fee waiver was. Night demand cannot be attributed to the waiver alone.
- Multiple metrics and weeks are tested without correction for multiple comparisons.
- The day-ordering association (Section 5) is observational; engaged users may select into both night and day ordering.
- City-level projections assume control-group behaviour scales linearly to the full user base.
- Uplift targeting shown here is based on the experiment lift only; no individual-level model has been trained.

## 9. Night order demand forecast (weeks 17–20)

Linear trend fitted on weekly night order counts (weeks 9–16). Slope: -52 orders/week (R² = 0.71). This is a simple extrapolation; actual demand depends on operational changes.

| Week | Forecast night orders | Forecast lift vs control (%) |
|---|---|---|
| 17 | 3,436 | 0.0% |
| 18 | 3,384 | 0.0% |
| 19 | 3,332 | 0.0% |
| 20 | 3,281 | 0.0% |

The lift forecast uses the linear decay fitted on weeks 9–16. By week 20 the extrapolated lift is near zero, consistent with the novelty interpretation.

## 10. Walkthrough preparation

### 10a. A cleaning decision

**Decision: UTC timestamps were shifted by +5h30m before any filtering.** About 102,224 raw rows (30%) have timestamps ending in 'Z' (UTC). Night is defined as 00:00–04:00 IST. If UTC rows were left unshifted, a 20:30 UTC order would be counted as a 20:30 IST order (day), when in fact it is a 02:00 IST order (night). This would systematically under-count night orders and inflate day counts. Fix: `IF ends_with(created_at, 'Z') THEN timestamp + INTERVAL '330 minutes'`. City spellings were also normalised (Bangalore→Bengaluru, Gurgaon→Gurugram, etc.) before any grouping.

### 10b. How contribution margin was computed

**Formula (per order):** `gross_margin_on_goods × (GMV − discount) + delivery_fee − rider_cost − packaging_cost − store_cost`

Step by step:
1. **GMV** — the order face value.
2. **Net revenue** = GMV − discount + delivery fee.
3. **Gross profit on goods** = `gross_margin_on_goods` (from cost_sheet) × (GMV − discount). This captures the merchandise margin after the supplier cost.
4. **Rider cost** — varies by hour of day (from rider_cost table, joined on `hour_ist`).
5. **Packaging cost** — fixed per order (from cost_sheet).
6. **Margin before store cost** = gross profit on goods + delivery fee − rider cost − packaging cost.
7. **Night store cost** — fixed per store per night (from cost_sheet), spread equally across all orders at that store on that night. Applied only since launch (week 9+) and only to 00-04 night orders. Store-nights with zero orders still incur the cost (the total pool is correct).
8. **Final margin/order** = margin before store cost − store cost share.

### 10c. Whether the experiment result could be wrong

The 14.85% lift in night orders per user is statistically significant (p < 0.001) but several threats apply:

- **Novelty decay**: the lift fell from 37% in week 9 to 0% in week 16. The 8-week average overstates the steady-state effect. If the waiver were permanent, the long-run lift is likely near zero.
- **Spillover / SUTVA violation**: both groups share the same stores and riders. If free-delivery users take more night slots, control-group users may face longer wait times, which could suppress control-group night orders and inflate the apparent lift.
- **Night delivery was not randomised**: only the fee waiver was randomised. Night demand itself was introduced for everyone simultaneously, so we cannot attribute the absolute level of night orders to the waiver.
- **Multiple testing**: 7 post-launch metrics × 8 weeks = 56+ tests with no correction. Some significant results may be false positives.
- **External validity**: 8 weeks is too short to observe churn, word-of-mouth, or seasonal effects.

