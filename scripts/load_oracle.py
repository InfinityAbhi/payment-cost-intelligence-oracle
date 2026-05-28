#!/usr/bin/env python3
"""Load generated CSV files into the Oracle schema."""

from __future__ import annotations

import argparse
import csv
import os
from pathlib import Path
from typing import Iterable

import oracledb
from dotenv import load_dotenv


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DATA_DIR = PROJECT_ROOT / "data" / "generated"


def parse_args() -> argparse.Namespace:
    load_dotenv(PROJECT_ROOT / ".env")
    parser = argparse.ArgumentParser(description="Load generated payment-cost CSV files into Oracle.")
    parser.add_argument("--dsn", default=os.getenv("ORACLE_DSN"), help="Oracle DSN, for example localhost:1521/FREEPDB1.")
    parser.add_argument("--user", default=os.getenv("ORACLE_USER"), help="Oracle username.")
    parser.add_argument("--password", default=os.getenv("ORACLE_PASSWORD"), help="Oracle password.")
    parser.add_argument("--data-dir", type=Path, default=DEFAULT_DATA_DIR, help="Generated data directory.")
    parser.add_argument("--batch-size", type=int, default=5000, help="Rows per executemany batch.")
    parser.add_argument("--truncate", action="store_true", help="Clear existing demo data before loading.")
    args = parser.parse_args()
    if not args.dsn or not args.user or not args.password:
        raise SystemExit("Oracle connection is incomplete. Supply --dsn, --user, and --password or set .env values.")
    return args


def batches(path: Path, batch_size: int) -> Iterable[list[dict[str, str | None]]]:
    with path.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        batch: list[dict[str, str | None]] = []
        for row in reader:
            batch.append({key: (value if value != "" else None) for key, value in row.items()})
            if len(batch) >= batch_size:
                yield batch
                batch = []
        if batch:
            yield batch


def clear_demo_data(connection: oracledb.Connection) -> None:
    tables = [
        "validation_results",
        "report_runs",
        "chargebacks",
        "fee_details",
        "payment_transactions",
        "fee_tiers",
        "merchant_locations",
        "clients",
        "card_types",
        "card_networks",
    ]
    with connection.cursor() as cursor:
        for table in tables:
            cursor.execute(f"DELETE FROM {table}")
            print(f"Cleared {table}: {cursor.rowcount} rows")
    connection.commit()


LOAD_STEPS = [
    (
        "card_networks",
        "card_networks.csv",
        """
        INSERT INTO card_networks (network_code, network_name, display_order)
        VALUES (:network_code, :network_name, :display_order)
        """,
    ),
    (
        "card_types",
        "card_types.csv",
        """
        INSERT INTO card_types (card_type_code, card_type_name, display_order)
        VALUES (:card_type_code, :card_type_name, :display_order)
        """,
    ),
    (
        "clients",
        "clients.csv",
        """
        INSERT INTO clients (
            client_id, client_code, client_name, industry, relationship_manager, onboarding_date, status
        )
        VALUES (
            :client_id, :client_code, :client_name, :industry, :relationship_manager,
            TO_DATE(:onboarding_date, 'YYYY-MM-DD'), :status
        )
        """,
    ),
    (
        "merchant_locations",
        "merchant_locations.csv",
        """
        INSERT INTO merchant_locations (
            location_id, client_id, location_code, location_name, mcc_code, mcc_description,
            city, state_code, region, open_date, status
        )
        VALUES (
            :location_id, :client_id, :location_code, :location_name, :mcc_code, :mcc_description,
            :city, :state_code, :region, TO_DATE(:open_date, 'YYYY-MM-DD'), :status
        )
        """,
    ),
    (
        "fee_tiers",
        "fee_tiers.csv",
        """
        INSERT INTO fee_tiers (
            fee_tier_code, network_code, card_type_code, channel, fee_component,
            expected_low_rate_pct, expected_high_rate_pct, fixed_fee_floor, fixed_fee_ceiling, tier_description
        )
        VALUES (
            :fee_tier_code, :network_code, :card_type_code, :channel, :fee_component,
            :expected_low_rate_pct, :expected_high_rate_pct, :fixed_fee_floor, :fixed_fee_ceiling, :tier_description
        )
        """,
    ),
    (
        "payment_transactions",
        "payment_transactions.csv",
        """
        INSERT INTO payment_transactions (
            transaction_sk, transaction_nk, client_id, location_id, transaction_ts, settlement_date,
            auth_code, batch_id, source_system, source_file_name, merchant_category, channel, entry_mode,
            card_network_code, card_type_code, transaction_amount, currency_code, transaction_status
        )
        VALUES (
            :transaction_sk, :transaction_nk, :client_id, :location_id,
            TO_TIMESTAMP(:transaction_ts, 'YYYY-MM-DD HH24:MI:SS'), TO_DATE(:settlement_date, 'YYYY-MM-DD'),
            :auth_code, :batch_id, :source_system, :source_file_name, :merchant_category, :channel, :entry_mode,
            :card_network_code, :card_type_code, :transaction_amount, :currency_code, :transaction_status
        )
        """,
    ),
    (
        "fee_details",
        "fee_details.csv",
        """
        INSERT INTO fee_details (
            fee_detail_id, transaction_sk, fee_component, fee_tier_code, fee_basis,
            fee_rate_pct, fixed_fee, fee_amount, expected_low_rate_pct, expected_high_rate_pct, assessed_date
        )
        VALUES (
            :fee_detail_id, :transaction_sk, :fee_component, :fee_tier_code, :fee_basis,
            :fee_rate_pct, :fixed_fee, :fee_amount, :expected_low_rate_pct, :expected_high_rate_pct,
            TO_DATE(:assessed_date, 'YYYY-MM-DD')
        )
        """,
    ),
    (
        "chargebacks",
        "chargebacks.csv",
        """
        INSERT INTO chargebacks (
            chargeback_id, transaction_sk, client_id, location_id, chargeback_date, reason_code,
            reason_description, chargeback_amount, chargeback_fee_amount, status
        )
        VALUES (
            :chargeback_id, :transaction_sk, :client_id, :location_id, TO_DATE(:chargeback_date, 'YYYY-MM-DD'),
            :reason_code, :reason_description, :chargeback_amount, :chargeback_fee_amount, :status
        )
        """,
    ),
]


def load_step(connection: oracledb.Connection, data_dir: Path, table: str, file_name: str, sql: str, batch_size: int) -> None:
    path = data_dir / file_name
    if not path.exists():
        raise FileNotFoundError(path)

    total = 0
    with connection.cursor() as cursor:
        for batch in batches(path, batch_size):
            cursor.executemany(sql, batch)
            total += len(batch)
            if total % (batch_size * 10) == 0:
                print(f"{table}: loaded {total:,} rows")
        connection.commit()
    print(f"{table}: loaded {total:,} rows")


def main() -> None:
    args = parse_args()
    connection = oracledb.connect(user=args.user, password=args.password, dsn=args.dsn)
    try:
        if args.truncate:
            clear_demo_data(connection)
        for table, file_name, sql in LOAD_STEPS:
            load_step(connection, args.data_dir, table, file_name, sql, args.batch_size)
    finally:
        connection.close()


if __name__ == "__main__":
    main()

