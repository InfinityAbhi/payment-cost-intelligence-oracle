# Troubleshooting Story

## Scenario

A client reported that their March payment-cost report looked too high. The dashboard showed a higher processed volume and total fee amount than expected, especially for one merchant location.

## Business Symptom

The business-facing issue was:

```text
The client's March total fees appear overstated compared with their internal settlement summary.
```

This is a business-to-system analysis problem. The analyst has to translate a client-facing concern into a technical investigation path.

## Investigation

The first step was to compare report totals to source transaction totals by client, location, and settlement month. The variance was isolated to one location.

Next, the transaction-level data was grouped by natural business key:

- client ID
- location ID
- transaction natural key
- transaction timestamp
- transaction amount

That grouping showed duplicate transaction records. The duplicates had different load surrogate keys, but the same business transaction identity. This meant the report was counting the same real-world payment more than once.

## Root Cause

The source payment file had been replayed after a gateway delivery issue. The loader accepted the replayed records because the table primary key was a load surrogate key, not the business transaction key.

This is common in reporting systems: a surrogate key protects the load process, but the business still needs duplicate detection on natural keys.

## Fix

The project adds a validation rule in `v_validation_exception_live`:

```sql
GROUP BY client_id, location_id, transaction_nk, transaction_ts, transaction_amount
HAVING COUNT(*) > 1
```

The validation package then writes those duplicate groups into `validation_results` before the report is sent.

## Prevention

Future improvements could include:

- staging table deduplication before inserting into `payment_transactions`
- a unique constraint on trusted source-system transaction IDs when available
- report-run blocking when high-severity duplicates exist
- exception workflow requiring analyst approval before client delivery

## Client Explanation

Plain-language explanation:

```text
The March report was overstated because a source payment file was replayed, which created duplicate transaction records for one location. I traced the variance to repeated transaction keys, added a validation rule to flag duplicate transaction groups, and updated the reporting process so high-severity duplicates are reviewed before reports are delivered.
```

