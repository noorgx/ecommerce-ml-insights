"""Request and response DTOs (the OpenAPI contract is generated from these)."""

from __future__ import annotations

from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

MAX_BATCH = 500


class CustomerFeatures(BaseModel):
    model_config = ConfigDict(extra="forbid")
    customer_id: str = Field(min_length=1, max_length=64)
    recency_days: float = Field(ge=0)
    tenure_days: float = Field(ge=0)
    invoices_365: float = Field(ge=1)
    amount_365: float = Field(ge=0)
    invoices_90: float = Field(ge=0)
    amount_90: float = Field(ge=0)
    avg_basket: float = Field(ge=0)
    products_365: float = Field(ge=0)
    avg_gap_days: float = Field(ge=0)
    trend_90: float = Field(ge=0)
    is_uk: int = Field(ge=0, le=1)
    snapshot_month: int = Field(ge=1, le=12, description="Month of the scoring date (season effect)")


class ChurnRequest(BaseModel):
    customers: list[CustomerFeatures] = Field(min_length=1, max_length=MAX_BATCH)


class Reason(BaseModel):
    feature: str
    value: float
    impact: float = Field(description="SHAP value in log-odds; positive raises churn risk")


class ChurnScore(BaseModel):
    customer_id: str
    churn_probability: float
    risk_band: Literal["low", "medium", "high"]
    top_reasons: list[Reason]


class ChurnResponse(BaseModel):
    model: str
    scores: list[ChurnScore]


class SentimentRequest(BaseModel):
    texts: list[str] = Field(min_length=1, max_length=MAX_BATCH)


class SentimentResult(BaseModel):
    label: Literal["negative", "neutral", "positive"]
    probabilities: dict[str, float]


class SentimentResponse(BaseModel):
    model: str
    results: list[SentimentResult]


class ForecastPoint(BaseModel):
    day: date
    orders: float
    lower80: float
    upper80: float


class ForecastResponse(BaseModel):
    model: str
    horizon_days: int
    points: list[ForecastPoint]


class Problem(BaseModel):
    """RFC 9457 problem details."""

    type: str = "about:blank"
    title: str
    status: int
    detail: str | None = None
    instance: str | None = None
    request_id: str | None = None
