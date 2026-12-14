"""Daily order forecast for Olist: seasonal naive vs Prophet vs XGBoost, rolling-origin backtest."""

from __future__ import annotations

import logging
from collections.abc import Callable

import holidays
import numpy as np
import pandas as pd
from xgboost import XGBRegressor

log = logging.getLogger(__name__)
logging.getLogger("cmdstanpy").setLevel(logging.WARNING)
logging.getLogger("prophet").setLevel(logging.WARNING)

HORIZON = 28
START, END = "2017-01-01", "2018-08-15"  # outside this the series is sparse or truncated


def daily_orders(orders: pd.DataFrame) -> pd.DataFrame:
    s = orders.set_index("purchased_at").resample("D").agg(orders=("order_id", "count"), revenue=("revenue", "sum"))
    s = s.loc[START:END]
    return s.reset_index().rename(columns={"purchased_at": "ds"})


def br_holidays(years: range) -> pd.DataFrame:
    rows = [{"ds": pd.Timestamp(d), "holiday": name} for d, name in holidays.Brazil(years=years).items()]
    for y in years:  # Black Friday: Friday after the fourth Thursday of November
        thanksgiving = pd.Timestamp(f"{y}-11-01") + pd.offsets.WeekOfMonth(week=3, weekday=3)
        rows.append({"ds": thanksgiving + pd.Timedelta(days=1), "holiday": "Black Friday"})
    df = pd.DataFrame(rows)
    df["lower_window"], df["upper_window"] = -1, 2
    return df


# ---- models: fit on history, return HORIZON predictions ------------------------
def seasonal_naive(train: pd.DataFrame, future: pd.DatetimeIndex) -> pd.DataFrame:
    last_week = train["orders"].to_numpy()[-7:]
    yhat = np.resize(last_week, len(future))
    return pd.DataFrame({"ds": future, "yhat": yhat})


def prophet_model(train: pd.DataFrame, future: pd.DatetimeIndex) -> pd.DataFrame:
    """Settings from a backtest grid (README): additive, changepoint 0.5, log1p target.

    No setting beat the seasonal-naive baseline on WAPE; the log target gave the best
    interval coverage (0.71 vs 0.49 for the default).
    """
    from prophet import Prophet

    m = Prophet(
        holidays=br_holidays(range(2016, 2020)),
        weekly_seasonality=True,
        yearly_seasonality=False,
        daily_seasonality=False,
        interval_width=0.8,
        seasonality_mode="additive",
        changepoint_prior_scale=0.5,
    )
    tr = train.rename(columns={"orders": "y"})[["ds", "y"]].copy()
    tr["y"] = np.log1p(tr["y"])
    m.fit(tr)
    fc = m.predict(pd.DataFrame({"ds": future}))[["ds", "yhat", "yhat_lower", "yhat_upper"]]
    for c in ("yhat", "yhat_lower", "yhat_upper"):
        fc[c] = np.expm1(fc[c])
    return fc


LAGS = (28, 35, 42, 56)


def _features(df: pd.DataFrame) -> pd.DataFrame:
    hol = set(br_holidays(range(2016, 2020))["ds"])
    f = pd.DataFrame(index=df.index)
    for lag in LAGS:
        f[f"lag_{lag}"] = df["orders"].shift(lag)
    f["roll7_lag28"] = df["orders"].shift(HORIZON).rolling(7).mean()
    f["roll28_lag28"] = df["orders"].shift(HORIZON).rolling(28).mean()
    f["dow"] = df["ds"].dt.day_of_week
    f["dom"] = df["ds"].dt.day
    f["holiday"] = df["ds"].isin(hol).astype(int)
    f["t"] = np.arange(len(df))
    return f


def xgb_model(train: pd.DataFrame, future: pd.DatetimeIndex) -> pd.DataFrame:
    """Direct strategy: every feature is at least HORIZON days old, so no recursion."""
    full = pd.concat([train[["ds", "orders"]], pd.DataFrame({"ds": future, "orders": np.nan})], ignore_index=True)
    X = _features(full)
    tr = X.iloc[: len(train)].dropna()
    y = full.loc[tr.index, "orders"]
    model = XGBRegressor(
        n_estimators=400,
        max_depth=4,
        learning_rate=0.05,
        subsample=0.9,
        colsample_bytree=0.9,
        random_state=7,
        objective="reg:squarederror",
    )
    model.fit(tr, y)
    yhat = model.predict(X.iloc[len(train) :])
    return pd.DataFrame({"ds": future, "yhat": yhat})


MODELS: dict[str, Callable[[pd.DataFrame, pd.DatetimeIndex], pd.DataFrame]] = {
    "seasonal_naive": seasonal_naive,
    "prophet": prophet_model,
    "xgboost": xgb_model,
}


# ---- evaluation -------------------------------------------------------------
def metrics(y: np.ndarray, yhat: np.ndarray) -> dict[str, float]:
    err = yhat - y
    return {
        "mae": float(np.mean(np.abs(err))),
        "wape": float(np.sum(np.abs(err)) / np.sum(np.abs(y))),
        "smape": float(np.mean(2 * np.abs(err) / (np.abs(y) + np.abs(yhat) + 1e-9))),
        "bias": float(np.sum(err) / np.sum(y)),
    }


def backtest(series: pd.DataFrame, folds: int = 6, models: dict[str, Callable] | None = None) -> pd.DataFrame:
    """Rolling origin: each fold trains on everything before its origin and forecasts HORIZON days."""
    models = models or MODELS
    rows = []
    n = len(series)
    for k in range(folds, 0, -1):
        origin = n - k * HORIZON
        train, test = series.iloc[:origin], series.iloc[origin : origin + HORIZON]
        for name, fn in models.items():
            fc = fn(train, pd.DatetimeIndex(test["ds"]))
            m = metrics(test["orders"].to_numpy(), fc["yhat"].to_numpy())
            if "yhat_lower" in fc:
                inside = (test["orders"].to_numpy() >= fc["yhat_lower"].to_numpy()) & (
                    test["orders"].to_numpy() <= fc["yhat_upper"].to_numpy()
                )
                m["coverage80"] = float(inside.mean())
            rows.append({"fold": folds - k + 1, "origin": test["ds"].iloc[0].date().isoformat(), "model": name, **m})
            log.info("fold %s %s wape=%.3f", folds - k + 1, name, m["wape"])
    return pd.DataFrame(rows)


def conformal_halfwidth(residuals: np.ndarray, coverage: float = 0.8) -> float:
    """Split-conformal interval half-width from out-of-sample absolute errors."""
    r = np.sort(np.abs(residuals))
    k = int(np.ceil((len(r) + 1) * coverage)) - 1
    return float(r[min(k, len(r) - 1)])


def backtest_residuals(series: pd.DataFrame, folds: int = 6) -> np.ndarray:
    res = []
    n = len(series)
    for k in range(folds, 0, -1):
        origin = n - k * HORIZON
        train, test = series.iloc[:origin], series.iloc[origin : origin + HORIZON]
        fc = xgb_model(train, pd.DatetimeIndex(test["ds"]))
        res.append(test["orders"].to_numpy() - fc["yhat"].to_numpy())
    return np.concatenate(res)


def final_forecast(series: pd.DataFrame) -> tuple[pd.DataFrame, float]:
    """Next HORIZON days from XGBoost (best backtest WAPE) with 80% conformal intervals."""
    future = pd.date_range(series["ds"].iloc[-1] + pd.Timedelta(days=1), periods=HORIZON, freq="D")
    half = conformal_halfwidth(backtest_residuals(series))
    fc = xgb_model(series, future)
    fc["yhat_lower"] = (fc["yhat"] - half).clip(lower=0)
    fc["yhat_upper"] = fc["yhat"] + half
    return fc, half
