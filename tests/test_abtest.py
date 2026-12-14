import numpy as np
import pandas as pd
from scipy import stats
from statsmodels.stats.multitest import multipletests

from shopml import abtest


def test_welch_matches_scipy_for_large_samples() -> None:
    r = abtest.welch_z(0.10, 0.102, 0.09, 0.0916, 200_000, 200_000)
    t = stats.ttest_ind_from_stats(0.102, np.sqrt(0.0916), 200_000, 0.10, np.sqrt(0.09), 200_000, equal_var=False)
    assert abs(r.p - t.pvalue) < 1e-4
    assert r.ci_low < r.diff < r.ci_high


def test_benjamini_hochberg_matches_statsmodels() -> None:
    rng = np.random.default_rng(1)
    p = np.concatenate([rng.uniform(0, 0.01, 20), rng.uniform(0, 1, 200)])
    expected = multipletests(p, alpha=0.05, method="fdr_bh")[0]
    assert (abtest.benjamini_hochberg(p) == expected).all()


def test_mde_gives_about_80_percent_power() -> None:
    rng = np.random.default_rng(2)
    n, sd = 5_000, 1.0
    effect = abtest.mde(sd**2, sd**2, n, n)
    hits = 0
    for _ in range(400):
        c, t = rng.normal(0, sd, n), rng.normal(effect, sd, n)
        hits += abtest.welch_z(c.mean(), t.mean(), c.var(ddof=1), t.var(ddof=1), n, n).p < 0.05
    assert 0.74 < hits / 400 < 0.86


def test_srm_flags_a_broken_split() -> None:
    assert abtest.srm_p(50_000, 50_100) > 0.05
    assert abtest.srm_p(50_000, 52_000) < 1e-6


def test_peeking_marks_early_wins_that_fade() -> None:
    rows = []
    for t, (mt) in enumerate([0.12, 0.105, 0.1005]):  # big early gap that shrinks to nothing
        rows.append(
            {
                "experiment_id": "x",
                "variant_id": 1,
                "metric_id": 1,
                "time_since_start": t + 1.0,
                "count_c": 1e5 * (t + 1),
                "count_t": 1e5 * (t + 1),
                "mean_c": 0.1,
                "mean_t": mt,
                "variance_c": 0.09,
                "variance_t": 0.09,
            }
        )
    peeks = abtest.peeking(pd.DataFrame(rows))
    assert peeks.loc[0, "ever_significant"] and not peeks.loc[0, "final_significant"]
    assert peeks.loc[0, "false_early_win"]
