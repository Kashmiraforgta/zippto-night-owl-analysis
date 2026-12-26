# Uplift model (exploratory)

| model | qini | p_value |
|---|---|---|
| Ridge | 169.2037 | 0.022 |
| Gradient boosting | 84.1384 | 0.1657 |

Segments ranked by Ridge.

| top share | metric | free - control | ci_low | ci_high |
|---|---|---|---|---|
| 10% | night_orders | 0.172 | 0.075 | 0.27 |
| 10% | night_margin | -8.597 | -13.88 | -3.313 |
| 10% | all_margin | 21.504 | -2.552 | 45.56 |
| 20% | night_orders | 0.131 | 0.063 | 0.198 |
| 20% | night_margin | -11.279 | -15.026 | -7.531 |
| 20% | all_margin | 15.104 | -1.221 | 31.429 |
| 30% | night_orders | 0.142 | 0.087 | 0.197 |
| 30% | night_margin | -10.592 | -13.639 | -7.545 |
| 30% | all_margin | 2.562 | -10.28 | 15.405 |
| 50% | night_orders | 0.128 | 0.086 | 0.17 |
| 50% | night_margin | -10.875 | -13.223 | -8.526 |
| 50% | all_margin | -3.601 | -13.221 | 6.019 |
| 100% | night_orders | 0.097 | 0.067 | 0.126 |
| 100% | night_margin | -12.477 | -14.155 | -10.799 |
| 100% | all_margin | -7.465 | -13.772 | -1.158 |

## Robustness check (10 splits)

| data | qini_min | qini_mean | qini_max | p_of_mean |
|---|---|---|---|---|
| all weeks | -72.892 | 97.402 | 183.37 | 0.138 |
| weeks 13-16 | -28.999 | 56.875 | 111.148 | 0.102 |

We find no reliable targeting segment.

Limits: 8 weeks only, the lift fades over time, several segments and two models were tried, and the better model was picked on the same out-of-fold scores.
