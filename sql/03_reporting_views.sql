WHENEVER SQLERROR EXIT SQL.SQLCODE
SET DEFINE OFF

CREATE OR REPLACE VIEW v_transaction_fee_fact AS
SELECT
    t.transaction_sk,
    t.transaction_nk,
    t.client_id,
    c.client_code,
    c.client_name,
    t.location_id,
    l.location_code,
    l.location_name,
    l.mcc_code,
    l.mcc_description,
    l.city,
    l.state_code,
    l.region,
    t.transaction_ts,
    t.settlement_date,
    TRUNC(t.settlement_date, 'MM') AS settlement_month,
    t.auth_code,
    t.batch_id,
    t.source_system,
    t.source_file_name,
    t.merchant_category,
    t.channel,
    t.entry_mode,
    t.card_network_code,
    n.network_name,
    t.card_type_code,
    ct.card_type_name,
    t.transaction_amount,
    t.currency_code,
    t.transaction_status,
    NVL(SUM(fd.fee_amount), 0) AS total_fee_amount,
    NVL(SUM(CASE WHEN fd.fee_component = 'INTERCHANGE' THEN fd.fee_amount ELSE 0 END), 0) AS interchange_fee_amount,
    NVL(SUM(CASE WHEN fd.fee_component = 'NETWORK_ASSESSMENT' THEN fd.fee_amount ELSE 0 END), 0) AS network_assessment_fee_amount,
    NVL(SUM(CASE WHEN fd.fee_component = 'PROCESSOR_MARKUP' THEN fd.fee_amount ELSE 0 END), 0) AS processor_markup_fee_amount,
    COUNT(fd.fee_detail_id) AS fee_detail_count,
    SUM(
        CASE
            WHEN fd.fee_detail_id IS NOT NULL
             AND (fd.fee_rate_pct < fd.expected_low_rate_pct OR fd.fee_rate_pct > fd.expected_high_rate_pct)
            THEN 1
            ELSE 0
        END
    ) AS fee_component_anomaly_count,
    CASE
        WHEN t.transaction_amount <> 0
        THEN ROUND(NVL(SUM(fd.fee_amount), 0) / t.transaction_amount * 100, 5)
    END AS effective_fee_rate_pct
FROM payment_transactions t
JOIN clients c
    ON c.client_id = t.client_id
JOIN merchant_locations l
    ON l.location_id = t.location_id
JOIN card_networks n
    ON n.network_code = t.card_network_code
JOIN card_types ct
    ON ct.card_type_code = t.card_type_code
LEFT JOIN fee_details fd
    ON fd.transaction_sk = t.transaction_sk
GROUP BY
    t.transaction_sk,
    t.transaction_nk,
    t.client_id,
    c.client_code,
    c.client_name,
    t.location_id,
    l.location_code,
    l.location_name,
    l.mcc_code,
    l.mcc_description,
    l.city,
    l.state_code,
    l.region,
    t.transaction_ts,
    t.settlement_date,
    t.auth_code,
    t.batch_id,
    t.source_system,
    t.source_file_name,
    t.merchant_category,
    t.channel,
    t.entry_mode,
    t.card_network_code,
    n.network_name,
    t.card_type_code,
    ct.card_type_name,
    t.transaction_amount,
    t.currency_code,
    t.transaction_status;

CREATE OR REPLACE VIEW v_monthly_payment_cost_report AS
WITH cb AS (
    SELECT
        transaction_sk,
        COUNT(*) AS chargeback_count,
        SUM(chargeback_amount) AS chargeback_amount,
        SUM(chargeback_fee_amount) AS chargeback_fee_amount
    FROM chargebacks
    GROUP BY transaction_sk
)
SELECT
    f.settlement_month,
    f.client_id,
    f.client_code,
    f.client_name,
    f.location_id,
    f.location_code,
    f.location_name,
    f.region,
    f.state_code,
    f.mcc_code,
    f.mcc_description,
    f.merchant_category,
    f.card_network_code,
    f.network_name,
    f.card_type_code,
    f.card_type_name,
    f.channel,
    COUNT(*) AS transaction_count,
    SUM(f.transaction_amount) AS processed_volume,
    SUM(f.total_fee_amount) AS total_fee_amount,
    SUM(f.interchange_fee_amount) AS interchange_fee_amount,
    SUM(f.network_assessment_fee_amount) AS network_assessment_fee_amount,
    SUM(f.processor_markup_fee_amount) AS processor_markup_fee_amount,
    ROUND(SUM(f.transaction_amount) / NULLIF(COUNT(*), 0), 2) AS average_ticket_size,
    ROUND(SUM(f.total_fee_amount) / NULLIF(SUM(f.transaction_amount), 0) * 100, 5) AS effective_fee_rate_pct,
    SUM(CASE WHEN f.fee_detail_count = 0 THEN 1 ELSE 0 END) AS missing_fee_transaction_count,
    SUM(f.fee_component_anomaly_count) AS fee_component_anomaly_count,
    NVL(SUM(cb.chargeback_count), 0) AS chargeback_count,
    NVL(SUM(cb.chargeback_amount), 0) AS chargeback_amount,
    NVL(SUM(cb.chargeback_fee_amount), 0) AS chargeback_fee_amount
FROM v_transaction_fee_fact f
LEFT JOIN cb
    ON cb.transaction_sk = f.transaction_sk
WHERE f.transaction_status = 'SETTLED'
GROUP BY
    f.settlement_month,
    f.client_id,
    f.client_code,
    f.client_name,
    f.location_id,
    f.location_code,
    f.location_name,
    f.region,
    f.state_code,
    f.mcc_code,
    f.mcc_description,
    f.merchant_category,
    f.card_network_code,
    f.network_name,
    f.card_type_code,
    f.card_type_name,
    f.channel;

CREATE OR REPLACE VIEW v_client_monthly_summary AS
SELECT
    settlement_month,
    client_id,
    client_code,
    client_name,
    SUM(transaction_count) AS transaction_count,
    SUM(processed_volume) AS processed_volume,
    SUM(total_fee_amount) AS total_fee_amount,
    ROUND(SUM(total_fee_amount) / NULLIF(SUM(processed_volume), 0) * 100, 5) AS effective_fee_rate_pct,
    SUM(chargeback_count) AS chargeback_count,
    SUM(chargeback_amount) AS chargeback_amount,
    SUM(missing_fee_transaction_count) AS missing_fee_transaction_count,
    SUM(fee_component_anomaly_count) AS fee_component_anomaly_count
FROM v_monthly_payment_cost_report
GROUP BY settlement_month, client_id, client_code, client_name;

CREATE OR REPLACE VIEW v_recurring_management_report AS
WITH cb AS (
    SELECT
        transaction_sk,
        COUNT(*) AS chargeback_count,
        SUM(chargeback_amount) AS chargeback_amount,
        SUM(chargeback_fee_amount) AS chargeback_fee_amount
    FROM chargebacks
    GROUP BY transaction_sk
),
base AS (
    SELECT
        f.*,
        NVL(cb.chargeback_count, 0) AS chargeback_count,
        NVL(cb.chargeback_amount, 0) AS chargeback_amount,
        NVL(cb.chargeback_fee_amount, 0) AS chargeback_fee_amount
    FROM v_transaction_fee_fact f
    LEFT JOIN cb
        ON cb.transaction_sk = f.transaction_sk
    WHERE f.transaction_status = 'SETTLED'
)
SELECT
    'DAILY' AS cadence,
    settlement_date AS period_start,
    client_id,
    client_code,
    client_name,
    location_id,
    location_code,
    location_name,
    card_network_code,
    network_name,
    card_type_code,
    card_type_name,
    channel,
    COUNT(*) AS transaction_count,
    SUM(transaction_amount) AS processed_volume,
    SUM(total_fee_amount) AS total_fee_amount,
    ROUND(SUM(total_fee_amount) / NULLIF(SUM(transaction_amount), 0) * 100, 5) AS effective_fee_rate_pct,
    SUM(chargeback_count) AS chargeback_count,
    SUM(chargeback_amount) AS chargeback_amount,
    SUM(chargeback_fee_amount) AS chargeback_fee_amount
FROM base
GROUP BY
    settlement_date,
    client_id,
    client_code,
    client_name,
    location_id,
    location_code,
    location_name,
    card_network_code,
    network_name,
    card_type_code,
    card_type_name,
    channel

UNION ALL

SELECT
    'WEEKLY' AS cadence,
    TRUNC(settlement_date, 'IW') AS period_start,
    client_id,
    client_code,
    client_name,
    location_id,
    location_code,
    location_name,
    card_network_code,
    network_name,
    card_type_code,
    card_type_name,
    channel,
    COUNT(*) AS transaction_count,
    SUM(transaction_amount) AS processed_volume,
    SUM(total_fee_amount) AS total_fee_amount,
    ROUND(SUM(total_fee_amount) / NULLIF(SUM(transaction_amount), 0) * 100, 5) AS effective_fee_rate_pct,
    SUM(chargeback_count) AS chargeback_count,
    SUM(chargeback_amount) AS chargeback_amount,
    SUM(chargeback_fee_amount) AS chargeback_fee_amount
FROM base
GROUP BY
    TRUNC(settlement_date, 'IW'),
    client_id,
    client_code,
    client_name,
    location_id,
    location_code,
    location_name,
    card_network_code,
    network_name,
    card_type_code,
    card_type_name,
    channel

UNION ALL

SELECT
    'MONTHLY' AS cadence,
    settlement_month AS period_start,
    client_id,
    client_code,
    client_name,
    location_id,
    location_code,
    location_name,
    card_network_code,
    network_name,
    card_type_code,
    card_type_name,
    channel,
    COUNT(*) AS transaction_count,
    SUM(transaction_amount) AS processed_volume,
    SUM(total_fee_amount) AS total_fee_amount,
    ROUND(SUM(total_fee_amount) / NULLIF(SUM(transaction_amount), 0) * 100, 5) AS effective_fee_rate_pct,
    SUM(chargeback_count) AS chargeback_count,
    SUM(chargeback_amount) AS chargeback_amount,
    SUM(chargeback_fee_amount) AS chargeback_fee_amount
FROM base
GROUP BY
    settlement_month,
    client_id,
    client_code,
    client_name,
    location_id,
    location_code,
    location_name,
    card_network_code,
    network_name,
    card_type_code,
    card_type_name,
    channel;

CREATE OR REPLACE VIEW v_fee_driver_mom AS
WITH monthly_driver AS (
    SELECT
        settlement_month,
        client_id,
        client_code,
        client_name,
        location_id,
        location_name,
        card_network_code,
        network_name,
        card_type_code,
        card_type_name,
        merchant_category,
        SUM(transaction_count) AS transaction_count,
        SUM(processed_volume) AS processed_volume,
        SUM(total_fee_amount) AS total_fee_amount
    FROM v_monthly_payment_cost_report
    GROUP BY
        settlement_month,
        client_id,
        client_code,
        client_name,
        location_id,
        location_name,
        card_network_code,
        network_name,
        card_type_code,
        card_type_name,
        merchant_category
)
SELECT
    settlement_month,
    client_id,
    client_code,
    client_name,
    location_id,
    location_name,
    card_network_code,
    network_name,
    card_type_code,
    card_type_name,
    merchant_category,
    transaction_count,
    processed_volume,
    total_fee_amount,
    LAG(total_fee_amount) OVER (
        PARTITION BY client_id, location_id, card_network_code, card_type_code, merchant_category
        ORDER BY settlement_month
    ) AS prior_month_fee_amount,
    total_fee_amount - NVL(
        LAG(total_fee_amount) OVER (
            PARTITION BY client_id, location_id, card_network_code, card_type_code, merchant_category
            ORDER BY settlement_month
        ),
        0
    ) AS fee_amount_change,
    ROUND(
        (total_fee_amount - NVL(
            LAG(total_fee_amount) OVER (
                PARTITION BY client_id, location_id, card_network_code, card_type_code, merchant_category
                ORDER BY settlement_month
            ),
            0
        )) / NULLIF(
            LAG(total_fee_amount) OVER (
                PARTITION BY client_id, location_id, card_network_code, card_type_code, merchant_category
                ORDER BY settlement_month
            ),
            0
        ) * 100,
        2
    ) AS fee_amount_change_pct
FROM monthly_driver;

CREATE OR REPLACE VIEW v_validation_exception_live AS
SELECT
    TRUNC(MIN(settlement_date), 'MM') AS settlement_month,
    'DUPLICATE_TRANSACTION_NATURAL_KEY' AS exception_type,
    CASE WHEN COUNT(*) > 2 THEN 'HIGH' ELSE 'MEDIUM' END AS severity,
    'TRANSACTION_GROUP' AS entity_type,
    MIN(TO_CHAR(transaction_sk)) AS entity_id,
    client_id,
    location_id,
    client_id || ':' || location_id || ':' || transaction_nk || ':' || TO_CHAR(transaction_ts, 'YYYY-MM-DD HH24:MI:SS') || ':' || TO_CHAR(transaction_amount) AS exception_key,
    'Duplicate transaction group contains ' || COUNT(*) || ' rows for the same business transaction key.' AS exception_message,
    SYSTIMESTAMP AS detected_ts
FROM payment_transactions
GROUP BY
    client_id,
    location_id,
    transaction_nk,
    transaction_ts,
    transaction_amount
HAVING COUNT(*) > 1

UNION ALL

SELECT
    TRUNC(t.settlement_date, 'MM') AS settlement_month,
    'MISSING_FEE_DETAIL' AS exception_type,
    'HIGH' AS severity,
    'TRANSACTION' AS entity_type,
    TO_CHAR(t.transaction_sk) AS entity_id,
    t.client_id,
    t.location_id,
    TO_CHAR(t.transaction_sk) AS exception_key,
    'Settled transaction has no fee detail rows and cannot be fully reconciled.' AS exception_message,
    SYSTIMESTAMP AS detected_ts
FROM payment_transactions t
WHERE t.transaction_status = 'SETTLED'
  AND NOT EXISTS (
      SELECT 1
      FROM fee_details fd
      WHERE fd.transaction_sk = t.transaction_sk
  )

UNION ALL

SELECT
    TRUNC(t.settlement_date, 'MM') AS settlement_month,
    'FEE_COMPONENT_OUT_OF_RANGE' AS exception_type,
    CASE
        WHEN fd.fee_rate_pct > fd.expected_high_rate_pct * 3 OR fd.fee_rate_pct < 0
        THEN 'HIGH'
        ELSE 'MEDIUM'
    END AS severity,
    'FEE_DETAIL' AS entity_type,
    TO_CHAR(fd.fee_detail_id) AS entity_id,
    t.client_id,
    t.location_id,
    TO_CHAR(fd.fee_detail_id) AS exception_key,
    'Fee component ' || fd.fee_component || ' rate ' || TO_CHAR(fd.fee_rate_pct) ||
        '% is outside expected range ' || TO_CHAR(fd.expected_low_rate_pct) ||
        '% to ' || TO_CHAR(fd.expected_high_rate_pct) || '%.' AS exception_message,
    SYSTIMESTAMP AS detected_ts
FROM fee_details fd
JOIN payment_transactions t
    ON t.transaction_sk = fd.transaction_sk
WHERE fd.fee_rate_pct < fd.expected_low_rate_pct
   OR fd.fee_rate_pct > fd.expected_high_rate_pct

UNION ALL

SELECT
    settlement_month,
    'EFFECTIVE_FEE_RATE_OUT_OF_BAND' AS exception_type,
    CASE
        WHEN effective_fee_rate_pct > 9 OR effective_fee_rate_pct < 0
        THEN 'HIGH'
        ELSE 'MEDIUM'
    END AS severity,
    'TRANSACTION' AS entity_type,
    TO_CHAR(transaction_sk) AS entity_id,
    client_id,
    location_id,
    TO_CHAR(transaction_sk) AS exception_key,
    'Transaction effective fee rate ' || TO_CHAR(effective_fee_rate_pct) || '% is outside expected management-reporting band.' AS exception_message,
    SYSTIMESTAMP AS detected_ts
FROM v_transaction_fee_fact
WHERE transaction_status = 'SETTLED'
  AND (effective_fee_rate_pct < 0.3 OR effective_fee_rate_pct > 6.0)

UNION ALL

SELECT
    TRUNC(settlement_date, 'MM') AS settlement_month,
    'NEGATIVE_OR_ZERO_TRANSACTION_AMOUNT' AS exception_type,
    'HIGH' AS severity,
    'TRANSACTION' AS entity_type,
    TO_CHAR(transaction_sk) AS entity_id,
    client_id,
    location_id,
    TO_CHAR(transaction_sk) AS exception_key,
    'Transaction amount is zero or negative and should not enter settled-volume reporting.' AS exception_message,
    SYSTIMESTAMP AS detected_ts
FROM payment_transactions
WHERE transaction_amount <= 0;
