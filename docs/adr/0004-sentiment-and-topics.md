# 4. Sentiment: a supervised TF-IDF model beats a pretrained transformer

Date: 2026-12-14. Status: accepted.

## Compared (Olist reviews, split by date at 2018-05-01: 29,360 train, 12,933 test)
| Model | Macro F1 | ms per 1k reviews (CPU) |
|---|---|---|
| TF-IDF word + char n-grams, logistic regression | 0.662 | 55 |
| Multilingual MiniLM embeddings, logistic regression | 0.661 | 1,811 |
| Zero-shot multilingual DistilBERT (no Olist data) | 0.508 | 20,262 |

Labels from stars (1-2 negative, 3 neutral, 4-5 positive). Neutral is hard for every model (F1 0.10 to 0.30): 3-star text reads mostly positive or negative.

## Decision
The API serves TF-IDF: same quality as embeddings at 1/33 of the cost, no GPU, a 10 MB model.

## Topics
- BERTopic over MiniLM embeddings of negative reviews, k-means with 10 clusters (HDBSCAN left 1,085 of 2,682 reviews unassigned).
- `language="multilingual"`: the English default strips accented letters before counting words ("péssimo" became "pssimo").
- English labels come from keyword rules weighted by keyword rank, in code, so they are reviewable.
