"""Paths and pinned data sources. Data is downloaded at run time, never committed."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(os.environ.get("SHOPML_ROOT", Path(__file__).resolve().parents[2]))
RAW = ROOT / "data" / "raw"
PROCESSED = ROOT / "data" / "processed"
ARTIFACTS = Path(os.environ.get("SHOPML_ARTIFACTS", ROOT / "artifacts"))

OLIST_COMMIT = "d9e49802f3e92d09ee94ab9ccc5e457f207a8959"
_OLIST = f"https://raw.githubusercontent.com/olist/work-at-olist-data/{OLIST_COMMIT}/datasets"


@dataclass(frozen=True)
class Source:
    name: str
    url: str
    sha256: str
    license: str


SOURCES: tuple[Source, ...] = (
    Source(
        "olist_orders_dataset.csv",
        f"{_OLIST}/olist_orders_dataset.csv",
        "8df58ef3d2d7e9944010f7beecd9b75367f5588ec6e3c91cec19ae3345ef9ecf",
        "MIT (Olist repo)",
    ),
    Source(
        "olist_order_items_dataset.csv",
        f"{_OLIST}/olist_order_items_dataset.csv",
        "4f6abdbbc94036d0df4a76fa0520c072e31a40119d70f7f370fba1e2285d2bcb",
        "MIT (Olist repo)",
    ),
    Source(
        "olist_order_reviews_dataset.csv",
        f"{_OLIST}/olist_order_reviews_dataset.csv",
        "012b61c7593e34f51fa614efdf802b9c7056ce6aae5307ddb93236e7cfc797d7",
        "MIT (Olist repo)",
    ),
    Source(
        "olist_products_dataset.csv",
        f"{_OLIST}/olist_products_dataset.csv",
        "3e6569628a17fbc75fd206ee357b59e20364b9afa90f5b6cd5b4d624c58aa9cc",
        "MIT (Olist repo)",
    ),
    Source(
        "olist_customers_dataset.csv",
        f"{_OLIST}/olist_customers_dataset.csv",
        "c26c17f59f3027a6a0dbeb8f1fa373c38f3323ecc84f225a8f4820e5bb288df8",
        "MIT (Olist repo)",
    ),
    Source(
        "product_category_name_translation.csv",
        f"{_OLIST}/product_category_name_translation.csv",
        "a81f0d1f27b27e7293f761bc79e3ce8f348ee39c4b3ed3e49bde38f478586278",
        "MIT (Olist repo)",
    ),
    Source(
        "online_retail_ii.zip",
        "https://archive.ics.uci.edu/static/public/502/online+retail+ii.zip",
        "572e36277c2390fbfde10664750731e0a86f55e33470d91919085f0408e67bfb",
        "CC BY 4.0 (UCI, Chen 2012)",
    ),
    Source(
        "asos_digital_experiments_dataset.parquet",
        "https://osf.io/download/62t7f/",
        "bdf88b27185d3f7e65912cbb421129a32ae347c2fb0d9442fe54d74266551524",
        "CC BY 4.0 (ASOS, Liu et al. 2021)",
    ),
)
