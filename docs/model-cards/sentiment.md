# Model card: review sentiment

- **Model:** TF-IDF (word 1-2 grams + char 3-5 grams) and logistic regression. Artifact `artifacts/nlp/sentiment_tfidf.joblib`.
- **Data:** Olist reviews with text, Portuguese, 2016-2018. Train before 2018-05-01 (29,360), test after (12,933).
- **Labels:** 1-2 stars negative, 3 neutral, 4-5 positive. Test mix: 71% positive, 21% negative, 8% neutral.
- **Test:** macro F1 0.662, accuracy 0.839; F1 negative 0.80, neutral 0.26, positive 0.92.
- **Use:** route negative reviews to support, track sentiment by week. Neutral predictions are weak: treat them as "unclear".
- **Limits:** Brazilian Portuguese ecommerce text only; stars are a noisy label (a 1-star review can praise the product and blame the courier).
