# Model card: churn risk

- **Model:** XGBoost classifier (500 trees, depth 4), 13 features. Artifact `artifacts/churn/model.joblib`.
- **Data:** UCI Online Retail II, UK online gift retailer, Dec 2009 to Dec 2011, 5,878 customers after cleaning (779,425 purchase lines).
- **Target:** no purchase in the 90 days after the scoring date.
- **Test:** snapshot 2011-09-01, 4,335 customers. ROC AUC 0.765, PR AUC 0.733, top-decile lift 1.61, Brier 0.208.
- **Use:** rank customers for retention contact. Not calibrated: mean predicted 0.40 vs 0.505 observed on the test month.
- **Drivers (SHAP):** season, then invoices in the last year, spend in the last 90 days, average gap between orders, recency.
- **Limits:** one retailer, one country mostly (91% UK), many customers are wholesalers (per the UCI description); two years of data, so one Sep-Nov season to learn from.
