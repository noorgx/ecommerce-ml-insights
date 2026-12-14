import numpy as np
import pandas as pd

from shopml import forecast


def _series(days: int = 200) -> pd.DataFrame:
    ds = pd.date_range("2017-01-01", periods=days, freq="D")
    y = 100 + 20 * (ds.day_of_week == 0) + np.arange(days) * 0.2
    return pd.DataFrame({"ds": ds, "orders": y, "revenue": y * 10})


def test_metrics() -> None:
    m = forecast.metrics(np.array([100.0, 200.0]), np.array([110.0, 180.0]))
    assert m["mae"] == 15.0
    assert abs(m["wape"] - 0.1) < 1e-9


def test_backtest_folds_never_train_on_test_days() -> None:
    seen = []

    def spy(train: pd.DataFrame, future: pd.DatetimeIndex) -> pd.DataFrame:
        assert train["ds"].max() < future.min()
        seen.append(len(future))
        return pd.DataFrame({"ds": future, "yhat": np.full(len(future), train["orders"].mean())})

    bt = forecast.backtest(_series(), folds=3, models={"spy": spy})
    assert len(bt) == 3 and seen == [forecast.HORIZON] * 3


def test_xgboost_learns_weekly_pattern() -> None:
    s = _series(300)
    fc = forecast.xgb_model(s.iloc[:-28], pd.DatetimeIndex(s["ds"].iloc[-28:]))
    assert forecast.metrics(s["orders"].iloc[-28:].to_numpy(), fc["yhat"].to_numpy())["wape"] < 0.1


def test_conformal_halfwidth_covers_share() -> None:
    r = np.arange(1, 101, dtype=float)
    assert forecast.conformal_halfwidth(r, 0.8) == 81.0


def test_black_friday_in_holidays() -> None:
    h = forecast.br_holidays(range(2017, 2018))
    assert pd.Timestamp("2017-11-24") in set(h["ds"])
