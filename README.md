# Payment Cost Intelligence Dashboard

An Oracle-backed business intelligence project for card-acceptance cost reporting. It turns raw payment transactions, fees, chargebacks, and merchant hierarchy data into validated daily, weekly, and monthly management reports.

The project is built to demonstrate the full business analyst/reporting lifecycle:

- translating a vague client need into functional requirements
- modeling a client -> location -> transaction -> fee hierarchy
- loading a large synthetic operational dataset into Oracle
- developing SQL reporting views for recurring management reports
- validating report accuracy before delivery
- troubleshooting duplicate and anomalous payment data
- documenting UAT, user guidance, security, and feedback-driven improvements

## What This Builds

The dashboard answers questions like:

- How much did each client process this month?
- What were total fees and effective fee rate?
- Which card networks and card types drove fee changes?
- Which merchant locations are unusually expensive?
- Did duplicate transactions inflate the report?
- Are any fee percentages outside expected ranges?
- Which chargebacks or merchant categories explain cost movement?

## Architecture

```mermaid
flowchart LR
    A["Synthetic source files"] --> B["Oracle schema"]
    B --> C["Payment transaction tables"]
    B --> D["Fee detail tables"]
    B --> E["Chargeback tables"]
    C --> F["Oracle reporting views"]
    D --> F
    E --> F
    F --> G["Validation package"]
    G --> H["Validation results"]
    F --> I["Streamlit dashboard"]
    H --> I
    F --> J["CSV/PDF-ready report exports"]
```

## Project Layout

```text
payment-cost-intelligence-oracle/
  app/
    dashboard.py
  config/
    reporting_rules.json
  data/
    generated/
  docs/
    requirements.md
    test_plan.md
    troubleshooting_story.md
    user_guide.md
  sql/
    01_schema.sql
    02_indexes.sql
    03_reporting_views.sql
    04_validation_package.sql
    05_security_rls_optional.sql
  scripts/
    export_monthly_report.py
    generate_dummy_data.py
    load_oracle.py
    local_verify_dataset.py
    run_validations.py
  tests/
    test_generator_smoke.py
```

## Oracle Setup

Use any Oracle Database 19c/21c/23ai-compatible environment. For local development, Oracle Free works well.

Example database user:

```sql
CREATE USER pci IDENTIFIED BY "pci_password";
GRANT CONNECT, RESOURCE, CREATE VIEW, CREATE SEQUENCE, CREATE PROCEDURE, CREATE TRIGGER TO pci;
ALTER USER pci QUOTA UNLIMITED ON USERS;
```

Run the schema scripts in order:

```bash
sql pci/pci_password@localhost:1521/FREEPDB1 @sql/01_schema.sql
sql pci/pci_password@localhost:1521/FREEPDB1 @sql/02_indexes.sql
sql pci/pci_password@localhost:1521/FREEPDB1 @sql/03_reporting_views.sql
sql pci/pci_password@localhost:1521/FREEPDB1 @sql/04_validation_package.sql
```

The optional row-level security script requires privileges to execute `DBMS_RLS`:

```bash
sql pci/pci_password@localhost:1521/FREEPDB1 @sql/05_security_rls_optional.sql
```

Key Oracle reporting objects:

- `v_transaction_fee_fact`: transaction-level fact view with total fee, fee components, effective fee rate, and hierarchy fields
- `v_monthly_payment_cost_report`: client-ready monthly management report
- `v_recurring_management_report`: daily, weekly, and monthly rollups from the same validated fact layer
- `v_client_monthly_summary`: executive monthly client summary
- `v_fee_driver_mom`: month-over-month fee driver analysis
- `v_validation_exception_live`: live validation exceptions before report delivery
- `pkg_payment_reports.run_monthly_validation`: writes a governed monthly validation run to Oracle tables

## Python Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Update `.env` with your Oracle DSN and credentials.

## Generate The Large Dummy Dataset

The generator creates a realistic synthetic dataset with clients, locations, transactions, fee rows, chargebacks, duplicates, missing fee records, and fee-rate anomalies.

```bash
python scripts/generate_dummy_data.py --transactions 150000
```

Expected output:

- `clients.csv`
- `merchant_locations.csv`
- `card_networks.csv`
- `card_types.csv`
- `fee_details.csv`
- `payment_transactions.csv`
- `chargebacks.csv`
- `dataset_manifest.json`

The default build produces 150,000 payment transactions and roughly 450,000 fee detail rows.

## Load Oracle

```bash
python scripts/load_oracle.py \
  --dsn localhost:1521/FREEPDB1 \
  --user pci \
  --password pci_password \
  --data-dir data/generated \
  --truncate
```

## Run Monthly Validations

```bash
python scripts/run_validations.py \
  --dsn localhost:1521/FREEPDB1 \
  --user pci \
  --password pci_password \
  --month 2026-03
```

The Oracle package writes validation results into `report_runs` and `validation_results`.

## Export A Monthly Report

```bash
python scripts/export_monthly_report.py \
  --dsn localhost:1521/FREEPDB1 \
  --user pci \
  --password pci_password \
  --month 2026-03 \
  --output reports/monthly_payment_cost_report_2026_03.csv
```

## Run The Dashboard

Oracle mode:

```bash
streamlit run app/dashboard.py
```

CSV demo mode, useful when Oracle is not running:

```bash
USE_CSV_DEMO=1 streamlit run app/dashboard.py
```

## Core Reporting Metrics

- total settled transactions
- total processed volume
- total fee amount
- effective fee rate
- average ticket size
- fees by network
- fees by card type
- fees by merchant category
- location-level fee comparison
- month-over-month fee variance
- chargeback count and chargeback amount
- validation exception count

## Validation Checks

The project intentionally includes bad records so the validation layer has meaningful work:

- duplicate transaction natural keys
- missing fee details
- fee components outside expected rate bands
- negative or zero transaction amounts
- total effective fee rates outside expected thresholds
- chargebacks tied to transaction hierarchy

## Interview Summary

I built an Oracle-backed payment-cost intelligence dashboard that converts raw merchant payment data into validated monthly management reports. I started with a vague client need, translated it into functional requirements, designed the client-location-transaction-fee hierarchy, loaded a large synthetic dataset into Oracle, built SQL reporting views, and created a validation package that flags duplicate transactions, missing fees, and anomalous fee rates before reports are sent to clients. The dashboard supports drill-down analysis by client, location, card network, card type, merchant category, and month-over-month fee drivers.
