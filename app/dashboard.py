from __future__ import annotations

import os
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st
from dotenv import load_dotenv


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DATA_DIR = PROJECT_ROOT / "data" / "generated"


load_dotenv(PROJECT_ROOT / ".env")

st.set_page_config(page_title="Payment Cost Intelligence", layout="wide")


def oracle_connection():
    import oracledb

    dsn = os.getenv("ORACLE_DSN")
    user = os.getenv("ORACLE_USER")
    password = os.getenv("ORACLE_PASSWORD")
    if not dsn or not user or not password:
        raise RuntimeError("Missing ORACLE_DSN, ORACLE_USER, or ORACLE_PASSWORD.")
    return oracledb.connect(user=user, password=password, dsn=dsn)


@st.cache_data(ttl=300)
def oracle_months() -> list[pd.Timestamp]:
    with oracle_connection() as connection:
        return pd.read_sql(
            "SELECT DISTINCT settlement_month FROM v_client_monthly_summary ORDER BY settlement_month DESC",
            connection,
        )["SETTLEMENT_MONTH"].pipe(pd.to_datetime).tolist()


@st.cache_data(ttl=300)
def oracle_monthly_report(month: str, client_code: str | None) -> pd.DataFrame:
    sql = """
        SELECT *
        FROM v_monthly_payment_cost_report
        WHERE settlement_month = TO_DATE(:month, 'YYYY-MM-DD')
          AND (:client_code IS NULL OR client_code = :client_code)
    """
    with oracle_connection() as connection:
        return pd.read_sql(sql, connection, params={"month": month, "client_code": client_code})


@st.cache_data(ttl=300)
def oracle_client_codes() -> list[str]:
    with oracle_connection() as connection:
        frame = pd.read_sql("SELECT client_code FROM clients ORDER BY client_code", connection)
    return frame["CLIENT_CODE"].tolist()


@st.cache_data(ttl=300)
def oracle_exceptions(month: str, client_code: str | None) -> pd.DataFrame:
    sql = """
        SELECT e.severity, e.exception_type, c.client_code, l.location_code, e.entity_type,
               e.entity_id, e.exception_message
        FROM v_validation_exception_live e
        LEFT JOIN clients c ON c.client_id = e.client_id
        LEFT JOIN merchant_locations l ON l.location_id = e.location_id
        WHERE e.settlement_month = TO_DATE(:month, 'YYYY-MM-DD')
          AND (:client_code IS NULL OR c.client_code = :client_code)
        ORDER BY CASE e.severity WHEN 'HIGH' THEN 1 WHEN 'MEDIUM' THEN 2 ELSE 3 END,
                 e.exception_type
        FETCH FIRST 250 ROWS ONLY
    """
    with oracle_connection() as connection:
        return pd.read_sql(sql, connection, params={"month": month, "client_code": client_code})


@st.cache_data(ttl=300)
def oracle_drivers(month: str, client_code: str | None) -> pd.DataFrame:
    sql = """
        SELECT client_code, location_name, network_name, card_type_name, merchant_category,
               transaction_count, processed_volume, total_fee_amount, prior_month_fee_amount,
               fee_amount_change, fee_amount_change_pct
        FROM v_fee_driver_mom
        WHERE settlement_month = TO_DATE(:month, 'YYYY-MM-DD')
          AND (:client_code IS NULL OR client_code = :client_code)
        ORDER BY ABS(fee_amount_change) DESC
        FETCH FIRST 50 ROWS ONLY
    """
    with oracle_connection() as connection:
        return pd.read_sql(sql, connection, params={"month": month, "client_code": client_code})


@st.cache_data
def csv_fact(data_dir: str) -> pd.DataFrame:
    data_path = Path(data_dir)
    tx = pd.read_csv(data_path / "payment_transactions.csv", parse_dates=["transaction_ts", "settlement_date"])
    fees = pd.read_csv(data_path / "fee_details.csv", parse_dates=["assessed_date"])
    clients = pd.read_csv(data_path / "clients.csv")
    locations = pd.read_csv(data_path / "merchant_locations.csv")
    networks = pd.read_csv(data_path / "card_networks.csv")
    card_types = pd.read_csv(data_path / "card_types.csv")
    chargebacks = pd.read_csv(data_path / "chargebacks.csv")

    fee_agg = fees.groupby("transaction_sk", as_index=False).agg(
        total_fee_amount=("fee_amount", "sum"),
        interchange_fee_amount=("fee_amount", lambda s: fees.loc[s.index].query("fee_component == 'INTERCHANGE'")["fee_amount"].sum()),
        network_assessment_fee_amount=("fee_amount", lambda s: fees.loc[s.index].query("fee_component == 'NETWORK_ASSESSMENT'")["fee_amount"].sum()),
        processor_markup_fee_amount=("fee_amount", lambda s: fees.loc[s.index].query("fee_component == 'PROCESSOR_MARKUP'")["fee_amount"].sum()),
        fee_detail_count=("fee_detail_id", "count"),
        fee_component_anomaly_count=("fee_rate_pct", lambda s: ((s < fees.loc[s.index, "expected_low_rate_pct"]) | (s > fees.loc[s.index, "expected_high_rate_pct"])).sum()),
    )
    cb_agg = chargebacks.groupby("transaction_sk", as_index=False).agg(
        chargeback_count=("chargeback_id", "count"),
        chargeback_amount=("chargeback_amount", "sum"),
        chargeback_fee_amount=("chargeback_fee_amount", "sum"),
    )

    fact = tx.merge(fee_agg, on="transaction_sk", how="left")
    fact = fact.merge(cb_agg, on="transaction_sk", how="left")
    fact = fact.merge(clients[["client_id", "client_code", "client_name"]], on="client_id", how="left")
    fact = fact.merge(
        locations[["location_id", "location_code", "location_name", "mcc_code", "mcc_description", "city", "state_code", "region"]],
        on="location_id",
        how="left",
    )
    fact = fact.merge(networks[["network_code", "network_name"]], left_on="card_network_code", right_on="network_code", how="left")
    fact = fact.merge(card_types[["card_type_code", "card_type_name"]], on="card_type_code", how="left")

    for column in [
        "total_fee_amount",
        "interchange_fee_amount",
        "network_assessment_fee_amount",
        "processor_markup_fee_amount",
        "fee_detail_count",
        "fee_component_anomaly_count",
        "chargeback_count",
        "chargeback_amount",
        "chargeback_fee_amount",
    ]:
        fact[column] = fact[column].fillna(0)

    fact["settlement_month"] = fact["settlement_date"].dt.to_period("M").dt.to_timestamp()
    fact["effective_fee_rate_pct"] = fact["total_fee_amount"] / fact["transaction_amount"].replace(0, pd.NA) * 100
    return fact


@st.cache_data
def csv_monthly_report(data_dir: str) -> pd.DataFrame:
    fact = csv_fact(data_dir)
    settled = fact[fact["transaction_status"] == "SETTLED"].copy()
    group_cols = [
        "settlement_month",
        "client_id",
        "client_code",
        "client_name",
        "location_id",
        "location_code",
        "location_name",
        "region",
        "state_code",
        "mcc_code",
        "mcc_description",
        "merchant_category",
        "card_network_code",
        "network_name",
        "card_type_code",
        "card_type_name",
        "channel",
    ]
    report = settled.groupby(group_cols, as_index=False).agg(
        transaction_count=("transaction_sk", "count"),
        processed_volume=("transaction_amount", "sum"),
        total_fee_amount=("total_fee_amount", "sum"),
        interchange_fee_amount=("interchange_fee_amount", "sum"),
        network_assessment_fee_amount=("network_assessment_fee_amount", "sum"),
        processor_markup_fee_amount=("processor_markup_fee_amount", "sum"),
        missing_fee_transaction_count=("fee_detail_count", lambda s: (s == 0).sum()),
        fee_component_anomaly_count=("fee_component_anomaly_count", "sum"),
        chargeback_count=("chargeback_count", "sum"),
        chargeback_amount=("chargeback_amount", "sum"),
        chargeback_fee_amount=("chargeback_fee_amount", "sum"),
    )
    report["average_ticket_size"] = report["processed_volume"] / report["transaction_count"].replace(0, pd.NA)
    report["effective_fee_rate_pct"] = report["total_fee_amount"] / report["processed_volume"].replace(0, pd.NA) * 100
    return report


@st.cache_data
def csv_exceptions(data_dir: str, selected_month: pd.Timestamp, client_code: str | None) -> pd.DataFrame:
    fact = csv_fact(data_dir)
    month_fact = fact[fact["settlement_month"] == selected_month].copy()
    if client_code:
        month_fact = month_fact[month_fact["client_code"] == client_code]

    duplicate_cols = ["client_id", "location_id", "transaction_nk", "transaction_ts", "transaction_amount"]
    dupes = (
        month_fact.groupby(duplicate_cols, as_index=False)
        .size()
        .query("size > 1")
        .head(100)
        .assign(
            severity="MEDIUM",
            exception_type="DUPLICATE_TRANSACTION_NATURAL_KEY",
            entity_type="TRANSACTION_GROUP",
            entity_id=lambda d: d["transaction_nk"],
            exception_message=lambda d: "Duplicate group contains " + d["size"].astype(str) + " transaction rows.",
        )
    )

    missing = (
        month_fact[(month_fact["transaction_status"] == "SETTLED") & (month_fact["fee_detail_count"] == 0)]
        .head(100)
        .assign(
            severity="HIGH",
            exception_type="MISSING_FEE_DETAIL",
            entity_type="TRANSACTION",
            entity_id=lambda d: d["transaction_sk"].astype(str),
            exception_message="Settled transaction has no fee detail rows.",
        )
    )

    out_of_band = (
        month_fact[(month_fact["transaction_status"] == "SETTLED") & ((month_fact["effective_fee_rate_pct"] < 0.3) | (month_fact["effective_fee_rate_pct"] > 6.0))]
        .head(100)
        .assign(
            severity="MEDIUM",
            exception_type="EFFECTIVE_FEE_RATE_OUT_OF_BAND",
            entity_type="TRANSACTION",
            entity_id=lambda d: d["transaction_sk"].astype(str),
            exception_message=lambda d: "Effective fee rate " + d["effective_fee_rate_pct"].round(3).astype(str) + "% is outside expected band.",
        )
    )

    columns = ["severity", "exception_type", "client_code", "location_code", "entity_type", "entity_id", "exception_message"]
    return pd.concat([dupes, missing, out_of_band], ignore_index=True)[columns].head(250)


def normalize_columns(frame: pd.DataFrame) -> pd.DataFrame:
    frame = frame.copy()
    frame.columns = [column.lower() for column in frame.columns]
    return frame


def money_metric(value: float) -> str:
    return f"${value:,.0f}"


use_csv_demo = os.getenv("USE_CSV_DEMO", "0") == "1"
csv_dir = os.getenv("CSV_DATA_DIR", str(DEFAULT_DATA_DIR))

st.title("Payment Cost Intelligence")

try:
    if use_csv_demo:
        monthly = csv_monthly_report(csv_dir)
        client_codes = sorted(monthly["client_code"].unique().tolist())
        months = sorted(monthly["settlement_month"].unique(), reverse=True)
    else:
        months = oracle_months()
        client_codes = oracle_client_codes()
except Exception as exc:
    st.error(f"Unable to load backend data: {exc}")
    st.stop()

with st.sidebar:
    st.header("Report Controls")
    selected_month = st.selectbox("Settlement month", months, format_func=lambda value: pd.Timestamp(value).strftime("%Y-%m"))
    client_option = st.selectbox("Client", ["All clients"] + client_codes)
    selected_client = None if client_option == "All clients" else client_option
    backend_label = "CSV demo" if use_csv_demo else "Oracle"
    st.caption(f"Backend: {backend_label}")

month_string = pd.Timestamp(selected_month).strftime("%Y-%m-%d")

if use_csv_demo:
    report = monthly[monthly["settlement_month"] == pd.Timestamp(selected_month)].copy()
    if selected_client:
        report = report[report["client_code"] == selected_client]
    exceptions = csv_exceptions(csv_dir, pd.Timestamp(selected_month), selected_client)
    drivers = (
        report.groupby(["client_code", "location_name", "network_name", "card_type_name", "merchant_category"], as_index=False)
        .agg(transaction_count=("transaction_count", "sum"), processed_volume=("processed_volume", "sum"), total_fee_amount=("total_fee_amount", "sum"))
        .sort_values("total_fee_amount", ascending=False)
        .head(50)
    )
    drivers["fee_amount_change"] = pd.NA
    drivers["fee_amount_change_pct"] = pd.NA
else:
    report = normalize_columns(oracle_monthly_report(month_string, selected_client))
    exceptions = normalize_columns(oracle_exceptions(month_string, selected_client))
    drivers = normalize_columns(oracle_drivers(month_string, selected_client))

if report.empty:
    st.warning("No report rows found for the selected filters.")
    st.stop()

total_transactions = int(report["transaction_count"].sum())
processed_volume = float(report["processed_volume"].sum())
total_fees = float(report["total_fee_amount"].sum())
effective_rate = total_fees / processed_volume * 100 if processed_volume else 0
chargebacks = int(report["chargeback_count"].sum())

metric_cols = st.columns(5)
metric_cols[0].metric("Transactions", f"{total_transactions:,}")
metric_cols[1].metric("Processed volume", money_metric(processed_volume))
metric_cols[2].metric("Total fees", money_metric(total_fees))
metric_cols[3].metric("Effective rate", f"{effective_rate:.3f}%")
metric_cols[4].metric("Chargebacks", f"{chargebacks:,}")

chart_cols = st.columns([1, 1])

network_summary = report.groupby("network_name", as_index=False).agg(
    total_fee_amount=("total_fee_amount", "sum"),
    processed_volume=("processed_volume", "sum"),
    transaction_count=("transaction_count", "sum"),
)
network_summary["effective_fee_rate_pct"] = network_summary["total_fee_amount"] / network_summary["processed_volume"] * 100

with chart_cols[0]:
    st.subheader("Fees by Network")
    st.plotly_chart(
        px.bar(network_summary, x="network_name", y="total_fee_amount", color="network_name", labels={"total_fee_amount": "Fees", "network_name": "Network"}),
        use_container_width=True,
    )

location_summary = (
    report.groupby(["location_name", "client_code"], as_index=False)
    .agg(total_fee_amount=("total_fee_amount", "sum"), processed_volume=("processed_volume", "sum"), transaction_count=("transaction_count", "sum"))
    .sort_values("total_fee_amount", ascending=False)
    .head(15)
)
location_summary["effective_fee_rate_pct"] = location_summary["total_fee_amount"] / location_summary["processed_volume"] * 100

with chart_cols[1]:
    st.subheader("Top Locations by Fees")
    st.plotly_chart(
        px.bar(
            location_summary,
            x="total_fee_amount",
            y="location_name",
            color="client_code",
            orientation="h",
            labels={"total_fee_amount": "Fees", "location_name": "Location"},
        ),
        use_container_width=True,
    )

component_summary = report[["interchange_fee_amount", "network_assessment_fee_amount", "processor_markup_fee_amount"]].sum().reset_index()
component_summary.columns = ["fee_component", "fee_amount"]
component_summary["fee_component"] = component_summary["fee_component"].str.replace("_fee_amount", "").str.replace("_", " ").str.title()

st.subheader("Fee Components")
st.plotly_chart(px.pie(component_summary, names="fee_component", values="fee_amount", hole=0.42), use_container_width=True)

st.subheader("Ad-Hoc Fee Drivers")
driver_cols = [column for column in ["client_code", "location_name", "network_name", "card_type_name", "merchant_category", "transaction_count", "processed_volume", "total_fee_amount", "fee_amount_change", "fee_amount_change_pct"] if column in drivers.columns]
st.dataframe(drivers[driver_cols], use_container_width=True, hide_index=True)

st.subheader("Validation Exceptions")
if exceptions.empty:
    st.success("No live validation exceptions found for this selection.")
else:
    st.dataframe(exceptions, use_container_width=True, hide_index=True)

st.subheader("Report Detail")
detail_cols = [
    "client_code",
    "client_name",
    "location_code",
    "location_name",
    "merchant_category",
    "network_name",
    "card_type_name",
    "channel",
    "transaction_count",
    "processed_volume",
    "total_fee_amount",
    "effective_fee_rate_pct",
    "missing_fee_transaction_count",
    "fee_component_anomaly_count",
]
st.dataframe(report[[column for column in detail_cols if column in report.columns]], use_container_width=True, hide_index=True)

