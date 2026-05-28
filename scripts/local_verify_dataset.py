#!/usr/bin/env python3
"""Verify generated CSV files without requiring Oracle."""

from __future__ import annotations

import argparse
import csv
import json
from collections import Counter, defaultdict
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DATA_DIR = PROJECT_ROOT / "data" / "generated"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run local integrity checks against generated CSV data.")
    parser.add_argument("--data-dir", type=Path, default=DEFAULT_DATA_DIR)
    return parser.parse_args()


def count_csv(path: Path) -> int:
    with path.open(newline="", encoding="utf-8") as handle:
        return max(sum(1 for _ in handle) - 1, 0)


def main() -> None:
    args = parse_args()
    data_dir = args.data_dir
    required = [
        "clients.csv",
        "merchant_locations.csv",
        "card_networks.csv",
        "card_types.csv",
        "fee_tiers.csv",
        "payment_transactions.csv",
        "fee_details.csv",
        "chargebacks.csv",
        "dataset_manifest.json",
    ]
    missing = [name for name in required if not (data_dir / name).exists()]
    if missing:
        raise SystemExit(f"Missing required generated files: {', '.join(missing)}")

    transaction_keys: Counter[tuple[str, str, str, str, str]] = Counter()
    transaction_months: Counter[str] = Counter()
    transaction_ids: set[str] = set()
    settled_transaction_ids: set[str] = set()
    invalid_amounts = 0

    with (data_dir / "payment_transactions.csv").open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            transaction_ids.add(row["transaction_sk"])
            if row["transaction_status"] == "SETTLED":
                settled_transaction_ids.add(row["transaction_sk"])
            key = (
                row["client_id"],
                row["location_id"],
                row["transaction_nk"],
                row["transaction_ts"],
                row["transaction_amount"],
            )
            transaction_keys[key] += 1
            transaction_months[row["settlement_date"][:7]] += 1
            if float(row["transaction_amount"]) <= 0:
                invalid_amounts += 1

    fee_transaction_ids: set[str] = set()
    fee_anomalies = 0
    fee_component_counts: Counter[str] = Counter()

    with (data_dir / "fee_details.csv").open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            fee_transaction_ids.add(row["transaction_sk"])
            fee_component_counts[row["fee_component"]] += 1
            rate = float(row["fee_rate_pct"])
            low = float(row["expected_low_rate_pct"])
            high = float(row["expected_high_rate_pct"])
            if rate < low or rate > high:
                fee_anomalies += 1

    duplicate_groups = sum(1 for count in transaction_keys.values() if count > 1)
    duplicate_rows = sum(count - 1 for count in transaction_keys.values() if count > 1)
    missing_fee_transactions = len(settled_transaction_ids - fee_transaction_ids)

    result = {
        "row_counts": {name: count_csv(data_dir / name) for name in required if name.endswith(".csv")},
        "duplicate_transaction_groups": duplicate_groups,
        "duplicate_transaction_extra_rows": duplicate_rows,
        "settled_transactions_missing_fee_details": missing_fee_transactions,
        "fee_component_anomalies": fee_anomalies,
        "negative_or_zero_transaction_amounts": invalid_amounts,
        "transaction_month_count": len(transaction_months),
        "top_transaction_months": transaction_months.most_common(5),
        "fee_component_counts": dict(fee_component_counts),
    }

    manifest_path = data_dir / "dataset_manifest.json"
    with manifest_path.open(encoding="utf-8") as handle:
        manifest = json.load(handle)
    result["manifest_counts"] = manifest.get("counts", {})

    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()

