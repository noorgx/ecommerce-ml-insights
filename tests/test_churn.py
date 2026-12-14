import numpy as np
import pandas as pd

from shopml import churn


def _tx(rows: list[tuple[str, str, str, float]]) -> pd.DataFrame:
    df = pd.DataFrame(rows, columns=["customer_id", "invoice", "invoiced_at", "amount"])
    df["invoiced_at"] = pd.to_datetime(df["invoiced_at"])
    df["stock_code"], df["country"], df["quantity"], df["price"] = "A", "United Kingdom", 1, df["amount"]
    return df


BASE = [
    ("c1", "1", "2011-01-10", 10.0),
    ("c1", "2", "2011-03-01", 20.0),
    ("c1", "3", "2011-05-20", 30.0),
    ("c2", "4", "2011-02-01", 50.0),
]


def test_future_rows_change_only_the_label() -> None:
    cutoff = pd.Timestamp("2011-06-01")
    before = churn.snapshot(_tx(BASE), cutoff).set_index("customer_id")
    after = churn.snapshot(_tx([*BASE, ("c2", "9", "2011-07-01", 999.0)]), cutoff).set_index("customer_id")
    assert before[churn.FEATURES].equals(after[churn.FEATURES]), "features must not see purchases after the cutoff"
    assert before.loc["c2", "churned"] == 1 and after.loc["c2", "churned"] == 0


def test_feature_values() -> None:
    s = churn.snapshot(_tx(BASE), pd.Timestamp("2011-06-01")).set_index("customer_id")
    assert s.loc["c1", "recency_days"] == 12
    assert s.loc["c1", "invoices_365"] == 3
    assert s.loc["c1", "invoices_90"] == 1  # only May 20; Mar 1 is 92 days before the cutoff
    assert s.loc["c1", "amount_365"] == 60.0


def test_split_label_windows_close_before_test_cutoff() -> None:
    rng = np.random.default_rng(0)
    days = pd.date_range("2010-01-01", "2011-12-01", freq="D")
    rows = [
        (f"c{rng.integers(50)}", str(i), str(days[rng.integers(len(days))].date()), float(rng.integers(5, 50)))
        for i in range(3000)
    ]
    sp = churn.make_split(_tx(rows), test_cutoff="2011-09-01", first_cutoff="2010-06-01")
    assert (sp.train["cutoff"] + pd.Timedelta(days=churn.LABEL_DAYS) <= pd.Timestamp("2011-09-01")).all()


def test_lift_and_campaign() -> None:
    y = np.array([1] * 10 + [0] * 90)
    p = np.linspace(1, 0, 100)
    assert churn.top_decile_lift(y, p) == 10.0
    camp = churn.campaign_value(y, p, value=100, cost=1, save_rate=0.5)
    assert camp.loc[camp["contact_top_pct"] == 10, "churners_reached"].iat[0] == 10
