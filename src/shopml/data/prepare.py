"""Raw files -> validated, cleaned parquet tables. Each table has a pandera contract."""

from __future__ import annotations

import logging
import zipfile
from pathlib import Path

import pandas as pd
import pandera.pandas as pa

from shopml.config import PROCESSED, RAW

log = logging.getLogger(__name__)

# ---- contracts ---------------------------------------------------------------
ORDERS = pa.DataFrameSchema(
    {
        "order_id": pa.Column(str, unique=True),
        "customer_unique_id": pa.Column(str),
        "purchased_at": pa.Column("datetime64[ns]"),
        "delivered_at": pa.Column("datetime64[ns]", nullable=True),
        "estimated_at": pa.Column("datetime64[ns]"),
        "items": pa.Column(int, pa.Check.ge(1)),
        "revenue": pa.Column(float, pa.Check.gt(0)),
        "freight": pa.Column(float, pa.Check.ge(0)),
        "category": pa.Column(str, nullable=True),
        "state": pa.Column(str, pa.Check.str_length(2, 2)),
        "review_score": pa.Column(float, pa.Check.isin([1, 2, 3, 4, 5]), nullable=True),
        "delay_days": pa.Column(float, nullable=True),
    },
    strict=True,
)

REVIEWS = pa.DataFrameSchema(
    {
        "review_id": pa.Column(str),
        "order_id": pa.Column(str),
        "score": pa.Column(int, pa.Check.isin([1, 2, 3, 4, 5])),
        "text": pa.Column(str, pa.Check.str_length(min_value=1)),
        "sentiment": pa.Column(str, pa.Check.isin(["negative", "neutral", "positive"])),
        "created_at": pa.Column("datetime64[ns]"),
    },
    strict=True,
)

RETAIL = pa.DataFrameSchema(
    {
        "invoice": pa.Column(str),
        "stock_code": pa.Column(str),
        "quantity": pa.Column(int, pa.Check.gt(0)),
        "price": pa.Column(float, pa.Check.gt(0)),
        "invoiced_at": pa.Column("datetime64[ns]"),
        "customer_id": pa.Column(str),
        "country": pa.Column(str),
        "amount": pa.Column(float, pa.Check.gt(0)),
    },
    strict=True,
)

ASOS = pa.DataFrameSchema(
    {
        "experiment_id": pa.Column(str),
        "variant_id": pa.Column(int, pa.Check.ge(0)),  # 0 is a real arm in experiment 54a85a
        "metric_id": pa.Column(int, pa.Check.isin([1, 2, 3, 4])),
        "time_since_start": pa.Column(float, pa.Check.gt(0)),
        "count_c": pa.Column(float, pa.Check.gt(0)),
        "count_t": pa.Column(float, pa.Check.gt(0)),
        "mean_c": pa.Column(float),
        "mean_t": pa.Column(float),
        "variance_c": pa.Column(float, pa.Check.ge(0)),
        "variance_t": pa.Column(float, pa.Check.ge(0)),
    },
    strict=True,
)


def score_to_sentiment(score: int) -> str:
    """1-2 stars negative, 3 neutral, 4-5 positive (common convention for 5-star reviews)."""
    return "negative" if score <= 2 else "neutral" if score == 3 else "positive"


# ---- builders ----------------------------------------------------------------
def build_olist(raw: Path = RAW) -> tuple[pd.DataFrame, pd.DataFrame]:
    ts = ["order_purchase_timestamp", "order_delivered_customer_date", "order_estimated_delivery_date"]
    orders = pd.read_csv(raw / "olist_orders_dataset.csv", parse_dates=ts)
    items = pd.read_csv(raw / "olist_order_items_dataset.csv")
    products = pd.read_csv(raw / "olist_products_dataset.csv", usecols=["product_id", "product_category_name"])
    names = pd.read_csv(raw / "product_category_name_translation.csv")
    customers = pd.read_csv(
        raw / "olist_customers_dataset.csv", usecols=["customer_id", "customer_unique_id", "customer_state"]
    )
    reviews = pd.read_csv(raw / "olist_order_reviews_dataset.csv", parse_dates=["review_creation_date"])

    products = products.merge(names, on="product_category_name", how="left")
    items = items.merge(products, on="product_id", how="left")
    per_order = items.groupby("order_id").agg(
        items=("order_item_id", "count"),
        revenue=("price", "sum"),
        freight=("freight_value", "sum"),
        category=("product_category_name_english", lambda s: s.mode().iat[0] if s.notna().any() else None),
    )
    # One review per order: keep the latest answer.
    last_review = reviews.sort_values("review_creation_date").drop_duplicates("order_id", keep="last")

    df = (
        orders[orders["order_status"] == "delivered"]
        .merge(customers, on="customer_id", how="inner")
        .merge(per_order, on="order_id", how="inner")
        .merge(last_review[["order_id", "review_score"]], on="order_id", how="left")
    )
    df = df.rename(
        columns={
            "order_purchase_timestamp": "purchased_at",
            "order_delivered_customer_date": "delivered_at",
            "order_estimated_delivery_date": "estimated_at",
            "customer_state": "state",
        }
    )
    df["delay_days"] = (df["delivered_at"] - df["estimated_at"]).dt.total_seconds() / 86400
    df["review_score"] = df["review_score"].astype(float)
    df["items"] = df["items"].astype(int)
    df = df[list(ORDERS.columns)]
    df = ORDERS.validate(df)

    rv = reviews.copy()
    title = rv["review_comment_title"].fillna("").str.strip()
    msg = rv["review_comment_message"].fillna("").str.strip()
    rv["text"] = (title + ". " + msg).str.strip(". ").str.replace(r"\s+", " ", regex=True)
    rv = rv[rv["text"].str.len() > 0]
    rv = rv.drop_duplicates("review_id")
    out = pd.DataFrame(
        {
            "review_id": rv["review_id"],
            "order_id": rv["order_id"],
            "score": rv["review_score"].astype(int),
            "text": rv["text"],
            "sentiment": rv["review_score"].map(score_to_sentiment),
            "created_at": rv["review_creation_date"],
        }
    )
    return df.reset_index(drop=True), REVIEWS.validate(out).reset_index(drop=True)


def build_retail(raw: Path = RAW) -> pd.DataFrame:
    with zipfile.ZipFile(raw / "online_retail_ii.zip") as z, z.open("online_retail_II.xlsx") as f:
        sheets = pd.read_excel(f, sheet_name=None, dtype={"Invoice": str, "StockCode": str, "Customer ID": str})
    df = pd.concat(sheets.values(), ignore_index=True)
    n0 = len(df)
    df = df.dropna(subset=["Customer ID"])
    df = df[~df["Invoice"].str.startswith("C")]  # cancellations
    df = df[(df["Quantity"] > 0) & (df["Price"] > 0)]
    df = df.drop_duplicates()
    log.info("retail: %s rows -> %s after cleaning", n0, len(df))
    out = pd.DataFrame(
        {
            "invoice": df["Invoice"],
            "stock_code": df["StockCode"],
            "quantity": df["Quantity"].astype(int),
            "price": df["Price"].astype(float),
            "invoiced_at": pd.to_datetime(df["InvoiceDate"]),
            "customer_id": df["Customer ID"].str.replace(r"\.0$", "", regex=True),
            "country": df["Country"],
        }
    )
    out["amount"] = out["quantity"] * out["price"]
    return RETAIL.validate(out).reset_index(drop=True)


def build_asos(raw: Path = RAW) -> pd.DataFrame:
    df = pd.read_parquet(raw / "asos_digital_experiments_dataset.parquet")
    # Untestable checkpoints: no users (8 rows of 64dc88) or a missing variance (779 rows, 9 experiments).
    bad = (df["count_c"] <= 0) | (df["count_t"] <= 0) | df["variance_c"].isna() | df["variance_t"].isna()
    if bad.any():
        log.info("asos: dropping %s untestable checkpoints of %s", int(bad.sum()), len(df))
    return ASOS.validate(df[~bad].reset_index(drop=True))


def prepare_all(raw: Path = RAW, out: Path = PROCESSED) -> dict[str, int]:
    out.mkdir(parents=True, exist_ok=True)
    orders, reviews = build_olist(raw)
    tables = {"olist_orders": orders, "olist_reviews": reviews, "asos": build_asos(raw)}
    retail_path = out / "retail_tx.parquet"
    if not retail_path.exists():  # the xlsx parse takes ~2 min; built once
        build_retail(raw).to_parquet(retail_path, index=False)
    for name, df in tables.items():
        df.to_parquet(out / f"{name}.parquet", index=False)
    counts = {k: len(v) for k, v in tables.items()}
    counts["retail_tx"] = len(pd.read_parquet(retail_path, columns=["invoice"]))
    return counts
