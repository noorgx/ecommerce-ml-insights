# 2. Forecast: XGBoost on old lags beats Prophet here

Date: 2026-12-14. Status: accepted.

## Context
Daily Olist orders, 2017-01-01 to 2018-08-15 (592 days; outside that the series is sparse or cut off). One Black Friday spike (1,147 orders vs a mean of 159).

## Compared (6-fold rolling origin, 28-day horizon)
| Model | WAPE | Notes |
|---|---|---|
| XGBoost, direct, features at least 28 days old | 0.183 | no recursion, no leakage |
| Seasonal naive (same weekday last week) | 0.198 | baseline |
| Prophet, best of an 8-setting grid | 0.210 | log target raised 80% interval coverage from 0.49 to 0.71 |

## Decision
XGBoost serves the forecast. Its 80% interval is split-conformal: the 80th percentile of out-of-sample absolute errors from the same backtest (+/- 67 orders/day), so its width is measured, not assumed.

## Consequences
- Horizon is fixed at 28 days by the lag design.
- Prophet stays in the comparison; it would earn its place with more years (yearly seasonality) or more holidays.
