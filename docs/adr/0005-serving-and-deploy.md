# 5. Serving: FastAPI with baked artifacts; Cloud Run in Terraform

Date: 2026-12-14. Status: accepted.

## Decision
- One FastAPI service: `/v1/churn/score` (batch up to 500, SHAP reasons), `/v1/sentiment`, `/v1/forecast` (precomputed, cacheable). Pydantic DTOs with `extra="forbid"`; OpenAPI exported to `contracts/openapi.json` and diffed in CI; RFC 9457 errors with request ids.
- Prometheus metrics labelled by route template; unmatched paths share one label so random URLs cannot create series.
- The API image holds only core dependencies plus 3 artifacts (no torch, Prophet or BERTopic). The pipeline image is not deployed.
- Google Cloud Run (Terraform, provider 8.12): API private (only the app's service account may invoke), app public, both scale to zero. Validated in CI, not applied: running it bills.

## Why not a model server (KServe, BentoML)
Three small models, one process, sub-millisecond inference. A model server adds a cluster and a registry for no gain here; ML4 covers that setup.
