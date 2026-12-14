from fastapi.testclient import TestClient

from shopml.api.main import app

client = TestClient(app)

CUSTOMER = {
    "customer_id": "c1",
    "recency_days": 9,
    "tenure_days": 300,
    "invoices_365": 4,
    "amount_365": 800,
    "invoices_90": 1,
    "amount_90": 120,
    "avg_basket": 200,
    "products_365": 30,
    "avg_gap_days": 60,
    "trend_90": 0.6,
    "is_uk": 1,
    "snapshot_month": 9,
}


def test_health_and_request_id() -> None:
    r = client.get("/health", headers={"x-request-id": "abc"})
    assert r.status_code == 200 and r.json()["status"] == "ok"
    assert r.headers["x-request-id"] == "abc"


def test_churn_score_with_reasons() -> None:
    r = client.post(
        "/v1/churn/score", json={"customers": [CUSTOMER, {**CUSTOMER, "customer_id": "c2", "recency_days": 1}]}
    )
    assert r.status_code == 200
    body = r.json()
    assert [s["customer_id"] for s in body["scores"]] == ["c1", "c2"]
    s = body["scores"][0]
    assert 0 <= s["churn_probability"] <= 1 and s["risk_band"] in {"low", "medium", "high"}
    assert len(s["top_reasons"]) == 3
    assert not any(x["feature"].startswith("month_") for x in s["top_reasons"])


def test_validation_error_is_problem_json() -> None:
    r = client.post("/v1/churn/score", json={"customers": [{**CUSTOMER, "snapshot_month": 13}]})
    assert r.status_code == 422
    assert r.headers["content-type"].startswith("application/problem+json")
    assert "snapshot_month" in r.json()["detail"] and r.json()["request_id"]


def test_unknown_field_rejected() -> None:
    r = client.post("/v1/churn/score", json={"customers": [{**CUSTOMER, "extra": 1}]})
    assert r.status_code == 422


def test_batch_limit() -> None:
    r = client.post("/v1/sentiment", json={"texts": ["ok"] * 501})
    assert r.status_code == 422


def test_sentiment() -> None:
    r = client.post("/v1/sentiment", json={"texts": ["péssimo não chegou", "produto ótimo chegou rápido"]})
    assert r.status_code == 200
    labels = [x["label"] for x in r.json()["results"]]
    assert labels == ["negative", "positive"]
    assert abs(sum(r.json()["results"][0]["probabilities"].values()) - 1) < 1e-3


def test_forecast_is_cacheable() -> None:
    r = client.get("/v1/forecast")
    assert r.status_code == 200 and r.json()["horizon_days"] == 28
    assert "max-age" in r.headers["cache-control"]


def test_not_found_is_problem_json() -> None:
    r = client.get("/v1/nope")
    assert r.status_code == 404 and r.headers["content-type"].startswith("application/problem+json")


def test_metrics_endpoint() -> None:
    client.get("/health")
    assert "shopml_requests_total" in client.get("/metrics").text


def test_random_paths_do_not_create_metric_series() -> None:
    client.get("/v1/random-path-12345")
    text = client.get("/metrics").text
    assert "random-path-12345" not in text
    assert 'route="unmatched"' in text
