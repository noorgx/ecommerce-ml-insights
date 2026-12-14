"""EDA and hypothesis tests on Olist orders: does late delivery lower review scores?"""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats


def overview(orders: pd.DataFrame) -> dict[str, float | int | str]:
    o = orders
    return {
        "orders": len(o),
        "customers": int(o["customer_unique_id"].nunique()),
        "repeat_customer_share": float((o.groupby("customer_unique_id").size() > 1).mean()),
        "revenue_brl": float(o["revenue"].sum()),
        "avg_order_brl": float(o["revenue"].mean()),
        "late_share": float((o["delay_days"] > 0).mean()),
        "mean_review": float(o["review_score"].mean()),
        "first_day": o["purchased_at"].min().date().isoformat(),
        "last_day": o["purchased_at"].max().date().isoformat(),
    }


def delay_buckets(orders: pd.DataFrame) -> pd.DataFrame:
    o = orders.dropna(subset=["delay_days", "review_score"])
    bins = [-np.inf, -7, 0, 3, 7, 14, np.inf]
    labels = ["7+ days early", "0-7 days early", "1-3 days late", "4-7 days late", "8-14 days late", "15+ days late"]
    b = pd.cut(o["delay_days"], bins=bins, labels=labels)
    return (
        o.groupby(b, observed=True)["review_score"]
        .agg(orders="size", mean_score="mean", one_star_share=lambda s: (s == 1).mean())
        .reset_index(names="delivery")
    )


def late_vs_on_time(orders: pd.DataFrame, seed: int = 7, n_boot: int = 2000) -> dict[str, float]:
    o = orders.dropna(subset=["delay_days", "review_score"])
    late = o.loc[o["delay_days"] > 0, "review_score"].to_numpy()
    on_time = o.loc[o["delay_days"] <= 0, "review_score"].to_numpy()
    rho, rho_p = stats.spearmanr(o["delay_days"], o["review_score"])
    mw = stats.mannwhitneyu(late, on_time, alternative="less")
    # Rank-biserial correlation as effect size for Mann-Whitney.
    rank_biserial = 1 - 2 * mw.statistic / (len(late) * len(on_time))
    table = pd.crosstab(o["delay_days"] > 0, o["review_score"] <= 2)
    chi2, chi_p, _, _ = stats.chi2_contingency(table)
    cramers_v = float(np.sqrt(chi2 / (table.to_numpy().sum() * (min(table.shape) - 1))))
    rng = np.random.default_rng(seed)
    boots = [rng.choice(on_time, len(on_time)).mean() - rng.choice(late, len(late)).mean() for _ in range(n_boot)]
    return {
        "late_orders": len(late),
        "on_time_orders": len(on_time),
        "mean_score_late": float(late.mean()),
        "mean_score_on_time": float(on_time.mean()),
        "score_drop": float(on_time.mean() - late.mean()),
        "score_drop_ci_low": float(np.percentile(boots, 2.5)),
        "score_drop_ci_high": float(np.percentile(boots, 97.5)),
        "spearman_rho": float(rho),
        "spearman_p": float(rho_p),
        "mannwhitney_p": float(mw.pvalue),
        "rank_biserial": float(rank_biserial),
        "chi2_p": float(chi_p),
        "cramers_v": cramers_v,
        "bad_review_share_late": float((late <= 2).mean()),
        "bad_review_share_on_time": float((on_time <= 2).mean()),
    }


def monthly(orders: pd.DataFrame) -> pd.DataFrame:
    m = orders.set_index("purchased_at").resample("MS").agg(orders=("order_id", "count"), revenue=("revenue", "sum"))
    return m.reset_index().rename(columns={"purchased_at": "month"})


def top_categories(orders: pd.DataFrame, n: int = 10) -> pd.DataFrame:
    g = orders.groupby("category").agg(
        orders=("order_id", "count"), revenue=("revenue", "sum"), mean_score=("review_score", "mean")
    )
    return g.sort_values("revenue", ascending=False).head(n).reset_index()
