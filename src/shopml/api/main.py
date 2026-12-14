"""Scoring API: churn (with SHAP reasons), review sentiment, order forecast."""

from __future__ import annotations

import json
import logging
import os
import time
import uuid
from contextlib import asynccontextmanager
from functools import lru_cache
from pathlib import Path
from typing import Any, Literal

import joblib
import numpy as np
import pandas as pd
from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from prometheus_client import CONTENT_TYPE_LATEST, CollectorRegistry, Counter, Histogram, generate_latest, multiprocess
from starlette.exceptions import HTTPException

from shopml.api.schemas import (
    ChurnRequest,
    ChurnResponse,
    ChurnScore,
    ForecastPoint,
    ForecastResponse,
    Problem,
    Reason,
    SentimentRequest,
    SentimentResponse,
    SentimentResult,
)
from shopml.config import ARTIFACTS

log = logging.getLogger("shopml.api")
REQUESTS = Counter("shopml_requests_total", "HTTP requests", ["route", "status"])
LATENCY = Histogram(
    "shopml_request_seconds", "Request latency", ["route"], buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5)
)
SCORED = Counter("shopml_items_scored_total", "Items scored", ["model"])


class Models:
    """Loaded once at startup from the pipeline artifacts."""

    def __init__(self, root: Path) -> None:
        bundle = joblib.load(root / "churn" / "model.joblib")
        self.churn, self.features, self.churn_name = bundle["model"], bundle["features"], bundle["name"]
        self.sentiment = joblib.load(root / "nlp" / "sentiment_tfidf.joblib")
        fc = pd.read_parquet(root / "forecast" / "forecast.parquet")
        days: list[Any] = fc["ds"].dt.date.tolist()
        cols: list[list[float]] = [fc[c].astype(float).round(1).tolist() for c in ("yhat", "yhat_lower", "yhat_upper")]
        # Built once: the forecast changes only when the pipeline reruns.
        self.forecast_points = [
            ForecastPoint(day=d, orders=y, lower80=lo, upper80=hi) for d, y, lo, hi in zip(days, *cols, strict=True)
        ]
        import shap

        # Tree models get per-customer SHAP reasons; the logistic fallback has none.
        self.explainer = shap.TreeExplainer(self.churn) if self.churn_name == "xgboost" else None


@lru_cache(maxsize=1)
def models() -> Models:
    return Models(ARTIFACTS)


@asynccontextmanager
async def lifespan(_: FastAPI):  # type: ignore[no-untyped-def]
    models()  # fail fast if artifacts are missing
    yield


app = FastAPI(
    title="shopml scoring API",
    version="1.0.0",
    lifespan=lifespan,
    description="Churn risk with reasons, review sentiment and an order forecast. Showcase project.",
)


def problem(request: Request, status: int, title: str, detail: str | None = None) -> JSONResponse:
    body = Problem(
        title=title, status=status, detail=detail, instance=request.url.path, request_id=request.state.request_id
    )
    return JSONResponse(body.model_dump(exclude_none=True), status_code=status, media_type="application/problem+json")


@app.middleware("http")
async def observe(request: Request, call_next):  # type: ignore[no-untyped-def]
    request.state.request_id = request.headers.get("x-request-id") or uuid.uuid4().hex
    t = time.perf_counter()
    response: Response = await call_next(request)
    # Route template, never the raw path: random URLs must not create new metric series.
    matched = request.scope.get("route")
    route = str(matched.path) if matched is not None else "unmatched"
    LATENCY.labels(route).observe(time.perf_counter() - t)
    REQUESTS.labels(route, str(response.status_code)).inc()
    response.headers["x-request-id"] = request.state.request_id
    log.info(
        json.dumps(
            {
                "route": route,
                "status": response.status_code,
                "ms": round(1000 * (time.perf_counter() - t), 1),
                "request_id": request.state.request_id,
            }
        )
    )
    return response


@app.exception_handler(RequestValidationError)
async def validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
    first = exc.errors()[0]
    return problem(request, 422, "Invalid request", f"{'.'.join(str(p) for p in first['loc'])}: {first['msg']}")


@app.exception_handler(HTTPException)
async def http_error(request: Request, exc: HTTPException) -> JSONResponse:
    return problem(request, exc.status_code, str(exc.detail))


@app.get("/health")
def health() -> dict[str, str]:
    m = models()
    return {"status": "ok", "churn_model": m.churn_name}


@app.get("/metrics", include_in_schema=False)
def metrics() -> Response:
    # With several uvicorn workers each process counts alone; multiprocess mode
    # (PROMETHEUS_MULTIPROC_DIR) sums them so a scrape sees every worker.
    if os.environ.get("PROMETHEUS_MULTIPROC_DIR"):
        registry = CollectorRegistry()
        multiprocess.MultiProcessCollector(registry)  # type: ignore[no-untyped-call]  # untyped in prometheus_client
        return Response(generate_latest(registry), media_type=CONTENT_TYPE_LATEST)
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)


def _band(p: float) -> Literal["low", "medium", "high"]:
    return "high" if p >= 0.7 else "medium" if p >= 0.4 else "low"


@app.post("/v1/churn/score", response_model=ChurnResponse, responses={422: {"model": Problem}})
def churn_score(req: ChurnRequest) -> ChurnResponse:
    m = models()
    rows = []
    for c in req.customers:
        d: dict[str, Any] = c.model_dump()
        month = d.pop("snapshot_month")
        d["month_sin"], d["month_cos"] = np.sin(2 * np.pi * month / 12), np.cos(2 * np.pi * month / 12)
        rows.append(d)
    X = pd.DataFrame(rows)[m.features]
    p = m.churn.predict_proba(X)[:, 1]
    shap_vals = m.explainer.shap_values(X) if m.explainer is not None else np.zeros_like(X.to_numpy())
    out = []
    for i, c in enumerate(req.customers):
        # Season is shared by everyone scored on the same day; reasons show customer-level drivers.
        idx = [j for j in np.argsort(-np.abs(shap_vals[i])) if not m.features[j].startswith("month_")][:3]
        out.append(
            ChurnScore(
                customer_id=c.customer_id,
                churn_probability=round(float(p[i]), 4),
                risk_band=_band(float(p[i])),
                top_reasons=[
                    Reason(feature=m.features[j], value=float(X.iat[i, j]), impact=round(float(shap_vals[i][j]), 4))
                    for j in idx
                ],
            )
        )
    SCORED.labels("churn").inc(len(out))
    return ChurnResponse(model=m.churn_name, scores=out)


@app.post("/v1/sentiment", response_model=SentimentResponse, responses={422: {"model": Problem}})
def sentiment(req: SentimentRequest) -> SentimentResponse:
    m = models()
    proba = m.sentiment.predict_proba(req.texts)
    classes = list(m.sentiment.clf.classes_)
    res = [
        SentimentResult(
            label=classes[int(np.argmax(r))],
            probabilities={c: round(float(v), 4) for c, v in zip(classes, r, strict=True)},
        )
        for r in proba
    ]
    SCORED.labels("sentiment").inc(len(res))
    return SentimentResponse(model="tfidf_logreg", results=res)


@app.get("/v1/forecast", response_model=ForecastResponse)
def forecast_view(response: Response) -> ForecastResponse:
    m = models()
    response.headers["cache-control"] = "public, max-age=3600"  # changes only when the pipeline reruns
    return ForecastResponse(model="xgboost", horizon_days=len(m.forecast_points), points=m.forecast_points)
