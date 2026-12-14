"""Download pinned sources once, verify SHA-256, retry with backoff. Safe to re-run."""

from __future__ import annotations

import hashlib
import logging
import time
import urllib.request
from pathlib import Path

from shopml.config import RAW, SOURCES, Source

log = logging.getLogger(__name__)


class ChecksumError(RuntimeError):
    pass


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def fetch_one(src: Source, dest_dir: Path = RAW, attempts: int = 4) -> Path:
    dest = dest_dir / src.name
    if dest.exists() and sha256(dest) == src.sha256:
        return dest  # idempotent: already have the exact file
    dest_dir.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + ".part")
    for attempt in range(1, attempts + 1):
        try:
            req = urllib.request.Request(src.url, headers={"User-Agent": "shopml-data-fetch"})
            with urllib.request.urlopen(req, timeout=120) as r, tmp.open("wb") as f:
                while chunk := r.read(1 << 20):
                    f.write(chunk)
            break
        except OSError as e:
            if attempt == attempts:
                raise
            wait = 2**attempt
            log.warning("download %s failed (%s), retry in %ss", src.name, e, wait)
            time.sleep(wait)
    got = sha256(tmp)
    if got != src.sha256:
        tmp.unlink(missing_ok=True)
        raise ChecksumError(f"{src.name}: expected {src.sha256}, got {got}")
    tmp.replace(dest)
    return dest


def fetch_all(dest_dir: Path = RAW) -> list[Path]:
    return [fetch_one(s, dest_dir) for s in SOURCES]
