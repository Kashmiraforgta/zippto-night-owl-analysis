# Night order demand forecast

Method: 7-day seasonal naive + linear trend, fit on daily night orders since launch (28 Sep – 22 Nov 2026). Horizon: 28 days (4 weeks). Accuracy evaluated on a 14-day held-out window.

## Model accuracy (held-out last 14 days per city)

| City | MAE (orders/day) | MAPE (%) |
|---|---|---|
| Bengaluru | 16.3 | 9.7% |
| Gurugram | 7.8 | 8.8% |
| Hyderabad | 6.5 | 7.8% |
| Mumbai | 15.0 | 9.7% |

## Forecast summary (4-week total by city)

| City | Forecast total (28 days) | Avg / day |
|---|---|---|
| Bengaluru | 4,696 | 167.7 |
| Gurugram | 2,440 | 87.1 |
| Hyderabad | 2,242 | 80.1 |
| Mumbai | 4,356 | 155.6 |

## Limitations

- Only 56 days of post-launch actuals per city. The trend estimate is noisy.
- Seasonal naive assumes the weekly pattern is stable; any operational change breaks this.
- The forecast covers all night orders regardless of fee policy. If the waiver is removed, actual demand will likely be lower.
- No external regressors (holidays, weather, promotions) are included.

Full data: [report/forecast.csv](forecast.csv)
