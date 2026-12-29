# Power BI Report Notes

## Report pages

1. **Executive Overview** — claims, billed charges, net collections, net collection rate, clean claim rate, initial denial rate, monthly billed vs. collections, payer denial rates, AR aging buckets, and top denial codes.
2. **Denial Management** — initial/final denial rates, initial denial dollars, preventable denial rate, appeals filed, appeal success, monthly trend, payer and specialty analysis.
3. **Collections & Payments** — billed vs. collected trend, net collections by payer and specialty, and average days to pay by payer.
4. **AR Aging Analysis** — latest snapshot AR, AR 120+ days, insurance vs. patient AR trend, payer/specialty AR distribution, and aging buckets.

The Year, Payer, and Specialty slicers are synchronized across report pages. The report subtitle distinguishes the service period (2024–2025) from the AR run-out through March 2026.

## Date semantics

- The Year slicer represents **claim service year** and filters service-period KPIs.
- The AR snapshot measures intentionally show the latest available snapshot (31 March 2026), independent of the service-year slicer.
- This is a business-definition choice: service date and snapshot date answer different questions. A separate snapshot-date dimension can be added later if snapshot-year filtering is required.

## Reviewed DAX measures

### Net Collection Rate

```dax
Net Collection Rate =
DIVIDE(
    SUM(STG_CLAIMS[NET_COLLECTIONS]),
    SUM(STG_CLAIMS[COLLECTIBLE_CHARGES]),
    0
)
```

Collectible Charges are defined in the staging view as billed charges less contractual and other adjustments. Therefore, this is not the same as Net Collections divided by Total Billed.

### Latest Snapshot AR

```dax
Latest Snapshot AR =
VAR LatestDate = MAX(STG_AR_SNAPSHOTS[SNAPSHOT_DATE])
RETURN
CALCULATE(
    SUM(STG_AR_SNAPSHOTS[TOTAL_AR]),
    STG_AR_SNAPSHOTS[SNAPSHOT_DATE] = LatestDate
)
```

### AR 120+ Days

```dax
AR 120+ Days =
VAR LatestDate = MAX(STG_AR_SNAPSHOTS[SNAPSHOT_DATE])
RETURN
CALCULATE(
    SUM(STG_AR_SNAPSHOTS[TOTAL_AR]),
    STG_AR_SNAPSHOTS[SNAPSHOT_DATE] = LatestDate,
    STG_AR_SNAPSHOTS[AR_AGING_BUCKET] = "120+ Days"
)
```

The two AR measures are semi-additive and must be evaluated at one snapshot date. Their displayed values in the final report are approximately $2.43M and $1.85M respectively.

## Measures in the semantic model

The report's `_Measures` table contains 14 measures:

- Appeal Success Rate
- Appeals Filed
- AR 120+ Days
- Avg Days to Pay
- Clean Claim Rate
- Final Denial Rate
- Initial Denial Dollars
- Initial Denial Rate
- Latest Snapshot AR
- Net Collection Rate
- Net Collections
- Preventable Denial Rate
- Total Billed
- Total Claims

The three formulas above were explicitly reviewed. Other measure formulas should be inspected in the PBIX before publishing a complete DAX reference.

## Synthetic-data interpretation

- The service period ends on 31 December 2025; AR snapshots continue through 31 March 2026 to show run-out.
- The decline in AR during the run-out period reflects the generated scenario in which new service activity ends and outstanding balances continue to settle.
- Rates are outputs of synthetic modelling assumptions, not external industry benchmarks.
- Positive-balance snapshot AR differs slightly from net claim-level outstanding AR because credit balances/refunds are treated separately.