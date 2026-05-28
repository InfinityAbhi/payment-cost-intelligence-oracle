# Requirements Document: Payment Cost Intelligence Dashboard

## 1. Client Need

The original client need is intentionally vague:

> We want to understand our card-acceptance costs better and know why fees change month to month.

That request is not directly buildable. It has to be translated into specific reporting, data, validation, security, and workflow requirements. The business analyst work is the translation layer between the client's question and the system design.

## 2. Functional Requirements

1. The report must show monthly settled transaction count, processed volume, total fees, average ticket size, and effective fee rate.
2. The dashboard must allow users to filter by settlement month, client, merchant location, card network, card type, merchant category, and channel.
3. The dashboard must support drill-down from client summary to location, network, card type, transaction, and fee detail.
4. The report must break total fees into interchange, network assessment, and processor markup.
5. The system must flag duplicate transactions, missing fee rows, fee-rate anomalies, and invalid transaction amounts before report delivery.
6. The dashboard must explain month-over-month fee changes by isolating drivers such as volume, location, network, card type, and merchant category.
7. The system must support daily, weekly, and monthly management-report cadences, with monthly reporting as the primary deliverable.
8. Client users must only see their own client hierarchy and cannot view another client's transactions, locations, or chargebacks.
9. Report output must be exportable as CSV for client delivery or offline analysis.

## 3. Data Scope

The Oracle backend stores the following business entities:

- `clients`: client companies receiving payment-cost reports
- `merchant_locations`: physical or digital merchant locations owned by each client
- `payment_transactions`: transaction-level payment activity
- `fee_details`: fee components associated with each transaction
- `chargebacks`: dispute events connected to original transactions
- `fee_tiers`: expected fee-rate bands used for validation
- `report_runs`: recurring validation/report run metadata
- `validation_results`: validation exceptions produced before report delivery

## 4. Data Flow

```mermaid
flowchart TD
    A["Payment gateway / POS source files"] --> B["Generated CSV landing files"]
    B --> C["Oracle load script"]
    C --> D["Oracle relational tables"]
    D --> E["Reporting views"]
    D --> F["Validation package"]
    F --> G["Validation results table"]
    E --> H["Monthly cost dashboard"]
    G --> H
    E --> I["Client-ready report export"]
```

## 5. Reporting Requirements

The monthly management report must contain:

- settlement month
- client code and client name
- location code and location name
- merchant category
- card network
- card type
- channel
- total settled transactions
- processed volume
- interchange fee amount
- network assessment fee amount
- processor markup fee amount
- total fee amount
- effective fee rate
- average ticket size
- chargeback count
- chargeback amount
- validation exception counts

## 6. Validation Requirements

The validation layer runs before reports are sent to clients. It must identify:

- duplicate transaction natural keys
- settled transactions with no fee details
- fee components where the applied fee rate is outside the expected range
- total effective fee rates outside normal management-reporting thresholds
- zero or negative transaction amounts

Severity handling:

- `HIGH`: report should not be delivered until reviewed
- `MEDIUM`: report may require analyst review or client explanation
- `LOW`: informational issue that can be monitored

## 7. UI Requirements

The dashboard must include:

- executive KPI row with total transactions, processed volume, fees, effective rate, and chargebacks
- fees by card network chart
- top merchant locations by total fees
- fee component split
- ad-hoc fee driver table
- validation exception table
- detailed report table for audit and export

## 8. Security Requirements

The project includes an optional Oracle row-level security script. The intended model is:

- internal admin users can view all clients
- client users can view only assigned `client_id` values
- client-level filtering applies to clients, locations, transactions, and chargebacks
- fee details are exposed through secured transaction/reporting paths

This mirrors a real client reporting environment where one merchant must never see another merchant's operational or pricing data.

## 9. Impact Analysis

Requested change: add chargeback costs to the monthly report.

Impact:

- requires loading and maintaining the `chargebacks` table
- requires joining chargeback events back to original transactions
- affects monthly fee reporting because chargeback fees are separate from standard card-acceptance fees
- requires additional UAT tests for chargeback count, chargeback amount, and chargeback fee calculations
- requires dashboard updates so users can distinguish normal processing fees from dispute-related costs

Requested change: add CSV export.

Impact:

- requires a report export script or dashboard download action
- requires field-order definition
- requires reconciliation between exported CSV totals and dashboard totals
- adds a delivery artifact that can be sent to external clients

## 10. Acceptance Criteria

The project is accepted when:

- Oracle schema builds successfully
- generated dataset loads without foreign-key errors
- monthly report view returns rows by client/location/network/card type
- validation package writes results to `validation_results`
- dashboard displays monthly KPIs and drill-down sections
- local dataset verification confirms intentional duplicates, missing fees, and anomalies exist
- documentation covers requirements, testing, troubleshooting, user guidance, and feedback loop

