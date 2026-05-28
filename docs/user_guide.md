# User Guide

## Purpose

The Payment Cost Intelligence Dashboard helps operations and client-facing teams review monthly card-acceptance costs, identify fee drivers, and validate reports before client delivery.

## Using The Dashboard

1. Select the settlement month in the sidebar.
2. Select either all clients or a specific client.
3. Review the KPI row for total transactions, processed volume, fees, effective rate, and chargebacks.
4. Use the network chart to identify which card networks are contributing the most fees.
5. Review the top-location chart to identify merchant locations with the highest fee burden.
6. Review the fee component split to understand how total cost breaks into interchange, network assessment, and processor markup.
7. Use the ad-hoc fee drivers table to answer questions about monthly fee movement.
8. Review validation exceptions before sending reports externally.
9. Use the report detail table for audit, export, or client-specific follow-up.

## How To Interpret Effective Fee Rate

Effective fee rate is calculated as:

```text
total fee amount / processed volume * 100
```

Example:

```text
$2,500 in total fees / $100,000 in processed volume = 2.50%
```

This metric allows clients to compare payment cost across locations, networks, card types, and months even when transaction volume differs.

## How To Answer A Fee Spike Question

If a client asks why fees increased:

1. Select the month with the fee spike.
2. Filter to the client.
3. Review top fee drivers by location, network, card type, and merchant category.
4. Compare total fee increase to processed volume increase.
5. Check whether effective fee rate increased or whether fees rose because volume rose.
6. Review validation exceptions to rule out duplicates or abnormal fee rows.
7. Document the driver in plain business language.

Example response:

```text
Fees increased mainly because the Denver location processed more rewards credit transactions in March. Processed volume increased, and the card mix shifted toward higher-cost rewards cards. The validation layer also confirmed that no duplicate transaction group materially inflated the total.
```

## Delivery Guidance

Before sending a monthly report:

- run `pkg_payment_reports.run_monthly_validation`
- review high-severity exceptions
- reconcile dashboard totals to Oracle source totals
- export the report CSV if the client needs an offline file
- document any known data-quality exceptions in the delivery note

