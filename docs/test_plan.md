# UAT Test Plan

## Objective

Validate that the Payment Cost Intelligence Dashboard produces accurate, secure, and explainable client management reports before delivery.

## Test Cases

| ID | Test Area | Test Scenario | Expected Result |
| --- | --- | --- | --- |
| UAT-001 | Data load | Load generated CSV files into Oracle | All reference, transaction, fee, and chargeback rows load without foreign-key errors |
| UAT-002 | Hierarchy | Select a client and review locations | Only that client's locations appear |
| UAT-003 | Monthly totals | Compare processed volume in `v_monthly_payment_cost_report` to transaction source totals | Totals match settled transaction source data |
| UAT-004 | Fee reconciliation | Compare total fees in report to sum of fee detail rows | Report total fees equal fee detail totals |
| UAT-005 | Effective rate | Recalculate total fees divided by processed volume | Dashboard effective rate matches manual calculation |
| UAT-006 | Duplicate detection | Query validation exceptions for duplicate natural keys | Duplicate transaction groups are flagged |
| UAT-007 | Missing fee detection | Query validation exceptions for missing fee detail | Settled transactions with zero fee rows are flagged |
| UAT-008 | Fee anomaly detection | Query validation exceptions for out-of-range fee component rates | Fee component anomalies are flagged with severity |
| UAT-009 | Month-over-month drivers | Review `v_fee_driver_mom` for a selected month | Fee increases are attributable by location, network, card type, and category |
| UAT-010 | Chargebacks | Compare dashboard chargeback count to `chargebacks` table | Counts and amounts match source chargeback data |
| UAT-011 | Security | Log in as a client-scoped user | User can only view assigned client records |
| UAT-012 | Export | Export monthly report to CSV | CSV row count and totals match dashboard filters |

## Validation Queries

Monthly processed volume check:

```sql
SELECT
    TRUNC(settlement_date, 'MM') AS settlement_month,
    client_id,
    SUM(transaction_amount) AS source_volume
FROM payment_transactions
WHERE transaction_status = 'SETTLED'
GROUP BY TRUNC(settlement_date, 'MM'), client_id;
```

Monthly report check:

```sql
SELECT
    settlement_month,
    client_id,
    SUM(processed_volume) AS report_volume
FROM v_monthly_payment_cost_report
GROUP BY settlement_month, client_id;
```

Validation exception summary:

```sql
SELECT
    severity,
    exception_type,
    COUNT(*) AS exception_count
FROM v_validation_exception_live
WHERE settlement_month = DATE '2026-03-01'
GROUP BY severity, exception_type
ORDER BY severity, exception_type;
```

## Exit Criteria

The report is ready for client delivery when:

- no unresolved high-severity exceptions remain, or high-severity exceptions are documented and approved
- dashboard totals reconcile to source transaction and fee tables
- user filters return expected rows
- row-level security is verified for client-facing users
- CSV export matches dashboard totals

