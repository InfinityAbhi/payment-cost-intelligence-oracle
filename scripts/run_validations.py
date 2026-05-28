#!/usr/bin/env python3
"""Run the Oracle monthly validation package and print a concise summary."""

from __future__ import annotations

import argparse
import datetime as dt
import os
from pathlib import Path

import oracledb
from dotenv import load_dotenv


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def parse_args() -> argparse.Namespace:
    load_dotenv(PROJECT_ROOT / ".env")
    parser = argparse.ArgumentParser(description="Run monthly payment-cost validations in Oracle.")
    parser.add_argument("--dsn", default=os.getenv("ORACLE_DSN"))
    parser.add_argument("--user", default=os.getenv("ORACLE_USER"))
    parser.add_argument("--password", default=os.getenv("ORACLE_PASSWORD"))
    parser.add_argument("--month", required=True, help="Report month in YYYY-MM format.")
    args = parser.parse_args()
    if not args.dsn or not args.user or not args.password:
        raise SystemExit("Oracle connection is incomplete. Supply --dsn, --user, and --password or set .env values.")
    return args


def parse_month(value: str) -> dt.date:
    return dt.datetime.strptime(value, "%Y-%m").date().replace(day=1)


def main() -> None:
    args = parse_args()
    report_month = parse_month(args.month)
    connection = oracledb.connect(user=args.user, password=args.password, dsn=args.dsn)
    try:
        with connection.cursor() as cursor:
            run_id = cursor.var(oracledb.NUMBER)
            cursor.callproc("pkg_payment_reports.run_monthly_validation", [report_month, run_id])
            run_id_value = int(run_id.getvalue()[0] if isinstance(run_id.getvalue(), list) else run_id.getvalue())

            cursor.execute(
                """
                SELECT report_run_id, report_month, status, total_exceptions, high_exceptions,
                       medium_exceptions, low_exceptions, completed_ts
                FROM report_runs
                WHERE report_run_id = :run_id
                """,
                run_id=run_id_value,
            )
            report_run = cursor.fetchone()

            cursor.execute(
                """
                SELECT severity, exception_type, COUNT(*) AS exception_count
                FROM validation_results
                WHERE report_run_id = :run_id
                GROUP BY severity, exception_type
                ORDER BY severity, exception_type
                """,
                run_id=run_id_value,
            )
            exceptions = cursor.fetchall()
    finally:
        connection.close()

    print("Validation run:")
    print(report_run)
    print("Exceptions by severity/type:")
    for row in exceptions:
        print(row)


if __name__ == "__main__":
    main()

