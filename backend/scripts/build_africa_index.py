"""Build compact LAB/diagnosis index from electricsheepafrica/Africa-skin-cancer-images-EHR.

Default: unified parquet tabular columns (no decoded images).
Optional: `--source hub` (dataset-server pages) or `--source datasets` (`load_dataset`).
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.services.africa_dataset import (  # noqa: E402
    DATASET_ID,
    INDEX_PATH,
    fetch_rows_via_hub_api,
    load_rows_via_datasets,
    load_rows_via_parquet,
)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", choices=("hub", "datasets", "parquet"), default="parquet")
    args = parser.parse_args()
    if args.source == "datasets":
        rows = load_rows_via_datasets()
    elif args.source == "hub":
        rows = fetch_rows_via_hub_api()
    else:
        rows = load_rows_via_parquet()
    payload = {"dataset": DATASET_ID, "rows": rows}
    INDEX_PATH.parent.mkdir(parents=True, exist_ok=True)
    INDEX_PATH.write_text(json.dumps(payload))
    print(f"Wrote {len(rows)} rows to {INDEX_PATH}")


if __name__ == "__main__":
    main()
