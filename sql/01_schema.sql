WHENEVER SQLERROR EXIT SQL.SQLCODE
SET DEFINE OFF

CREATE TABLE clients (
    client_id NUMBER(10) PRIMARY KEY,
    client_code VARCHAR2(30) NOT NULL UNIQUE,
    client_name VARCHAR2(160) NOT NULL,
    industry VARCHAR2(80) NOT NULL,
    relationship_manager VARCHAR2(120) NOT NULL,
    onboarding_date DATE NOT NULL,
    status VARCHAR2(20) DEFAULT 'ACTIVE' NOT NULL,
    created_at TIMESTAMP DEFAULT SYSTIMESTAMP NOT NULL,
    CONSTRAINT ck_clients_status CHECK (status IN ('ACTIVE', 'INACTIVE'))
);

CREATE TABLE merchant_locations (
    location_id NUMBER(10) PRIMARY KEY,
    client_id NUMBER(10) NOT NULL,
    location_code VARCHAR2(40) NOT NULL,
    location_name VARCHAR2(180) NOT NULL,
    mcc_code VARCHAR2(8) NOT NULL,
    mcc_description VARCHAR2(120) NOT NULL,
    city VARCHAR2(80) NOT NULL,
    state_code VARCHAR2(2) NOT NULL,
    region VARCHAR2(40) NOT NULL,
    open_date DATE NOT NULL,
    status VARCHAR2(20) DEFAULT 'ACTIVE' NOT NULL,
    created_at TIMESTAMP DEFAULT SYSTIMESTAMP NOT NULL,
    CONSTRAINT fk_locations_client FOREIGN KEY (client_id) REFERENCES clients(client_id),
    CONSTRAINT uq_locations_client_code UNIQUE (client_id, location_code),
    CONSTRAINT ck_locations_status CHECK (status IN ('ACTIVE', 'INACTIVE'))
);

CREATE TABLE card_networks (
    network_code VARCHAR2(20) PRIMARY KEY,
    network_name VARCHAR2(60) NOT NULL,
    display_order NUMBER(3) NOT NULL
);

CREATE TABLE card_types (
    card_type_code VARCHAR2(30) PRIMARY KEY,
    card_type_name VARCHAR2(80) NOT NULL,
    display_order NUMBER(3) NOT NULL
);

CREATE TABLE fee_tiers (
    fee_tier_code VARCHAR2(80) PRIMARY KEY,
    network_code VARCHAR2(20) NOT NULL,
    card_type_code VARCHAR2(30) NOT NULL,
    channel VARCHAR2(30) NOT NULL,
    fee_component VARCHAR2(40) NOT NULL,
    expected_low_rate_pct NUMBER(9,5) NOT NULL,
    expected_high_rate_pct NUMBER(9,5) NOT NULL,
    fixed_fee_floor NUMBER(9,4) DEFAULT 0 NOT NULL,
    fixed_fee_ceiling NUMBER(9,4) DEFAULT 0 NOT NULL,
    tier_description VARCHAR2(240) NOT NULL,
    CONSTRAINT fk_fee_tiers_network FOREIGN KEY (network_code) REFERENCES card_networks(network_code),
    CONSTRAINT fk_fee_tiers_card_type FOREIGN KEY (card_type_code) REFERENCES card_types(card_type_code),
    CONSTRAINT ck_fee_tiers_component CHECK (fee_component IN ('INTERCHANGE', 'NETWORK_ASSESSMENT', 'PROCESSOR_MARKUP'))
);

CREATE TABLE payment_transactions (
    transaction_sk NUMBER(18) PRIMARY KEY,
    transaction_nk VARCHAR2(80) NOT NULL,
    client_id NUMBER(10) NOT NULL,
    location_id NUMBER(10) NOT NULL,
    transaction_ts TIMESTAMP NOT NULL,
    settlement_date DATE NOT NULL,
    auth_code VARCHAR2(16) NOT NULL,
    batch_id VARCHAR2(60) NOT NULL,
    source_system VARCHAR2(40) NOT NULL,
    source_file_name VARCHAR2(160) NOT NULL,
    merchant_category VARCHAR2(120) NOT NULL,
    channel VARCHAR2(30) NOT NULL,
    entry_mode VARCHAR2(30) NOT NULL,
    card_network_code VARCHAR2(20) NOT NULL,
    card_type_code VARCHAR2(30) NOT NULL,
    transaction_amount NUMBER(15,2) NOT NULL,
    currency_code CHAR(3) DEFAULT 'USD' NOT NULL,
    transaction_status VARCHAR2(30) DEFAULT 'SETTLED' NOT NULL,
    created_at TIMESTAMP DEFAULT SYSTIMESTAMP NOT NULL,
    CONSTRAINT fk_txn_client FOREIGN KEY (client_id) REFERENCES clients(client_id),
    CONSTRAINT fk_txn_location FOREIGN KEY (location_id) REFERENCES merchant_locations(location_id),
    CONSTRAINT fk_txn_network FOREIGN KEY (card_network_code) REFERENCES card_networks(network_code),
    CONSTRAINT fk_txn_card_type FOREIGN KEY (card_type_code) REFERENCES card_types(card_type_code),
    CONSTRAINT ck_txn_channel CHECK (channel IN ('CARD_PRESENT', 'CARD_NOT_PRESENT')),
    CONSTRAINT ck_txn_status CHECK (transaction_status IN ('SETTLED', 'REFUNDED', 'VOIDED', 'DISPUTED'))
);

CREATE TABLE fee_details (
    fee_detail_id NUMBER(18) PRIMARY KEY,
    transaction_sk NUMBER(18) NOT NULL,
    fee_component VARCHAR2(40) NOT NULL,
    fee_tier_code VARCHAR2(80) NOT NULL,
    fee_basis VARCHAR2(40) DEFAULT 'PERCENT_OF_SALE' NOT NULL,
    fee_rate_pct NUMBER(9,5) NOT NULL,
    fixed_fee NUMBER(9,4) DEFAULT 0 NOT NULL,
    fee_amount NUMBER(15,4) NOT NULL,
    expected_low_rate_pct NUMBER(9,5) NOT NULL,
    expected_high_rate_pct NUMBER(9,5) NOT NULL,
    assessed_date DATE NOT NULL,
    created_at TIMESTAMP DEFAULT SYSTIMESTAMP NOT NULL,
    CONSTRAINT fk_fee_txn FOREIGN KEY (transaction_sk) REFERENCES payment_transactions(transaction_sk),
    CONSTRAINT fk_fee_tier FOREIGN KEY (fee_tier_code) REFERENCES fee_tiers(fee_tier_code),
    CONSTRAINT ck_fee_component CHECK (fee_component IN ('INTERCHANGE', 'NETWORK_ASSESSMENT', 'PROCESSOR_MARKUP'))
);

CREATE TABLE chargebacks (
    chargeback_id NUMBER(18) PRIMARY KEY,
    transaction_sk NUMBER(18) NOT NULL,
    client_id NUMBER(10) NOT NULL,
    location_id NUMBER(10) NOT NULL,
    chargeback_date DATE NOT NULL,
    reason_code VARCHAR2(20) NOT NULL,
    reason_description VARCHAR2(160) NOT NULL,
    chargeback_amount NUMBER(15,2) NOT NULL,
    chargeback_fee_amount NUMBER(15,4) NOT NULL,
    status VARCHAR2(30) NOT NULL,
    created_at TIMESTAMP DEFAULT SYSTIMESTAMP NOT NULL,
    CONSTRAINT fk_cb_txn FOREIGN KEY (transaction_sk) REFERENCES payment_transactions(transaction_sk),
    CONSTRAINT fk_cb_client FOREIGN KEY (client_id) REFERENCES clients(client_id),
    CONSTRAINT fk_cb_location FOREIGN KEY (location_id) REFERENCES merchant_locations(location_id),
    CONSTRAINT ck_cb_status CHECK (status IN ('OPEN', 'WON', 'LOST', 'REPRESENTED'))
);

CREATE TABLE report_runs (
    report_run_id NUMBER(18) PRIMARY KEY,
    report_month DATE NOT NULL,
    cadence VARCHAR2(20) DEFAULT 'MONTHLY' NOT NULL,
    status VARCHAR2(40) DEFAULT 'RUNNING' NOT NULL,
    total_exceptions NUMBER(12) DEFAULT 0 NOT NULL,
    high_exceptions NUMBER(12) DEFAULT 0 NOT NULL,
    medium_exceptions NUMBER(12) DEFAULT 0 NOT NULL,
    low_exceptions NUMBER(12) DEFAULT 0 NOT NULL,
    started_ts TIMESTAMP DEFAULT SYSTIMESTAMP NOT NULL,
    completed_ts TIMESTAMP,
    run_notes VARCHAR2(1000),
    CONSTRAINT ck_report_cadence CHECK (cadence IN ('DAILY', 'WEEKLY', 'MONTHLY')),
    CONSTRAINT ck_report_status CHECK (status IN ('RUNNING', 'PASSED_VALIDATION', 'FAILED_VALIDATION'))
);

CREATE TABLE validation_results (
    validation_result_id NUMBER(18) PRIMARY KEY,
    report_run_id NUMBER(18) NOT NULL,
    settlement_month DATE NOT NULL,
    exception_type VARCHAR2(80) NOT NULL,
    severity VARCHAR2(20) NOT NULL,
    entity_type VARCHAR2(40) NOT NULL,
    entity_id VARCHAR2(80) NOT NULL,
    client_id NUMBER(10),
    location_id NUMBER(10),
    exception_key VARCHAR2(240) NOT NULL,
    exception_message VARCHAR2(1000) NOT NULL,
    detected_ts TIMESTAMP DEFAULT SYSTIMESTAMP NOT NULL,
    CONSTRAINT fk_validation_run FOREIGN KEY (report_run_id) REFERENCES report_runs(report_run_id),
    CONSTRAINT ck_validation_severity CHECK (severity IN ('HIGH', 'MEDIUM', 'LOW'))
);

CREATE SEQUENCE report_run_seq START WITH 1 INCREMENT BY 1 NOCACHE;
CREATE SEQUENCE validation_result_seq START WITH 1 INCREMENT BY 1 NOCACHE;

