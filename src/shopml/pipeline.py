"""Stages: fetch -> prepare -> stats, abtest, forecast, churn, nlp -> metrics.json.

Each stage writes to artifacts/<stage>/ and records its input hash in the manifest, so a
re-run skips stages whose inputs did not change (`--force` re-runs).
"""

from __future__ import annotations

import hashlib
import json
import logging
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd

from shopml import abtest, churn, forecast, nlp, stats
from shopml.config import ARTIFACTS, PROCESSED, RAW
from shopml.data.fetch import fetch_all
from shopml.data.prepare import prepare_all

log = logging.getLogger(__name__)
CODE_VERSION = "1"


def _write_json(path: Path, obj: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=2, default=lambda o: o.item() if isinstance(o, np.generic) else str(o)))


def _hash_inputs(paths: list[Path], extra: str) -> str:
    h = hashlib.sha256(extra.encode())
    for p in sorted(paths):
        st = p.stat()
        h.update(f"{p.name}:{st.st_size}:{int(st.st_mtime)}".encode())
    return h.hexdigest()[:16]


class Context:
    def __init__(self, out: Path = ARTIFACTS, sample: bool = False) -> None:
        self.out, self.sample = out, sample
        self.manifest_path = out / "manifest.json"
        self.manifest: dict[str, Any] = (
            json.loads(self.manifest_path.read_text()) if self.manifest_path.exists() else {}
        )

    def table(self, name: str) -> pd.DataFrame:
        return pd.read_parquet(PROCESSED / f"{name}.parquet")

    def dir(self, stage: str) -> Path:
        d = self.out / stage
        d.mkdir(parents=True, exist_ok=True)
        return d


# ---- stages -----------------------------------------------------------------
def run_stats(ctx: Context) -> dict[str, Any]:
    o, d = ctx.table("olist_orders"), ctx.dir("stats")
    res = {"overview": stats.overview(o), "late_vs_on_time": stats.late_vs_on_time(o)}
    stats.delay_buckets(o).to_parquet(d / "delay_buckets.parquet")
    stats.monthly(o).to_parquet(d / "monthly.parquet")
    stats.top_categories(o).to_parquet(d / "top_categories.parquet")
    _write_json(d / "summary.json", res)
    return res


def run_abtest(ctx: Context) -> dict[str, Any]:
    df, d = ctx.table("asos"), ctx.dir("abtest")
    results, peeks = abtest.analyse(df), abtest.peeking(df)
    results.to_parquet(d / "results.parquet")
    peeks.to_parquet(d / "peeking.parquet")
    # p-value path of the most-watched example for the app chart
    curve = df[(df["experiment_id"] == results.sort_values("p").iloc[0]["experiment_id"])].copy()
    curve["p"] = [
        abtest.welch_z(r.mean_c, r.mean_t, r.variance_c, r.variance_t, r.count_c, r.count_t).p
        for r in curve.itertuples()
    ]
    curve.to_parquet(d / "example_curve.parquet")
    res = abtest.summary(results, peeks)
    _write_json(d / "summary.json", res)
    return res


def run_forecast(ctx: Context) -> dict[str, Any]:
    series, d = forecast.daily_orders(ctx.table("olist_orders")), ctx.dir("forecast")
    bt = forecast.backtest(series, folds=2 if ctx.sample else 6)
    fc, half = forecast.final_forecast(series)
    series.to_parquet(d / "series.parquet")
    bt.to_parquet(d / "backtest.parquet")
    fc.to_parquet(d / "forecast.parquet")
    by_model = bt.groupby("model")[["mae", "wape", "smape", "bias"]].mean()
    res = {
        "horizon_days": forecast.HORIZON,
        "folds": int(bt["fold"].nunique()),
        "by_model": by_model.round(4).to_dict("index"),
        "best_model": str(by_model["wape"].idxmin()),
        "interval80_halfwidth": half,
        "prophet_coverage80": float(bt.loc[bt["model"] == "prophet", "coverage80"].mean()),
    }
    _write_json(d / "summary.json", res)
    return res


def run_churn(ctx: Context) -> dict[str, Any]:
    import shap

    tx, d = ctx.table("retail_tx"), ctx.dir("churn")
    sp = churn.make_split(tx, first_cutoff="2011-01-01" if ctx.sample else "2010-06-01")
    y = sp.test["churned"].to_numpy()
    res: dict[str, Any] = {
        "train_rows": len(sp.train),
        "test_rows": len(sp.test),
        "test_cutoff": str(sp.test["cutoff"].iloc[0].date()),
        "label_days": churn.LABEL_DAYS,
        "models": {},
    }
    fitted = {}
    for name, model in churn.models().items():
        model.fit(sp.train[churn.FEATURES], sp.train["churned"])
        p = model.predict_proba(sp.test[churn.FEATURES])[:, 1]
        res["models"][name] = churn.evaluate(y, p)
        fitted[name] = (model, p)
    best = max(res["models"], key=lambda k: res["models"][k]["pr_auc"])
    model, p = fitted[best]
    res["best_model"] = best
    joblib.dump({"model": model, "features": churn.FEATURES, "name": best}, d / "model.joblib")
    churn.calibration(y, p).to_parquet(d / "calibration.parquet")
    churn.campaign_value(y, p).to_parquet(d / "campaign.parquet")
    scored = sp.test[["customer_id", *churn.FEATURES, "churned"]].assign(score=p)
    scored.to_parquet(d / "test_scores.parquet")

    xgb = fitted["xgboost"][0]
    sample = sp.test[churn.FEATURES].sample(min(2000, len(sp.test)), random_state=7)
    sv = shap.TreeExplainer(xgb).shap_values(sample)
    pd.DataFrame({"feature": churn.FEATURES, "mean_abs_shap": np.abs(sv).mean(axis=0)}).sort_values(
        "mean_abs_shap", ascending=False
    ).to_parquet(d / "shap_global.parquet")
    pd.DataFrame(sv, columns=churn.FEATURES, index=sample.index).assign(
        customer_id=sp.test.loc[sample.index, "customer_id"].to_numpy()
    ).to_parquet(d / "shap_values.parquet")
    sample.assign(customer_id=sp.test.loc[sample.index, "customer_id"].to_numpy()).to_parquet(
        d / "shap_features.parquet"
    )
    _write_json(d / "summary.json", res)
    return res


def run_nlp(ctx: Context) -> dict[str, Any]:
    rv, d = ctx.table("olist_reviews"), ctx.dir("nlp")
    sp = nlp.split(rv)
    if ctx.sample:
        sp = nlp.SentimentSplit(
            sp.train.sample(3000, random_state=7).reset_index(drop=True),
            sp.test.sample(600, random_state=7).reset_index(drop=True),
        )
    table, fitted, _, _ = nlp.compare(sp)
    table.to_parquet(d / "metrics.parquet")
    joblib.dump(fitted["tfidf_logreg"], d / "sentiment_tfidf.joblib")
    best = table.sort_values("macro_f1", ascending=False).iloc[0]
    res = {
        "train_reviews": len(sp.train),
        "test_reviews": len(sp.test),
        "split_at": nlp.SPLIT_AT,
        "class_share_test": sp.test["sentiment"].value_counts(normalize=True).round(4).to_dict(),
        "models": table.set_index("model").round(4).to_dict("index"),
        "best_model": str(best["model"]),
    }
    _write_json(d / "summary.json", res)
    return res


def run_topics(ctx: Context) -> dict[str, Any]:
    """Complaint themes in negative reviews after the sentiment split date."""
    rv, d = ctx.table("olist_reviews"), ctx.dir("topics")
    neg = nlp.split(rv).test.query("sentiment == 'negative'")
    if ctx.sample:
        neg = neg.sample(min(600, len(neg)), random_state=7)
    texts = neg["text"].tolist()
    table, ids = nlp.topics(texts, nlp.embed(texts))
    table.to_parquet(d / "topics.parquet")
    pd.DataFrame({"text": texts, "topic": ids}).to_parquet(d / "negative_topics.parquet")
    res = {
        "negative_reviews": len(texts),
        "topics": len(table),
        "by_label": table.groupby("label")["reviews"].sum().sort_values(ascending=False).to_dict(),
    }
    _write_json(d / "summary.json", res)
    return res


STAGES: dict[str, tuple[Callable[[Context], dict[str, Any]], list[str]]] = {
    "stats": (run_stats, ["olist_orders"]),
    "abtest": (run_abtest, ["asos"]),
    "forecast": (run_forecast, ["olist_orders"]),
    "churn": (run_churn, ["retail_tx"]),
    "nlp": (run_nlp, ["olist_reviews"]),
    "topics": (run_topics, ["olist_reviews"]),
}


def run(
    stages: list[str] | None = None, sample: bool = False, force: bool = False, out: Path = ARTIFACTS
) -> dict[str, Any]:
    fetch_all(RAW)
    if not all((PROCESSED / f"{t}.parquet").exists() for t in ("olist_orders", "olist_reviews", "asos", "retail_tx")):
        prepare_all(RAW, PROCESSED)
    ctx = Context(out, sample)
    summary: dict[str, Any] = {}
    for name in stages or list(STAGES):
        fn, inputs = STAGES[name]
        key = _hash_inputs([PROCESSED / f"{t}.parquet" for t in inputs], f"{CODE_VERSION}:{name}:{sample}")
        done = ctx.manifest.get(name, {})
        if not force and done.get("key") == key and (ctx.out / name / "summary.json").exists():
            log.info("%s: inputs unchanged, skipped", name)
            summary[name] = json.loads((ctx.out / name / "summary.json").read_text())
            continue
        t = time.perf_counter()
        summary[name] = fn(ctx)
        ctx.manifest[name] = {"key": key, "seconds": round(time.perf_counter() - t, 1), "sample": sample}
        _write_json(ctx.manifest_path, ctx.manifest)
        log.info("%s: done in %.1fs", name, ctx.manifest[name]["seconds"])
    _write_json(ctx.out / "metrics.json", summary)
    return summary
