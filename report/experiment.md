# Experiment: free night delivery vs control

## Balance checks
Group sizes 21,098 / 20,902, chi-square p = 0.339. City mix chi-square p = 0.492.

| Metric | Free | Control | Difference | 95% CI | p |
|---|---|---|---|---|---|
| Pre-launch orders per user | 3.4076 | 3.4141 | -0.0065 | -0.0648 to +0.0517 | 0.826 |
| Pre-launch spend per user | 1961.7794 | 1972.9106 | -11.1312 | -46.1879 to +23.9255 | 0.534 |

## Effects since launch

| Metric | Free | Control | Difference | 95% CI | p |
|---|---|---|---|---|---|
| Night conversion | 0.2153 | 0.2118 | +0.0035 | -0.0043 to +0.0114 | 0.377 |
| Night orders per user | 0.7467 | 0.6501 | +0.0966 | +0.0670 to +0.1262 | 1.66e-10 |
| Night AOV | 475.54 | 474.54 | +0.99 | -4.21 to +6.19 | 0.708 |
| Night margin per order, before store cost | 37.26 | 61.99 | -24.73 | -25.87 to -23.59 | 0 |
| Night margin per user, before store cost | 27.8211 | 40.2984 | -12.4774 | -14.1554 to -10.7993 | 5.5e-48 |
| All margin per user, before store cost | 364.3706 | 371.8357 | -7.4650 | -13.7720 to -1.1580 | 0.0204 |
| Day orders per user | 3.4539 | 3.4213 | +0.0326 | -0.0260 to +0.0912 | 0.275 |

## Novelty: weekly lift in night orders per user

| Week | Lift % | 95% CI |
|---|---|---|
| 9 | +36.6 | +27.0 to +46.9 |
| 10 | +27.2 | +18.2 to +36.8 |
| 11 | +12.0 | +4.1 to +20.6 |
| 12 | +14.4 | +6.2 to +23.2 |
| 13 | +10.2 | +2.2 to +18.8 |
| 14 | +12.5 | +4.5 to +21.1 |
| 15 | +7.5 | -0.4 to +15.9 |
| 16 | -0.0 | -7.2 to +7.7 |

## Projection: everyone pays the night fee
Assumes every user orders like the control group in their city, with unchanged store cost. This is a projection, not a measurement.

| City | Night margin per order |
|---|---|
| Bengaluru | 7.90 |
| Gurugram | -47.92 |
| Hyderabad | -43.85 |
| Mumbai | -0.74 |
| All | -13.48 |

## Why this could be wrong
- Only 8 weeks, and the lift is fading, so the average overstates the long-run effect.
- Both groups share stores and riders, so one group can affect the other's delivery times.
- Several metrics and weeks are tested without correction.
- Night delivery itself was not randomised, only the fee waiver.
