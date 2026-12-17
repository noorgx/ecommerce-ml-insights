# Ecommerce ML Insights: A/B tests, forecast, churn and review NLP on public data

Showcase project. Ecommerce analytics on public data, served through a scoring API, a Streamlit app and an HTML report.

- **Statistics:** late delivery vs review score, with effect sizes and bootstrap CIs
- **A/B testing:** 78 real ASOS experiments: Welch tests, Benjamini-Hochberg, minimum detectable effect, peeking analysis
- **Forecast:** daily orders 28 days ahead; XGBoost vs Prophet vs a seasonal-naive baseline in a rolling-origin backtest; conformal intervals
- **Churn:** time-split snapshots with a leakage test; XGBoost vs logistic regression; global and per-customer SHAP
- **NLP:** Portuguese reviews: TF-IDF vs multilingual embeddings vs a zero-shot transformer; BERTopic complaint themes
- **Serving:** FastAPI (OpenAPI contract, RFC 9457 errors, Prometheus metrics), Streamlit, Grafana; Cloud Run in Terraform

![Overview: 96,478 delivered orders, late share, mean review, orders per month](docs/screenshots/01-overview.png)

## Results

| Question | Answer |
|---|---|
| Does late delivery hurt reviews? | Late orders average 2.57 stars vs 4.29 on time; 54% get 1-2 stars vs 9% (drop 1.73, 95% CI 1.69 to 1.77; 96,478 orders) |
| How many A/B "wins" are real? | 105 of 381 tests at p<0.05; 68 survive Benjamini-Hochberg. Stopping at the first significant daily look would have shipped 120 false wins |
| How well can daily orders be forecast? | WAPE 18.3% (XGBoost) vs 19.8% seasonal naive vs 21.0% Prophet; 80% interval +/- 67 orders/day |
| Who will stop buying? | ROC AUC 0.765, PR AUC 0.733; the top 10% by score holds 1.61x the base churn rate |
| What do unhappy customers write about? | Missing items 19%, defects 19%, cancellation and refund 17%, late delivery 17%, not delivered 12% (2,682 negative reviews) |
| Best sentiment model? | TF-IDF + logistic regression: macro F1 0.662, the same as MiniLM embeddings (0.661) at 1/33 of the cost; zero-shot DistilBERT 0.508 |

Scoring API in Docker (2 uvicorn workers) on one laptop, k6, 60 s per run. Showcase numbers.

| Load | Requests | Errors | p95 churn (10 customers + SHAP) | p95 sentiment (20 reviews) | p95 forecast |
|---|---|---|---|---|---|
| 200 req/s | 12,003 | 0 | 10.4 ms | 6.1 ms | 4.9 ms |
| 800 req/s | 47,901 | 0 | 50.8 ms | 33.7 ms | 28.4 ms |

Pipeline on the full data (CPU): stats 0.9 s, A/B 2.1 s, forecast backtest 4.3 s, churn 9.5 s, sentiment comparison 545 s (zero-shot transformer is most of it), topics 26 s.

## What testing found

1. **Metrics undercounted.** Prometheus counted 12,023 requests for the 12,003 k6 sent (plus health checks): metrics from both workers are merged. Before that fix each scrape read one worker and showed about half the traffic; merging costs latency at 800 req/s (churn p95 32 ms before, 51 ms after).
2. **Data contracts caught bad data.** pandera caught an arm numbered 0 and 787 untestable A/B checkpoints (dropped, logged).
3. **Image size.** API image is 686 MB (965 MB before switching to `xgboost-cpu`, which drops a 205 MB NVIDIA library).
4. Tests: 32 (A/B maths against scipy and statsmodels, churn leakage, forecast folds, data contracts, checksum handling, API contract and errors, metrics labels). CI also runs the whole pipeline on a sample of the real data.

## How it works

| Concern | How |
|---|---|
| Data | 3 public datasets fetched at run time from pinned URLs, SHA-256 checked, retried; nothing committed (ADR 1) |
| Data quality | pandera contract per table; caught an arm numbered 0 and 787 untestable A/B checkpoints (dropped, logged) |
| Leakage | churn features use only purchases before the snapshot; a test adds future purchases and checks that only the label changes |
| Honest evaluation | time splits everywhere (forecast origins, churn snapshots, reviews by date); baselines in every comparison |
| Reruns | each stage records an input hash; unchanged stages are skipped |
| API | Pydantic DTOs (`extra="forbid"`, batch max 500), OpenAPI in `contracts/openapi.json` diffed in CI, problem+json errors with request ids |
| Observability | Prometheus metrics merged across uvicorn workers, labelled by route template (random URLs cannot add series); Grafana dashboard; JSON logs |
| Image size | API image holds core deps and 3 artifacts only: 686 MB (965 MB before switching to `xgboost-cpu`, which drops a 205 MB NVIDIA library) |
| Security | non-root containers, Trivy scan in CI, private API on Cloud Run (only the app's service account may call it) |

## Screenshots

Streamlit app and scoring API run locally on the built artifacts (public data).

<!-- gallery:screenshots:start -->
8 screenshots from local runs (showcase, not client data).

<table>
<tr><td width="50%" valign="top"><a href="docs/screenshots/01-overview.png"><img src="docs/screenshots/01-overview.png" alt="Overview: 96,478 delivered orders, late share, mean review, orders per month"></a><br><sub>Overview: 96,478 delivered orders, late share, mean review, orders per month</sub></td><td width="50%" valign="top"><a href="docs/screenshots/02-ab-tests.png"><img src="docs/screenshots/02-ab-tests.png" alt="A/B tests: 381 tests, 105 raw wins, 68 after Benjamini-Hochberg, lift with 95% CI"></a><br><sub>A/B tests: 381 tests, 105 raw wins, 68 after Benjamini-Hochberg, lift with 95% CI</sub></td></tr>
<tr><td width="50%" valign="top"><a href="docs/screenshots/03-forecast.png"><img src="docs/screenshots/03-forecast.png" alt="Forecast: XGBoost 28 days ahead with 80% conformal interval, backtest per model"></a><br><sub>Forecast: XGBoost 28 days ahead with 80% conformal interval, backtest per model</sub></td><td width="50%" valign="top"><a href="docs/screenshots/04-churn.png"><img src="docs/screenshots/04-churn.png" alt="Churn: ROC AUC 0.765, global SHAP, calibration by decile"></a><br><sub>Churn: ROC AUC 0.765, global SHAP, calibration by decile</sub></td></tr>
<tr><td width="50%" valign="top"><a href="docs/screenshots/05-churn-why.png"><img src="docs/screenshots/05-churn-why.png" alt="Retention campaign value and per-customer SHAP"></a><br><sub>Retention campaign value and per-customer SHAP</sub></td><td width="50%" valign="top"><a href="docs/screenshots/06-reviews.png"><img src="docs/screenshots/06-reviews.png" alt="Reviews: 3 sentiment models compared, complaint themes"></a><br><sub>Reviews: 3 sentiment models compared, complaint themes</sub></td></tr>
<tr><td width="50%" valign="top"><a href="docs/screenshots/07-score.png"><img src="docs/screenshots/07-score.png" alt="Live scoring through the API"></a><br><sub>Live scoring through the API</sub></td><td width="50%" valign="top"><a href="docs/screenshots/08-api.png"><img src="docs/screenshots/08-api.png" alt="Scoring API (OpenAPI)"></a><br><sub>Scoring API (OpenAPI)</sub></td></tr>
</table>
<!-- gallery:screenshots:end -->

## Architecture

<!-- gallery:architecture:start -->
Nine draw.io diagrams; source in `docs/diagrams/architecture.drawio`. Click for full size.

<table>
<tr><td width="33%" valign="top"><a href="docs/diagrams/1-context.png"><img src="docs/diagrams/1-context.png" alt="1. System context"></a><br><sub>1. System context</sub></td><td width="33%" valign="top"><a href="docs/diagrams/2-containers.png"><img src="docs/diagrams/2-containers.png" alt="2. Containers"></a><br><sub>2. Containers</sub></td><td width="33%" valign="top"><a href="docs/diagrams/3-deployment.png"><img src="docs/diagrams/3-deployment.png" alt="3. Cloud deployment"></a><br><sub>3. Cloud deployment</sub></td></tr>
<tr><td width="33%" valign="top"><a href="docs/diagrams/4-data-flow.png"><img src="docs/diagrams/4-data-flow.png" alt="4. Data flow"></a><br><sub>4. Data flow</sub></td><td width="33%" valign="top"><a href="docs/diagrams/5-sequence.png"><img src="docs/diagrams/5-sequence.png" alt="5. Sequence"></a><br><sub>5. Sequence</sub></td><td width="33%" valign="top"><a href="docs/diagrams/6-use-cases.png"><img src="docs/diagrams/6-use-cases.png" alt="6. Use cases"></a><br><sub>6. Use cases</sub></td></tr>
<tr><td width="33%" valign="top"><a href="docs/diagrams/7-modules.png"><img src="docs/diagrams/7-modules.png" alt="7. Modules"></a><br><sub>7. Modules</sub></td><td width="33%" valign="top"><a href="docs/diagrams/8-data-model.png"><img src="docs/diagrams/8-data-model.png" alt="8. ERD"></a><br><sub>8. ERD</sub></td><td width="33%" valign="top"><a href="docs/diagrams/9-state-machines.png"><img src="docs/diagrams/9-state-machines.png" alt="9. State machines"></a><br><sub>9. State machines</sub></td></tr>
</table>
<!-- gallery:architecture:end -->

Source for the diagrams: `scripts/generate_diagrams.py`. Model cards: `docs/model-cards/` (churn, forecast, sentiment).

## Run it

```bash
uv sync --all-extras
uv run shopml run              # fetch, prepare, all stages (about 10 min; --sample for 2 min)
uv run shopml report           # artifacts/report.html
docker compose up -d --build   # API :8000, app :8501, Prometheus :9090, Grafana :3001
```

- Tests and checks: `uv run pytest`, `uv run ruff check .`, `uv run mypy src`
- One stage: `uv run shopml run churn` (`--force` to rerun)
- Load test: `docker run --rm --network shopml_default -v ./loadtest:/scripts grafana/k6 run -e BASE_URL=http://api:8000 /scripts/k6.js`

## Cloud version

Terraform in `deploy/terraform`: Google Cloud Run, europe-west1. Not applied; it bills while running.

Local: free. Cloud Run, both services scaling to zero: $0 idle. 1 million API requests a month at 50 ms each is about 50,000 vCPU-seconds, inside the monthly free tier (at least 180,000 vCPU-seconds and 2 million requests), so compute is about $0; image storage in Artifact Registry (about 1.7 GB) is under $1 a month. Estimate from Google's public pricing page, not a measured bill.

## Decisions

<!-- gallery:decisions:start -->
- [1. Three public datasets, downloaded at run time](docs/adr/0001-datasets.md)
- [2. Forecast: XGBoost on old lags beats Prophet here](docs/adr/0002-forecast-model.md)
- [3. Churn: monthly snapshots, time split, leakage test](docs/adr/0003-churn-design.md)
- [4. Sentiment: a supervised TF-IDF model beats a pretrained transformer](docs/adr/0004-sentiment-and-topics.md)
- [5. Serving: FastAPI with baked artifacts; Cloud Run in Terraform](docs/adr/0005-serving-and-deploy.md)
<!-- gallery:decisions:end -->

## Limits

- Cloud deploy is written in Terraform but not applied.
- Cost figures are an estimate from Google's public pricing page, not a measured bill.
- Load numbers are from one laptop, not a production host.
- Public datasets only. Data and licenses:

- Olist Brazilian ecommerce (github.com/olist/work-at-olist-data, MIT; the Kaggle release is CC BY-NC-SA 4.0, so it is not redistributed). Seller names in reviews are anonymized as Game of Thrones houses ("lannister").
- UCI Online Retail II, Chen (2012), CC BY 4.0.
- ASOS Digital Experiments Dataset, Liu et al. (2021), CC BY 4.0.
