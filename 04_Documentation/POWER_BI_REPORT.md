# Power BI Report Notes

## Report pages

1. **Executive Overview** — claims, billed charges, net collections, net collection rate, clean claim rate, initial denial rate, monthly billed vs. collections, payer denial rates, AR aging buckets, and top denial codes.
2. **Denial Management** — initial/final denial rates, initial denial dollars, preventable denial rate (`96.40%` synthetic assumption — see note below), appeals filed, appeal success, monthly trend (noting recent service months are still maturing), **Initial Denied Dollars by Payer & Denial Code matrix**, specialty analysis, and top denial codes.
3. **Collections & Payments** — claims, billed charges, net collections, net collection rate, **avg days to pay** (*first submission to first insurance payment, excl. Self-Pay*), **Total Write-offs (`$7.11M`)**, billed vs. collected trend, and net collections by payer and specialty.
4. **AR Aging Analysis** — latest snapshot AR, AR 120+ days, avg days to pay, net collection rate, appeals filed, **`% AR 120+` (`76.0%`)**, insurance vs. patient AR trend, payer/specialty AR distribution, and aging buckets.

> **PDF export limitation:** On Page 2, the interactive `Initial Denied Dollars by Payer & Denial Code` matrix scrolls horizontally and vertically inside Power BI Desktop; in the static PDF/JPG export, some payers and denial-code columns (including `CO-4`, `CO-50`, and `CO-97`) are clipped outside the viewport. The interactive PBIX is the primary detailed view.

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

### Denial Write-offs *(added 30 December 2026)*

```dax
Denial Write-offs = SUM(STG_CLAIMS[DENIAL_WRITEOFF_AMOUNT])
```

Total billed-value denial write-offs: **`$5,884,134.86`**.

### Patient Write-offs *(added 30 December 2026)*

```dax
Patient Write-offs = SUM(STG_CLAIMS[PATIENT_WRITEOFF_AMOUNT])
```

Total patient bad-debt and small-balance write-offs: **`$1,223,335.12`**.

### Total Write-offs *(added 30 December 2026)*

```dax
Total Write-offs = [Denial Write-offs] + [Patient Write-offs]
```

Combined write-offs displayed on Page 3 (`Collections & Payments`): **`$7,107,469.98`** (`$7.11M`).

### % AR 120+ *(added 30 December 2026)*

```dax
% AR 120+ = DIVIDE([AR 120+ Days], [Latest Snapshot AR], 0)
```

Share of the latest positive AR snapshot (`2026-03-31`) aged `120+ Days`: `$1,848,062.51 / $2,433,159.01 = 75.95%`, displayed as **`76.0%`** on Page 4 (`AR Aging Analysis`).

## Measures in the semantic model

The report's `_Measures` table contains **18 measures** (14 original + 4 added during the 30 December 2026 refinement). The final PBIX (`US_Healthcare_RCM_Analytics_Final.pbix`) stores its `DataModel` in compressed binary format with no uncompressed `DataModelSchema` / `model.bim`, so the **11 other legacy measure formulas** are intentionally left undocumented rather than invented:

- **Documented formulas (7):** `Net Collection Rate`, `Latest Snapshot AR`, `AR 120+ Days`, **`Denial Write-offs`**, **`Patient Write-offs`**, **`Total Write-offs`**, **`% AR 120+`**
- **Other measures referenced in PBIR visuals (11, formulas not exported):** `Total Claims`, `Total Billed`, `Net Collections`, `Clean Claim Rate`, `Initial Denial Rate`, `Final Denial Rate`, `Initial Denial Dollars`, `Preventable Denial Rate`, `Appeals Filed`, `Appeal Success Rate`, `Avg Days to Pay`

To publish a complete verbatim DAX appendix, export the remaining 11 measure expressions directly from Power BI Desktop (Model View / DAX Query View).

## Synthetic-data interpretation

- The service period ends on 31 December 2025; AR snapshots continue through 31 March 2026 to show run-out.
- Recent service months are still maturing, so late declines in the final denial rate trend are **not** proof of operational improvement.
- The decline in AR during the run-out period reflects the generated scenario in which new service activity ends and outstanding balances continue to settle.
- **96.40% Preventable Denial Rate** is a synthetic dictionary assumption (8 of 9 generated active denial codes are marked preventable; only `CO-119` is non-preventable), not an industry benchmark.
- Rates are outputs of synthetic modeling assumptions, not external industry benchmarks.
- Positive-balance snapshot AR differs slightly from net claim-level outstanding AR because credit balances/refunds are treated separately.