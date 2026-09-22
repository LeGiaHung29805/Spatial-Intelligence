"""Validate and normalize data/processed/flood_full_history.csv."""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.utils.flood_history_normalizer import normalize_csv  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Normalize canonical flood history without inventing missing observations."
    )
    parser.add_argument(
        "--input",
        type=Path,
        default=ROOT / "data" / "processed" / "flood_full_history.csv",
    )
    parser.add_argument(
        "--write",
        action="store_true",
        help="Atomically replace the input only after every validation passes.",
    )
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()

    report_path = args.report
    if report_path is None:
        run_id = datetime.now().astimezone().strftime("data_normalization_%Y%m%d_%H%M%S")
        report_path = ROOT / "results" / run_id / "result.json"

    result = normalize_csv(args.input, write=args.write, report_path=report_path)
    result["reportPath"] = str(report_path.resolve())
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

