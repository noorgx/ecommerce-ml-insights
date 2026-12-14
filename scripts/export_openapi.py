"""Write contracts/openapi.json from the FastAPI app (CI fails if it differs from the committed file)."""

import json
import sys
from pathlib import Path

from shopml.api.main import app  # models load at startup, not on import

out = Path(__file__).resolve().parents[1] / "contracts" / "openapi.json"
spec = json.dumps(app.openapi(), indent=2, sort_keys=True) + "\n"
if "--check" in sys.argv:
    if not out.exists() or out.read_text() != spec:
        sys.exit("contracts/openapi.json is out of date: run python scripts/export_openapi.py")
    print("openapi contract up to date")
else:
    out.write_text(spec, encoding="utf-8", newline="\n")
    print(f"wrote {out}")
