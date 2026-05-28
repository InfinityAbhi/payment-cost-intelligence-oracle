#!/usr/bin/env python3
"""Export the Oracle monthly payment cost report view to CSV."""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import os
from pathlib import Path

import oracledb
from dotenv import load_dotenv


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def parse_args() -> argparse.Namespace:
    load_dotenv(PROJECT_ROOT / ".env")
    parser = argparse.ArgumentParser(description="Export monthly payment-cost report from Oracle.")
    parser.add_argument("--dsn", default=os.getenv("ORACLE_DSN"))
    parser.add_argument("--user", default=os.getenv("ORACLE_USER"))
    parser.add_argument("--password", default=os.getenv("ORACLE_PASSWORD"))
    parser.add_argument("--month", required=True, help="Report month in YYYY-MM format.")
    parser.add_argument("--client-code", help="Optional client code filter.")
    parser.add_argument("--output", type=Path, help="Output CSV path.")
    args = parser.parse_args()
    if not args.dsn or not args.user or not args.password:
        raise SystemExit("Oracle connection is incomplete. Supply --dsn, --user, and --password or set .env values.")
    return args


def parse_month(value: str) -> dt.date:
    return dt.datetime.strptime(value, "%Y-%m").date().replace(day=1)


def main() -> None:
    args = parse_args()
    month = parse_month(args.month)
    output = args.output or PROJECT_ROOT / "reports" / f"monthly_payment_cost_report_{args.month.replace('-', '_')}.csv"
    output.parent.mkdir(parents=True, exist_ok=True)

    sql = """
        SELECT
            settlement_month,
            client_code,
            client_name,
            location_code,
            location_name,
            region,
            state_code,
            merchant_category,
            network_name,
            card_type_name,
            channel,
            transaction_count,
            processed_volume,
            total_fee_amount,
            interchange_fee_amount,
            network_assessment_fee_amount,
            processor_markup_fee_amount,
            average_ticket_size,
            effective_fee_rate_pct,
            missing_fee_transaction_count,
            fee_component_anomaly_count,
            chargeback_count,
            chargeback_amount,
            chargeback_fee_amount
        FROM v_monthly_payment_cost_report
        WHERE settlement_month = :month
          AND (:client_code IS NULL OR client_code = :client_code)
        ORDER BY client_name, location_name, network_name, card_type_name, channel
    """

    connection = oracledb.connect(user=args.user, password=args.password, dsn=args.dsn)
    try:
        with connection.cursor() as cursor:
            cursor.execute(sql, month=month, client_code=args.client_code)
            columns = [description[0].lower() for description in cursor.description]
            with output.open("w", newline="", encoding="utf-8") as handle:
                writer = csv.writer(handle)
                writer.writerow(columns)
                row_count = 0
                for row in cursor:
                    writer.writerow(row)
                    row_count += 1
    finally:
        connection.close()

    print(f"Wrote {row_count:,} rows to {output}")


if __name__ == "__main__":
    main()

