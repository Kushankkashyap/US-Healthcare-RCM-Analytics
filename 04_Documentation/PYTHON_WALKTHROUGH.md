# Python Analysis Walkthrough & Interview Guide

> **Synthetic Data Disclaimer:** All records, payers (`(Simulated)`), claims, denials, and financial metrics in this project are **100% synthetic/simulated**. Rates and timings reflect modeling assumptions for analytics engineering practice — **not** real-world industry benchmarks.

This guide explains the Python layer of **US Healthcare RCM Analytics** in plain English so any junior or early-mid Data Analyst can understand and walk through every step comfortably in an interview.

---

## 1. Files Covered

- **Notebook 02:** `02_Python/notebooks/02_Data_Cleaning_and_Validation.ipynb`
  - **Goal:** Prove the raw CSVs are complete, relational keys are valid, business rules hold, and dollars tie out before analyzing anything.
  - **Output:** `02_Python/outputs/validation_checklist_summary.csv` (**27/27 PASS**)
- **Notebook 03:** `02_Python/notebooks/03_RCM_EDA_KPIs_and_Visualizations.ipynb`
  - **Goal:** Calculate all core KPIs per `04_Documentation/KPI_definitions.md`, reconcile against `05_Validation/validation_summary.md`, compute practical descriptive statistics, and generate 5 portfolio charts.
  - **Outputs:** `02_Python/outputs/kpi_summary.csv` (**18/18 MATCH**) and 5 PNG charts (300 DPI) in `02_Python/outputs/charts/`.

*(Note: `01_dataset_exploration.ipynb` is the earlier initial profiling notebook and was kept unchanged.)*

---

## 2. Plain-English Walkthrough

### Notebook 02: Data Cleaning & Validation

| Section | What it does | Why it matters in RCM |
|---|---|---|
| **0. Setup** | Imports `gc`, `Path`, `numpy`, `pandas`; resolves paths relative to the repo root. | Keeps the notebook portable and reproducible on any machine. |
| **1. Row Counts** | Loops over `_row_counts.csv` and reads only the first column (`usecols=[0]`) of each CSV. | Confirms all **33 business CSVs** (**4,252,280** total rows) are intact without loading all 394 MB into RAM at once. |
| **2. Duplicate Primary Keys** | Checks `.duplicated().sum()` and `.isna().sum()` on the ID column of 7 core tables (`dim_patient`, `fact_encounters`, `fact_claims`, `fact_claim_service_lines`, `fact_denials`, `fact_appeals`, `fact_payment_allocations`). | Duplicate IDs cause silent fan-out and double counting in SQL joins and Power BI. Result: **0 duplicates, 0 null IDs**. |
| **3. Null Profiling** | Flags every column with nulls and compares it against a list of **expected business nulls**. | Not every blank is an error (e.g., open claims have blank `claim_closed_date`; `Pending Review` appeals have blank `appeal_decision_date`). Result: **0 unexpected null columns**. |
| **3b. Payment Allocation Rules** | Uses `pd.crosstab()` to check that `remittance_id` and `patient_payment_id` are mutually exclusive by `payment_source`, and counts negative amounts. | Insurance ERA rows link to `remittance_id`; patient rows link to `patient_payment_id`. Negative rows (**2,921**) are valid reversals/refunds and are **never dropped**. |
| **3c. Blank Submission Dates** | Cross-tabs `is_self_pay_flag` vs. `claim_status` for rows missing `first_submission_date`. | Confirms blank submission dates belong to self-pay claims (which never go to a clearinghouse) or pending claims. |
| **4. Foreign-Key Orphan Checks** | Uses `merge(..., how="left", indicator=True)` and `.isin()` along the chain `patient/payer <- claims <- service lines <- denials <- appeals`. | Guarantees no child record references a missing parent. Result: **0 orphans**. |
| **5. Date Logic & Cut-Off** | Checks `encounter_date <= claim_created_date <= first_submission_date` and confirms no dates exceed `2026-03-31` across 17 date columns. | Turnaround KPIs break if dates are out of order or leak past the run-out cut-off. Result: **0 violations**. |
| **6. Financial Tie-Outs** | Reconciles `fact_claim_service_lines.billed_amount` to `fact_claims.billed_amount` (**`$81,300,483.01`**) and `fact_payment_allocations.allocated_amount` to claim-level Net Collections (**`$28,832,824.21`**). Also confirms `fact_patient_responsibility` (**`$5,577,413.46`**) is an AR transfer, not cash. | Header totals must tie to transaction ledgers to the penny. Result: **`$0.00` diff, 0 claim mismatches**. |
| **7. Export** | Saves `validation_checklist_summary.csv`. | Creates an auditable sign-off artifact. |

### Notebook 03: EDA, KPIs, Statistics & Visualizations

| Section | What it does | Key verified result |
|---|---|---|
| **1. Claim-Level KPIs** | Reads needed columns from `fact_claims.csv`; calculates Revenue, Denial, and Operations KPIs (excluding self-pay where required). | Billed **`$81.30M`**, Allowed **`$30.35M`**, Net Collections **`$28.83M`** (**`75.14%`** to-date NCR), Initial Denial **`15.24%`**, Final Denial **`6.91%`**, Clean Claim **`73.71%`**, First Pass **`95.14%`**. |
| **2. Denials, Appeals & Leakage** | Filters `fact_denials` to `denial_sequence == 1` for initial denial metrics; excludes `Pending Review` from Appeal Success Rate; sums write-offs for Revenue Leakage (Q02); counts open work-queue items. | Initial Denied Amount **`$12.95M`**, Preventable Rate **`96.40%`**, Denial Recovery **`38.22%`**, Appeal Success **`29.27%`** (`529` pending excluded), Revenue Leakage **`$3.59M`**, Backlog **`2,634`**. |
| **3. AR Snapshot (`2026-03-31`)** | Filters `fact_ar_snapshots` to the single latest date and groups into 5 ordered aging buckets; computes `Days in AR` (Q13). | Ending positive AR **`$2,433,159.01`** (`5,727` claims), `120+ Days` **`$1.85M`** (`76.0%`), Run-out `Days in AR` **`328.54 days`** vs. active Dec 2025 **`52.60 days`**. |; run-out denominator uses 989 claims created in Jan-Mar 2026, whose service dates span 26 Feb-31 Dec 2025.
| **4. Reconciliation** | Exports `kpi_summary.csv` and compares 18 headline KPIs to `05_Validation/validation_summary.md`. | **18/18 MATCH** (`0.00` difference). |
| **5. Descriptive Stats** | Mean vs. median, std dev, P25/P50/P75/P90/P95, IQR outlier bounds, and Pearson correlation matrix on 6 claim metrics. | `billed_amount` mean **`$633.60`** vs. median **`$294.85`** (**19,026** high outliers); `days_to_pay` mean **`25.64`** vs. median **`23.00`** (**4,779** high outliers); `billed` vs. `allowed` **`r = 0.87`**, `days_to_adjudicate` vs. `days_to_pay` **`r = 0.69`**. |
| **6. 5 Portfolio Charts** | Saves 300 DPI PNGs with clear titles, labels, and synthetic-data footnotes. | Monthly claims & collections, payer initial vs. final denials, top denial codes by dollars, AR aging buckets, and correlation heatmap. |

---

## 3. The 8 Core Python Patterns Used

Everything in both notebooks is built from these 8 standard pandas / matplotlib patterns — no custom classes, decorators, or ML libraries:

```python
# 1. Memory-safe CSV loading (only needed columns + parsed dates)
df = pd.read_csv(path, usecols=["claim_id", "service_date", "billed_amount"], parse_dates=["service_date"])

# 2. Duplicate & null checks
df["claim_id"].duplicated().sum()
df.isna().sum()

# 3. Cross-tabulation for business-rule verification
pd.crosstab(df["payment_source"], df["remittance_id"].isna(), margins=True)

# 4. Finding orphan foreign keys with left merge indicator
orphans = child.merge(parent, on="claim_id", how="left", indicator=True)
(orphans["_merge"] == "left_only").sum()

# 5. Domain filtering (e.g., exclude self-pay claims from payer metrics)
adj = df[df["payer_adjudicated_flag"] == 1]

# 6. Grouping and aggregating KPIs
adj.groupby("payer_id", as_index=False).agg(claims=("claim_id", "count"), denied=("initial_denial_flag", "sum"))

# 7. Percentiles, IQR outliers, and correlation
q1, q3 = s.quantile(0.25), s.quantile(0.75)
iqr = q3 - q1
high_outliers = (s > q3 + 1.5 * iqr).sum()
df[numeric_cols].corr()

# 8. Simple Matplotlib/Seaborn charts + memory cleanup
fig, ax = plt.subplots(figsize=(10, 6))
ax.barh(labels, values)
fig.savefig(output_path, dpi=300)
plt.close(fig)
del df
gc.collect()
```

---

## 4. Key RCM Rules to Remember

1. **Do not drop valid nulls:** Blank columns often carry real workflow meaning (open claims, pending appeals, optional diagnosis codes, mutually exclusive payment source IDs).
2. **Do not drop negative amounts:** Negative values in `fact_payment_allocations` represent valid insurance recoupments/reversals and patient refunds.
3. **Exclude self-pay (`is_self_pay_flag == 1`) from payer/clearinghouse KPIs:** Self-pay claims never go through a clearinghouse or payer adjudication.
4. **Patient responsibility is NOT cash:** `fact_patient_responsibility` records AR transfers from Insurance AR to Patient AR. Cash is tracked in `fact_payment_allocations`.
5. **AR snapshots are semi-additive:** Never sum `fact_ar_snapshots` across multiple month-end dates — evaluate a single snapshot date (`2026-03-31`) only.
6. **Avoid double-counting re-denials:** Filter `fact_denials` to `denial_sequence == 1` for initial denial amounts and preventable rates.
7. **Exclude pending appeals from success rate:** `Appeal Success Rate = Overturned / (Overturned + Upheld)` (`Pending Review` excluded).

---

## 5. Likely Data Analyst Interview Questions (With Answers)

1. **Why didn't you drop nulls or negative rows during cleaning?**
   > In RCM data, blanks and negatives often represent real business states. Dropping `claim_closed_date` nulls would delete open AR; dropping `remittance_id` nulls would delete all patient payments; dropping negative allocations would erase `$245,947.79` in valid insurance reversals and patient refunds and break financial reconciliation.

2. **How did you keep Python safe on an 8 GB RAM machine with 4.25M rows?**
   > I never loaded all 33 CSVs at once. I loaded only the tables and columns needed (`usecols`), used `usecols=[0]` for row counts, and called `del df; gc.collect()` after finishing heavy tables.

3. **How did you verify there were no join bugs or orphan records?**
   > I verified unique primary keys on all 7 core tables, checked foreign keys with `merge(..., how="left", indicator=True)` and `.isin()` (0 orphans), and reconciled both billed charges and net collections between claim headers and detail ledgers (`$0.00` diff, 0 mismatches).

4. **Why is Net Collection Rate `75.14%` overall vs. `80.14%` on closed claims?**
   > The `75.14%` to-date rate keeps open AR in the denominator, so recent claims awaiting payment or appeals lower the ratio. Filtering to closed claims (`n = 122,585`) removes open AR and raises the rate to `80.14%`.

5. **Why is `Days in AR` equal to `328.54 days` on `2026-03-31`? Is that a bug?**
   > It is a run-out distortion, not a calculation error. Q13 uses ending positive snapshot AR divided by trailing 90-day average billed charges (by `claim_created_date`). At `2025-12-31`, positive AR is `$5,875,009.62` and trailing-90-day billed charges are `$10,052,918.98`, giving **`52.60 days`**. At `2026-03-31`, positive AR is `$2,433,159.01`, but only `989` claims were created in the Jan-Mar run-out window, with `$666,531.75` billed. Their service dates span `2025-02-26` to `2025-12-31` (600 are December service dates). The much smaller run-out denominator produces **`328.54 days`**; this is not a steady-state operating benchmark.

6. **Why report median and P90/P95 alongside the mean?**
   > Both `billed_amount` (mean `$633.60` vs. median `$294.85`) and `days_to_pay` (mean `25.64` vs. median `23.00`) are right-skewed. Outliers are valid high-cost procedures and complex/appealed claims, so we retain them and report medians/percentiles alongside means.

7. **Why is `line_count` vs. `billed_amount` only `r = 0.03`?**
   > High-cost single-line procedures (e.g., imaging or surgery) push the 1-line mean (`$633.13`) above the 2-line mean (`$550.28`), flattening linear correlation. However, the **median** bill rises steadily with line count (`$215.88` for 1 line to `$1,782.50` for 5 lines).

8. **Why is the Preventable Denial Rate `96.40%`?**
   > That reflects the synthetic code dictionary (`dim_denial_code.csv`), where 8 of the 9 generated denial codes are flagged preventable and only `CO-119` (`858` initial denial lines) is non-preventable.

9. **What is the difference between Initial and Final Denial Rate?**
   > Initial Denial Rate (`15.24%`) measures payer-adjudicated claims denied at first adjudication. Final Denial Rate (`6.91%`) measures claims that still ended in a denial write-off after corrected claims and appeals. The gap shows recovery effectiveness.

10. **What business action would you recommend first based on denials?**
    > On initial denials (`denial_sequence == 1`), **CO-50 (Medical Necessity)** drives **`$5.85M`** (`5,212` lines), and **CO-197 (Prior Authorization)** drives **`$1.91M`** on only **`920` lines** — the highest dollar impact per denied line. Strengthening upfront prior-authorization checks and clinical documentation edits targets the biggest financial opportunity.
