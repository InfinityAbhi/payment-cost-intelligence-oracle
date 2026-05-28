#!/usr/bin/env python3
"""Generate a large synthetic payment-cost dataset for the Oracle project."""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import random
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT_DIR = PROJECT_ROOT / "data" / "generated"

NETWORKS = [
    ("VISA", "Visa", 1),
    ("MASTERCARD", "Mastercard", 2),
    ("AMEX", "American Express", 3),
    ("DISCOVER", "Discover", 4),
]

CARD_TYPES = [
    ("DEBIT", "Debit", 1),
    ("CREDIT_STANDARD", "Credit Standard", 2),
    ("REWARDS", "Rewards Credit", 3),
    ("CORPORATE", "Corporate Card", 4),
]

INDUSTRIES = [
    "Retail",
    "Hospitality",
    "Healthcare",
    "Professional Services",
    "Fitness",
    "Education",
    "Automotive",
    "Home Services",
]

MERCHANT_CATEGORIES = [
    ("5411", "Grocery Stores", "Grocery"),
    ("5812", "Restaurants", "Restaurant"),
    ("7011", "Hotels", "Lodging"),
    ("8099", "Medical Services", "Healthcare"),
    ("7299", "Personal Services", "Services"),
    ("5941", "Sporting Goods", "Retail Goods"),
    ("7538", "Automotive Service", "Automotive"),
    ("7372", "Software Services", "Software"),
]

CITIES = [
    ("Austin", "TX", "South"),
    ("Dallas", "TX", "South"),
    ("Phoenix", "AZ", "West"),
    ("Denver", "CO", "West"),
    ("Seattle", "WA", "West"),
    ("Chicago", "IL", "Midwest"),
    ("Columbus", "OH", "Midwest"),
    ("Atlanta", "GA", "Southeast"),
    ("Charlotte", "NC", "Southeast"),
    ("Boston", "MA", "Northeast"),
    ("New York", "NY", "Northeast"),
    ("Tampa", "FL", "Southeast"),
]

CLIENT_NAMES = [
    "Harbor Retail Group",
    "Summit Wellness Partners",
    "Northstar Hospitality",
    "Cedar Health Clinics",
    "Blue Ridge Outfitters",
    "Metro Auto Care",
    "Juniper Learning Centers",
    "Lakeside Home Services",
    "Prairie Market Co",
    "Redwood Fitness",
    "Silverline Software",
    "Beacon Restaurant Group",
    "Urban Supply House",
    "Keystone Dental Network",
    "Evergreen Lodging",
]

RELATIONSHIP_MANAGERS = [
    "Amara Shah",
    "Daniel Brooks",
    "Priya Menon",
    "Luis Romero",
    "Nina Carter",
    "Marcus Lee",
]

INTERCHANGE_BASE_RATES = {
    "DEBIT": 0.72,
    "CREDIT_STANDARD": 1.68,
    "REWARDS": 2.08,
    "CORPORATE": 2.42,
}

NETWORK_ASSESSMENT_RATES = {
    "VISA": 0.14,
    "MASTERCARD": 0.13,
    "AMEX": 0.16,
    "DISCOVER": 0.13,
}

NETWORK_RATE_ADJUSTMENT = {
    "VISA": 0.00,
    "MASTERCARD": 0.03,
    "AMEX": 0.38,
    "DISCOVER": 0.05,
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Generate synthetic payment transaction CSV files.")
    parser.add_argument("--transactions", type=int, default=150_000, help="Number of payment transaction rows.")
    parser.add_argument("--clients", type=int, default=12, help="Number of synthetic clients.")
    parser.add_argument("--locations-per-client", type=int, default=10, help="Merchant locations per client.")
    parser.add_argument("--seed", type=int, default=680, help="Random seed for reproducible data.")
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR, help="Output directory for CSV files.")
    parser.add_argument("--duplicate-rate", type=float, default=0.0035, help="Probability of creating a duplicate transaction natural key.")
    parser.add_argument("--fee-anomaly-rate", type=float, default=0.0100, help="Probability of fee-rate anomaly on a transaction.")
    parser.add_argument("--missing-fee-rate", type=float, default=0.0040, help="Probability of missing all fee details for a settled transaction.")
    parser.add_argument("--invalid-amount-rate", type=float, default=0.0005, help="Probability of a zero or negative amount.")
    return parser.parse_args()


def money(value: float, places: int = 2) -> str:
    return f"{value:.{places}f}"


def choose_weighted(items: list[tuple[str, float]]) -> str:
    total = sum(weight for _, weight in items)
    point = random.random() * total
    current = 0.0
    for value, weight in items:
        current += weight
        if point <= current:
            return value
    return items[-1][0]


def random_date(start: dt.date, end: dt.date) -> dt.datetime:
    days = (end - start).days
    selected = start + dt.timedelta(days=random.randint(0, days))
    seconds = random.randint(8 * 3600, 22 * 3600)
    return dt.datetime.combine(selected, dt.time()) + dt.timedelta(seconds=seconds)


def build_clients(client_count: int) -> list[dict[str, object]]:
    clients = []
    for idx, name in enumerate(CLIENT_NAMES[:client_count], start=1):
        clients.append(
            {
                "client_id": 1000 + idx,
                "client_code": f"CLT{idx:03d}",
                "client_name": name,
                "industry": random.choice(INDUSTRIES),
                "relationship_manager": random.choice(RELATIONSHIP_MANAGERS),
                "onboarding_date": (dt.date(2021, 1, 1) + dt.timedelta(days=random.randint(0, 1200))).isoformat(),
                "status": "ACTIVE",
            }
        )
    return clients


def build_locations(clients: list[dict[str, object]], locations_per_client: int) -> list[dict[str, object]]:
    locations = []
    location_id = 200000
    for client in clients:
        client_id = int(client["client_id"])
        for idx in range(1, locations_per_client + 1):
            location_id += 1
            city, state, region = random.choice(CITIES)
            mcc_code, mcc_description, merchant_category = random.choice(MERCHANT_CATEGORIES)
            locations.append(
                {
                    "location_id": location_id,
                    "client_id": client_id,
                    "location_code": f"{client['client_code']}-LOC{idx:03d}",
                    "location_name": f"{client['client_name']} - {city} {idx}",
                    "mcc_code": mcc_code,
                    "mcc_description": mcc_description,
                    "merchant_category": merchant_category,
                    "city": city,
                    "state_code": state,
                    "region": region,
                    "open_date": (dt.date(2020, 1, 1) + dt.timedelta(days=random.randint(0, 1500))).isoformat(),
                    "status": "ACTIVE",
                }
            )
    return locations


def build_fee_tiers() -> list[dict[str, object]]:
    tiers = []
    for network_code, _, _ in NETWORKS:
        for card_type_code, _, _ in CARD_TYPES:
            for channel in ["CARD_PRESENT", "CARD_NOT_PRESENT"]:
                cnp_surcharge = 0.22 if channel == "CARD_NOT_PRESENT" else 0.0
                interchange_rate = INTERCHANGE_BASE_RATES[card_type_code] + NETWORK_RATE_ADJUSTMENT[network_code] + cnp_surcharge
                tiers.append(
                    {
                        "fee_tier_code": f"{network_code}_{card_type_code}_{channel}_INTERCHANGE",
                        "network_code": network_code,
                        "card_type_code": card_type_code,
                        "channel": channel,
                        "fee_component": "INTERCHANGE",
                        "expected_low_rate_pct": money(max(0.05, interchange_rate - 0.45), 5),
                        "expected_high_rate_pct": money(interchange_rate + 0.45, 5),
                        "fixed_fee_floor": money(0, 4),
                        "fixed_fee_ceiling": money(0, 4),
                        "tier_description": f"{network_code} {card_type_code} {channel} interchange",
                    }
                )

                assessment_rate = NETWORK_ASSESSMENT_RATES[network_code]
                tiers.append(
                    {
                        "fee_tier_code": f"{network_code}_{card_type_code}_{channel}_NETWORK_ASSESSMENT",
                        "network_code": network_code,
                        "card_type_code": card_type_code,
                        "channel": channel,
                        "fee_component": "NETWORK_ASSESSMENT",
                        "expected_low_rate_pct": money(max(0.01, assessment_rate - 0.06), 5),
                        "expected_high_rate_pct": money(assessment_rate + 0.06, 5),
                        "fixed_fee_floor": money(0, 4),
                        "fixed_fee_ceiling": money(0, 4),
                        "tier_description": f"{network_code} {card_type_code} {channel} assessment",
                    }
                )

                markup_rate = 0.24 + (0.08 if channel == "CARD_NOT_PRESENT" else 0.0)
                fixed_fee = 0.07 if channel == "CARD_PRESENT" else 0.12
                tiers.append(
                    {
                        "fee_tier_code": f"{network_code}_{card_type_code}_{channel}_PROCESSOR_MARKUP",
                        "network_code": network_code,
                        "card_type_code": card_type_code,
                        "channel": channel,
                        "fee_component": "PROCESSOR_MARKUP",
                        "expected_low_rate_pct": money(max(0.01, markup_rate - 0.18), 5),
                        "expected_high_rate_pct": money(markup_rate + 0.18, 5),
                        "fixed_fee_floor": money(max(0, fixed_fee - 0.02), 4),
                        "fixed_fee_ceiling": money(fixed_fee + 0.03, 4),
                        "tier_description": f"{network_code} {card_type_code} {channel} processor markup",
                    }
                )
    return tiers


def write_reference_files(output_dir: Path, clients: list[dict[str, object]], locations: list[dict[str, object]], fee_tiers: list[dict[str, object]]) -> None:
    write_dict_csv(output_dir / "clients.csv", clients)
    write_dict_csv(output_dir / "merchant_locations.csv", [{k: v for k, v in loc.items() if k != "merchant_category"} for loc in locations])
    write_dict_csv(
        output_dir / "card_networks.csv",
        [{"network_code": code, "network_name": name, "display_order": order} for code, name, order in NETWORKS],
    )
    write_dict_csv(
        output_dir / "card_types.csv",
        [{"card_type_code": code, "card_type_name": name, "display_order": order} for code, name, order in CARD_TYPES],
    )
    write_dict_csv(output_dir / "fee_tiers.csv", fee_tiers)


def write_dict_csv(path: Path, rows: list[dict[str, object]]) -> None:
    if not rows:
        raise ValueError(f"No rows supplied for {path}")
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def fee_component_specs(network_code: str, card_type_code: str, channel: str) -> list[dict[str, object]]:
    cnp_surcharge = 0.22 if channel == "CARD_NOT_PRESENT" else 0.0
    interchange_rate = INTERCHANGE_BASE_RATES[card_type_code] + NETWORK_RATE_ADJUSTMENT[network_code] + cnp_surcharge
    assessment_rate = NETWORK_ASSESSMENT_RATES[network_code]
    markup_rate = 0.24 + (0.08 if channel == "CARD_NOT_PRESENT" else 0.0)
    markup_fixed = 0.07 if channel == "CARD_PRESENT" else 0.12

    return [
        {
            "component": "INTERCHANGE",
            "rate": interchange_rate + random.uniform(-0.12, 0.12),
            "low": max(0.05, interchange_rate - 0.45),
            "high": interchange_rate + 0.45,
            "fixed": 0.0,
        },
        {
            "component": "NETWORK_ASSESSMENT",
            "rate": assessment_rate + random.uniform(-0.015, 0.015),
            "low": max(0.01, assessment_rate - 0.06),
            "high": assessment_rate + 0.06,
            "fixed": 0.0,
        },
        {
            "component": "PROCESSOR_MARKUP",
            "rate": markup_rate + random.uniform(-0.05, 0.05),
            "low": max(0.01, markup_rate - 0.18),
            "high": markup_rate + 0.18,
            "fixed": markup_fixed,
        },
    ]


def make_transaction(
    transaction_sk: int,
    clients: list[dict[str, object]],
    locations_by_client: dict[int, list[dict[str, object]]],
    start_date: dt.date,
    end_date: dt.date,
    invalid_amount_rate: float,
) -> dict[str, object]:
    client = random.choice(clients)
    client_id = int(client["client_id"])
    location = random.choice(locations_by_client[client_id])
    transaction_ts = random_date(start_date, end_date)
    settlement_date = transaction_ts.date() + dt.timedelta(days=random.choice([1, 1, 1, 2]))
    network_code = choose_weighted([("VISA", 0.50), ("MASTERCARD", 0.30), ("AMEX", 0.12), ("DISCOVER", 0.08)])
    card_type_code = choose_weighted([("DEBIT", 0.30), ("CREDIT_STANDARD", 0.30), ("REWARDS", 0.25), ("CORPORATE", 0.15)])
    channel = choose_weighted([("CARD_PRESENT", 0.70), ("CARD_NOT_PRESENT", 0.30)])
    entry_mode = random.choice(["CHIP", "CONTACTLESS", "SWIPED"]) if channel == "CARD_PRESENT" else random.choice(["ECOMMERCE", "KEYED"])
    status = choose_weighted([("SETTLED", 0.985), ("REFUNDED", 0.010), ("VOIDED", 0.004), ("DISPUTED", 0.001)])

    amount = min(max(random.lognormvariate(3.75, 0.85), 3.25), 6200.00)
    if random.random() < invalid_amount_rate:
        amount = random.choice([0.0, -round(abs(amount), 2)])

    return {
        "transaction_sk": transaction_sk,
        "transaction_nk": f"TXN-{transaction_ts:%Y%m%d}-{transaction_sk:09d}",
        "client_id": client_id,
        "location_id": location["location_id"],
        "transaction_ts": transaction_ts.strftime("%Y-%m-%d %H:%M:%S"),
        "settlement_date": settlement_date.isoformat(),
        "auth_code": f"{random.randint(100000, 999999)}",
        "batch_id": f"BATCH-{settlement_date:%Y%m%d}-{client_id}-{random.randint(1, 30):02d}",
        "source_system": random.choice(["GATEWAY_A", "GATEWAY_B", "POS_SWITCH", "ECOM_GATEWAY"]),
        "source_file_name": f"payments_{settlement_date:%Y%m%d}_{client_id}.csv",
        "merchant_category": location["merchant_category"],
        "channel": channel,
        "entry_mode": entry_mode,
        "card_network_code": network_code,
        "card_type_code": card_type_code,
        "transaction_amount": money(amount),
        "currency_code": "USD",
        "transaction_status": status,
    }


def copy_as_duplicate(transaction_sk: int, source: dict[str, object]) -> dict[str, object]:
    duplicate = dict(source)
    duplicate["transaction_sk"] = transaction_sk
    duplicate["source_file_name"] = str(duplicate["source_file_name"]).replace(".csv", "_replay.csv")
    return duplicate


def write_large_dataset(args: argparse.Namespace, clients: list[dict[str, object]], locations: list[dict[str, object]]) -> dict[str, int]:
    locations_by_client: dict[int, list[dict[str, object]]] = {}
    for location in locations:
        locations_by_client.setdefault(int(location["client_id"]), []).append(location)

    transaction_fields = [
        "transaction_sk",
        "transaction_nk",
        "client_id",
        "location_id",
        "transaction_ts",
        "settlement_date",
        "auth_code",
        "batch_id",
        "source_system",
        "source_file_name",
        "merchant_category",
        "channel",
        "entry_mode",
        "card_network_code",
        "card_type_code",
        "transaction_amount",
        "currency_code",
        "transaction_status",
    ]
    fee_fields = [
        "fee_detail_id",
        "transaction_sk",
        "fee_component",
        "fee_tier_code",
        "fee_basis",
        "fee_rate_pct",
        "fixed_fee",
        "fee_amount",
        "expected_low_rate_pct",
        "expected_high_rate_pct",
        "assessed_date",
    ]
    chargeback_fields = [
        "chargeback_id",
        "transaction_sk",
        "client_id",
        "location_id",
        "chargeback_date",
        "reason_code",
        "reason_description",
        "chargeback_amount",
        "chargeback_fee_amount",
        "status",
    ]

    counts = {
        "payment_transactions": 0,
        "fee_details": 0,
        "chargebacks": 0,
        "duplicate_transaction_rows": 0,
        "missing_fee_transactions": 0,
        "fee_anomaly_transactions": 0,
        "invalid_amount_transactions": 0,
    }
    history: list[dict[str, object]] = []
    fee_detail_id = 1
    chargeback_id = 1
    start_date = dt.date(2025, 1, 1)
    end_date = dt.date(2026, 4, 30)
    chargeback_reasons = [
        ("4837", "No cardholder authorization"),
        ("4853", "Cardholder dispute"),
        ("4863", "Cardholder does not recognize"),
        ("13.1", "Merchandise not received"),
        ("10.4", "Other fraud card absent environment"),
    ]

    txn_path = args.output_dir / "payment_transactions.csv"
    fee_path = args.output_dir / "fee_details.csv"
    cb_path = args.output_dir / "chargebacks.csv"

    with txn_path.open("w", newline="", encoding="utf-8") as txn_handle, fee_path.open("w", newline="", encoding="utf-8") as fee_handle, cb_path.open("w", newline="", encoding="utf-8") as cb_handle:
        txn_writer = csv.DictWriter(txn_handle, fieldnames=transaction_fields)
        fee_writer = csv.DictWriter(fee_handle, fieldnames=fee_fields)
        cb_writer = csv.DictWriter(cb_handle, fieldnames=chargeback_fields)
        txn_writer.writeheader()
        fee_writer.writeheader()
        cb_writer.writeheader()

        for transaction_sk in range(1, args.transactions + 1):
            if history and random.random() < args.duplicate_rate:
                transaction = copy_as_duplicate(transaction_sk, random.choice(history))
                counts["duplicate_transaction_rows"] += 1
            else:
                transaction = make_transaction(transaction_sk, clients, locations_by_client, start_date, end_date, args.invalid_amount_rate)

            txn_writer.writerow(transaction)
            counts["payment_transactions"] += 1

            if float(transaction["transaction_amount"]) <= 0:
                counts["invalid_amount_transactions"] += 1

            status = str(transaction["transaction_status"])
            missing_fee = status == "SETTLED" and random.random() < args.missing_fee_rate
            amount = float(transaction["transaction_amount"])
            anomaly_transaction = status == "SETTLED" and random.random() < args.fee_anomaly_rate

            if missing_fee:
                counts["missing_fee_transactions"] += 1
            else:
                specs = fee_component_specs(str(transaction["card_network_code"]), str(transaction["card_type_code"]), str(transaction["channel"]))
                anomaly_component = random.choice([0, 1, 2]) if anomaly_transaction else -1
                if anomaly_transaction:
                    counts["fee_anomaly_transactions"] += 1

                for idx, spec in enumerate(specs):
                    rate = float(spec["rate"])
                    fixed_fee = float(spec["fixed"])
                    if idx == anomaly_component:
                        if random.random() < 0.85:
                            rate = random.uniform(float(spec["high"]) * 3.2, float(spec["high"]) * 6.5)
                        else:
                            rate = random.uniform(-0.50, -0.02)
                    fee_amount = (amount * rate / 100.0) + fixed_fee
                    fee_writer.writerow(
                        {
                            "fee_detail_id": fee_detail_id,
                            "transaction_sk": transaction_sk,
                            "fee_component": spec["component"],
                            "fee_tier_code": f"{transaction['card_network_code']}_{transaction['card_type_code']}_{transaction['channel']}_{spec['component']}",
                            "fee_basis": "PERCENT_OF_SALE",
                            "fee_rate_pct": money(rate, 5),
                            "fixed_fee": money(fixed_fee, 4),
                            "fee_amount": money(fee_amount, 4),
                            "expected_low_rate_pct": money(float(spec["low"]), 5),
                            "expected_high_rate_pct": money(float(spec["high"]), 5),
                            "assessed_date": transaction["settlement_date"],
                        }
                    )
                    fee_detail_id += 1
                    counts["fee_details"] += 1

            if status == "SETTLED" and amount > 0 and random.random() < 0.0065:
                reason_code, reason_description = random.choice(chargeback_reasons)
                settlement_date = dt.date.fromisoformat(str(transaction["settlement_date"]))
                cb_writer.writerow(
                    {
                        "chargeback_id": chargeback_id,
                        "transaction_sk": transaction_sk,
                        "client_id": transaction["client_id"],
                        "location_id": transaction["location_id"],
                        "chargeback_date": (settlement_date + dt.timedelta(days=random.randint(7, 95))).isoformat(),
                        "reason_code": reason_code,
                        "reason_description": reason_description,
                        "chargeback_amount": transaction["transaction_amount"],
                        "chargeback_fee_amount": money(random.uniform(15.0, 28.0), 4),
                        "status": choose_weighted([("OPEN", 0.25), ("WON", 0.30), ("LOST", 0.35), ("REPRESENTED", 0.10)]),
                    }
                )
                chargeback_id += 1
                counts["chargebacks"] += 1

            if len(history) < 20_000:
                history.append(transaction)
            elif random.random() < 0.02:
                history[random.randrange(len(history))] = transaction

    return counts


def main() -> None:
    args = parse_args()
    random.seed(args.seed)
    args.output_dir.mkdir(parents=True, exist_ok=True)

    clients = build_clients(args.clients)
    locations = build_locations(clients, args.locations_per_client)
    fee_tiers = build_fee_tiers()
    write_reference_files(args.output_dir, clients, locations, fee_tiers)
    counts = write_large_dataset(args, clients, locations)

    manifest = {
        "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "seed": args.seed,
        "output_dir": str(args.output_dir),
        "requested_transactions": args.transactions,
        "client_count": len(clients),
        "location_count": len(locations),
        "fee_tier_count": len(fee_tiers),
        "counts": counts,
        "date_range": {"start": "2025-01-01", "end": "2026-04-30"},
        "notes": [
            "Duplicate transaction rows intentionally reuse the same natural transaction key with a new load surrogate key.",
            "Missing fee transactions and fee-rate anomalies are intentional so validation has realistic exceptions.",
        ],
    }

    with (args.output_dir / "dataset_manifest.json").open("w", encoding="utf-8") as handle:
        json.dump(manifest, handle, indent=2)

    print(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    main()

