# Model card: daily order forecast

- **Model:** XGBoost regressor on lags 28-56 days, rolling means of 28-day-old values, weekday, day of month, Brazilian holidays and Black Friday.
- **Data:** Olist delivered orders per day, 2017-01-01 to 2018-08-15.
- **Backtest:** 6 rolling origins, 28-day horizon. WAPE 0.183 (seasonal naive 0.198, Prophet 0.210).
- **Interval:** 80% split-conformal, +/- 67 orders/day.
- **Use:** staffing and stock planning 4 weeks ahead.
- **Limits:** less than two years of history, so no yearly seasonality is learned; a promotion like Black Friday 2017 (7x a normal day) is far outside the interval.
