"""A/B test analysis on summary statistics (ASOS: counts, means, variances per checkpoint).

All tests are two-sided Welch z-tests on the difference of means; samples are in the
hundreds of thousands, so the normal approximation holds.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy import stats

ALPHA = 0.05
KEYS = ["experiment_id", "variant_id", "metric_id"]


@dataclass(frozen=True)
class WelchResult:
    diff: float
    se: float
    z: float
    p: float
    ci_low: float
    ci_high: float


def welch_z(
    mean_c: float, mean_t: float, var_c: float, var_t: float, n_c: float, n_t: float, alpha: float = ALPHA
) -> WelchResult:
    diff = mean_t - mean_c
    se = float(np.sqrt(var_c / n_c + var_t / n_t))
    z = diff / se if se > 0 else 0.0
    p = float(2 * stats.norm.sf(abs(z)))
    q = float(stats.norm.ppf(1 - alpha / 2))
    return WelchResult(diff, se, z, p, diff - q * se, diff + q * se)


def mde(var_c: float, var_t: float, n_c: float, n_t: float, alpha: float = ALPHA, power: float = 0.8) -> float:
    """Smallest absolute difference detectable with the given power (two-sided)."""
    se = np.sqrt(var_c / n_c + var_t / n_t)
    return float((stats.norm.ppf(1 - alpha / 2) + stats.norm.ppf(power)) * se)


def benjamini_hochberg(p: np.ndarray, q: float = ALPHA) -> np.ndarray:
    """Boolean mask of discoveries controlling the false discovery rate at q."""
    p = np.asarray(p, dtype=float)
    m = len(p)
    order = np.argsort(p)
    thresh = q * (np.arange(1, m + 1) / m)
    passed = p[order] <= thresh
    k = np.max(np.nonzero(passed)[0]) + 1 if passed.any() else 0
    out = np.zeros(m, dtype=bool)
    out[order[:k]] = True
    return out


def srm_p(n_c: float, n_t: float, expected_ratio: float = 1.0) -> float:
    """Sample ratio mismatch: chi-square against the expected treatment/control split."""
    total = n_c + n_t
    exp_c = total / (1 + expected_ratio)
    exp_t = total - exp_c
    return float(stats.chisquare([n_c, n_t], [exp_c, exp_t]).pvalue)


def analyse(df: pd.DataFrame) -> pd.DataFrame:
    """One row per experiment x variant x metric at the final checkpoint."""
    final = df.sort_values("time_since_start").groupby(KEYS, as_index=False).last()
    rows = []
    for r in final.itertuples(index=False):
        w = welch_z(r.mean_c, r.mean_t, r.variance_c, r.variance_t, r.count_c, r.count_t)
        rows.append(
            {
                "experiment_id": r.experiment_id,
                "variant_id": r.variant_id,
                "metric_id": r.metric_id,
                "days": r.time_since_start,
                "n_control": int(r.count_c),
                "n_treatment": int(r.count_t),
                "mean_control": r.mean_c,
                "mean_treatment": r.mean_t,
                "lift_pct": 100 * w.diff / r.mean_c if r.mean_c else np.nan,
                "ci_low_pct": 100 * w.ci_low / r.mean_c if r.mean_c else np.nan,
                "ci_high_pct": 100 * w.ci_high / r.mean_c if r.mean_c else np.nan,
                "z": w.z,
                "p": w.p,
                "mde_pct": 100 * mde(r.variance_c, r.variance_t, r.count_c, r.count_t) / r.mean_c
                if r.mean_c
                else np.nan,
                "srm_ratio": r.count_t / r.count_c,
            }
        )
    out = pd.DataFrame(rows)
    out["significant_raw"] = out["p"] < ALPHA
    out["significant_bh"] = benjamini_hochberg(out["p"].to_numpy())
    return out


def peeking(df: pd.DataFrame) -> pd.DataFrame:
    """How often a daily look shows p < 0.05 while the final result does not.

    A test that is stopped at the first significant look ships these as false wins.
    """
    rows = []
    for key, g in df.sort_values("time_since_start").groupby(KEYS):
        p = np.array(
            [
                welch_z(r.mean_c, r.mean_t, r.variance_c, r.variance_t, r.count_c, r.count_t).p
                for r in g.itertuples(index=False)
            ]
        )
        rows.append(
            {
                "experiment_id": key[0],
                "variant_id": key[1],
                "metric_id": key[2],
                "looks": len(p),
                "ever_significant": bool((p < ALPHA).any()),
                "final_significant": bool(p[-1] < ALPHA),
            }
        )
    out = pd.DataFrame(rows)
    out["false_early_win"] = out["ever_significant"] & ~out["final_significant"]
    return out


def summary(results: pd.DataFrame, peeks: pd.DataFrame) -> dict[str, float | int]:
    return {
        "experiments": int(results["experiment_id"].nunique()),
        "tests": len(results),
        "significant_raw": int(results["significant_raw"].sum()),
        "significant_bh": int(results["significant_bh"].sum()),
        "median_mde_pct": float(results["mde_pct"].abs().median()),
        "median_days": float(results["days"].median()),
        "peeking_ever_significant": int(peeks["ever_significant"].sum()),
        "peeking_false_early_wins": int(peeks["false_early_win"].sum()),
    }
