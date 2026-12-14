"""Customer churn on UCI Online Retail II.

Snapshot on a cutoff date: features from purchases before the cutoff only; label = no
purchase in the next 90 days. Train on earlier cutoffs whose label window closes before
the test cutoff, so nothing from the test period leaks into training.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, brier_score_loss, roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from xgboost import XGBClassifier

LABEL_DAYS = 90
HISTORY_DAYS = 365
FEATURES = [
    "recency_days",
    "tenure_days",
    "invoices_365",
    "amount_365",
    "invoices_90",
    "amount_90",
    "avg_basket",
    "products_365",
    "avg_gap_days",
    "trend_90",
    "is_uk",
    "month_sin",
    "month_cos",
]


def snapshot(tx: pd.DataFrame, cutoff: pd.Timestamp) -> pd.DataFrame:
    """One row per customer active in the year before `cutoff`. Uses only rows before it."""
    past = tx[tx["invoiced_at"] < cutoff]
    year = past[past["invoiced_at"] >= cutoff - pd.Timedelta(days=HISTORY_DAYS)]
    q = past[past["invoiced_at"] >= cutoff - pd.Timedelta(days=LABEL_DAYS)]
    inv = year.groupby(["customer_id", "invoice"], as_index=False).agg(
        at=("invoiced_at", "min"), amount=("amount", "sum")
    )

    g = inv.groupby("customer_id")
    f = pd.DataFrame(
        {
            "invoices_365": g.size(),
            "amount_365": g["amount"].sum(),
            "avg_basket": g["amount"].mean(),
            "last_at": g["at"].max(),
        }
    )
    gaps = inv.sort_values("at").groupby("customer_id")["at"].apply(lambda s: s.diff().dt.days.mean())
    f["avg_gap_days"] = gaps.fillna(HISTORY_DAYS)
    first = past.groupby("customer_id")["invoiced_at"].min()
    f["tenure_days"] = (cutoff - first.reindex(f.index)).dt.days
    f["recency_days"] = (cutoff - f["last_at"]).dt.days
    qa = q.groupby("customer_id").agg(invoices_90=("invoice", "nunique"), amount_90=("amount", "sum"))
    f = f.join(qa).fillna({"invoices_90": 0, "amount_90": 0.0})
    f["products_365"] = year.groupby("customer_id")["stock_code"].nunique()
    f["trend_90"] = f["amount_90"] / (f["amount_365"] / 4).clip(lower=1e-9)
    country = past.sort_values("invoiced_at").groupby("customer_id")["country"].last()
    f["is_uk"] = (country.reindex(f.index) == "United Kingdom").astype(int)

    future = tx[(tx["invoiced_at"] >= cutoff) & (tx["invoiced_at"] < cutoff + pd.Timedelta(days=LABEL_DAYS))]
    # Season of the snapshot: churn over Sep-Nov is lower (pre-Christmas buying).
    f["month_sin"] = np.sin(2 * np.pi * cutoff.month / 12)
    f["month_cos"] = np.cos(2 * np.pi * cutoff.month / 12)
    f["churned"] = (~f.index.isin(future["customer_id"].unique())).astype(int)
    f["cutoff"] = cutoff
    return f.drop(columns=["last_at"]).reset_index()


@dataclass(frozen=True)
class Split:
    train: pd.DataFrame
    test: pd.DataFrame


def make_split(tx: pd.DataFrame, test_cutoff: str = "2011-09-01", first_cutoff: str = "2010-06-01") -> Split:
    test_at = pd.Timestamp(test_cutoff)
    last_train = test_at - pd.Timedelta(days=LABEL_DAYS)  # label window must close before the test snapshot
    cutoffs = pd.date_range(first_cutoff, last_train, freq="MS")
    train = pd.concat([snapshot(tx, c) for c in cutoffs], ignore_index=True)
    return Split(train=train, test=snapshot(tx, test_at))


def models() -> dict[str, object]:
    return {
        "logistic": make_pipeline(StandardScaler(), LogisticRegression(max_iter=2000, class_weight="balanced")),
        "xgboost": XGBClassifier(
            n_estimators=500,
            max_depth=4,
            learning_rate=0.03,
            subsample=0.9,
            colsample_bytree=0.8,
            min_child_weight=5,
            reg_lambda=1.0,
            eval_metric="logloss",
            random_state=7,
        ),
    }


def top_decile_lift(y: np.ndarray, p: np.ndarray) -> float:
    k = max(1, len(p) // 10)
    top = np.argsort(-p)[:k]
    return float(y[top].mean() / y.mean())


def evaluate(y: np.ndarray, p: np.ndarray) -> dict[str, float]:
    return {
        "roc_auc": float(roc_auc_score(y, p)),
        "pr_auc": float(average_precision_score(y, p)),
        "brier": float(brier_score_loss(y, p)),
        "top_decile_lift": top_decile_lift(y, p),
        "base_rate": float(y.mean()),
    }


def campaign_value(
    y: np.ndarray, p: np.ndarray, value: float = 120.0, cost: float = 5.0, save_rate: float = 0.2
) -> pd.DataFrame:
    """Expected net value of contacting the top x% by churn score (assumed value, cost and save rate)."""
    order = np.argsort(-p)
    rows = []
    for pct in (5, 10, 20, 30, 50):
        k = int(len(p) * pct / 100)
        churners = y[order[:k]].sum()
        rows.append(
            {
                "contact_top_pct": pct,
                "contacted": k,
                "churners_reached": int(churners),
                "net_value": float(churners * save_rate * value - k * cost),
            }
        )
    return pd.DataFrame(rows)


def calibration(y: np.ndarray, p: np.ndarray, bins: int = 10) -> pd.DataFrame:
    edges = np.quantile(p, np.linspace(0, 1, bins + 1))
    idx = np.clip(np.searchsorted(edges, p, side="right") - 1, 0, bins - 1)
    df = pd.DataFrame({"bin": idx, "p": p, "y": y})
    return df.groupby("bin").agg(predicted=("p", "mean"), observed=("y", "mean"), n=("y", "size")).reset_index()
