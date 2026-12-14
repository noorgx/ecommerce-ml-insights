# 3. Churn: monthly snapshots, time split, leakage test

Date: 2026-12-14. Status: accepted.

## Decision
- Snapshot on the first of each month. Features from purchases before the cutoff only (RFM, gaps, trend, season). Label: no purchase in the next 90 days.
- Train on snapshots from 2010-06 whose 90-day label window closes before the test snapshot (2011-09-01). A unit test checks that adding future purchases changes only the label.
- Logistic regression (scaled, balanced) as baseline vs XGBoost; pick by PR AUC.
- SHAP TreeExplainer: global ranking for the report, per-customer reasons in the API (season features excluded from reasons: they are shared by everyone scored on the same day).

## Results (test snapshot 2011-09-01, 4,335 customers, churn rate 50.5%)
| Model | ROC AUC | PR AUC | Top-decile lift |
|---|---|---|---|
| Logistic | 0.764 | 0.728 | 1.55 |
| XGBoost | 0.765 | 0.733 | 1.61 |

The season features raised lift from 1.53 to 1.61. Probabilities run low on the test month (mean 0.40 vs 0.505 observed): Sep-Nov churn is unusually low. Use the score to rank, not as a calibrated probability, until there is a second year of data to calibrate on.
