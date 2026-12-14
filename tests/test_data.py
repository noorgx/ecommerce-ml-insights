import hashlib
from pathlib import Path

import pandas as pd
import pandera.errors
import pytest

from shopml.config import Source
from shopml.data import fetch, prepare


def test_score_to_sentiment() -> None:
    assert [prepare.score_to_sentiment(s) for s in (1, 2, 3, 4, 5)] == [
        "negative",
        "negative",
        "neutral",
        "positive",
        "positive",
    ]


def _asos_row(**kw: float) -> dict[str, object]:
    row: dict[str, object] = {
        "experiment_id": "e",
        "variant_id": 1,
        "metric_id": 1,
        "time_since_start": 1.0,
        "count_c": 10.0,
        "count_t": 10.0,
        "mean_c": 0.1,
        "mean_t": 0.1,
        "variance_c": 0.09,
        "variance_t": 0.09,
    }
    row.update(kw)
    return row


def test_asos_drops_untestable_rows(tmp_path: Path) -> None:
    df = pd.DataFrame([_asos_row(), _asos_row(count_c=0.0), _asos_row(variance_t=float("nan"))])
    df.to_parquet(tmp_path / "asos_digital_experiments_dataset.parquet")
    assert len(prepare.build_asos(tmp_path)) == 1


def test_contract_rejects_bad_metric(tmp_path: Path) -> None:
    pd.DataFrame([_asos_row(metric_id=9)]).to_parquet(tmp_path / "asos_digital_experiments_dataset.parquet")
    with pytest.raises(pandera.errors.SchemaError):
        prepare.build_asos(tmp_path)


def test_fetch_verifies_checksum_and_is_idempotent(tmp_path: Path) -> None:
    src_file = tmp_path / "src.bin"
    src_file.write_bytes(b"hello")
    good = Source("f.bin", src_file.as_uri(), hashlib.sha256(b"hello").hexdigest(), "test")
    out = fetch.fetch_one(good, tmp_path / "raw")
    assert out.read_bytes() == b"hello"
    mtime = out.stat().st_mtime_ns
    assert fetch.fetch_one(good, tmp_path / "raw").stat().st_mtime_ns == mtime  # no second download

    bad = Source("g.bin", src_file.as_uri(), "0" * 64, "test")
    with pytest.raises(fetch.ChecksumError):
        fetch.fetch_one(bad, tmp_path / "raw")
    assert not (tmp_path / "raw" / "g.bin").exists()
    assert not (tmp_path / "raw" / "g.bin.part").exists()
