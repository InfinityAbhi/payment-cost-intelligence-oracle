WHENEVER SQLERROR EXIT SQL.SQLCODE
SET DEFINE OFF

CREATE INDEX ix_locations_client ON merchant_locations(client_id);

CREATE INDEX ix_txn_client_month ON payment_transactions(client_id, TRUNC(settlement_date, 'MM'));
CREATE INDEX ix_txn_location_month ON payment_transactions(location_id, TRUNC(settlement_date, 'MM'));
CREATE INDEX ix_txn_network_month ON payment_transactions(card_network_code, TRUNC(settlement_date, 'MM'));
CREATE INDEX ix_txn_natural_key ON payment_transactions(client_id, location_id, transaction_nk, transaction_ts, transaction_amount);
CREATE INDEX ix_txn_status_month ON payment_transactions(transaction_status, TRUNC(settlement_date, 'MM'));

CREATE INDEX ix_fee_txn ON fee_details(transaction_sk);
CREATE INDEX ix_fee_component ON fee_details(fee_component);
CREATE INDEX ix_fee_tier ON fee_details(fee_tier_code);

CREATE INDEX ix_cb_txn ON chargebacks(transaction_sk);
CREATE INDEX ix_cb_client_month ON chargebacks(client_id, TRUNC(chargeback_date, 'MM'));

CREATE INDEX ix_validation_run ON validation_results(report_run_id);
CREATE INDEX ix_validation_month ON validation_results(settlement_month, severity, exception_type);

