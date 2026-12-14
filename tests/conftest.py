"""API tests run against tiny artifacts built here, not the full pipeline output."""

from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

_ART = Path(tempfile.mkdtemp(prefix="shopml-art-"))
os.environ["SHOPML_ARTIFACTS"] = str(_ART)  # before shopml.config is imported


def _build(root: Path) -> None:
    from xgboost import XGBClassifier

    from shopml import churn
    from shopml.nlp import TfidfModel

    rng = np.random.default_rng(0)
    X = pd.DataFrame(rng.uniform(0, 10, (300, len(churn.FEATURES))), columns=churn.FEATURES)
    y = (X["recency_days"] > 5).astype(int)
    model = XGBClassifier(n_estimators=20, max_depth=2).fit(X, y)
    (root / "churn").mkdir(parents=True)
    joblib.dump({"model": model, "features": churn.FEATURES, "name": "xgboost"}, root / "churn" / "model.joblib")

    texts = ["produto ótimo chegou rápido", "péssimo não chegou", "ok normal"] * 20
    labels = ["positive", "negative", "neutral"] * 20
    (root / "nlp").mkdir()
    joblib.dump(TfidfModel().fit(texts, labels), root / "nlp" / "sentiment_tfidf.joblib")

    (root / "forecast").mkdir()
    ds = pd.date_range("2018-08-16", periods=28, freq="D")
    pd.DataFrame({"ds": ds, "yhat": 200.0, "yhat_lower": 150.0, "yhat_upper": 250.0}).to_parquet(
        root / "forecast" / "forecast.parquet"
    )
    (root / "forecast" / "summary.json").write_text(json.dumps({"best_model": "xgboost"}))


_build(_ART)
