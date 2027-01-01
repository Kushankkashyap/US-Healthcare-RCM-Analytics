# US Healthcare RCM Analytics

An end-to-end synthetic US Healthcare Revenue Cycle Management (RCM) analytics project. It follows the revenue cycle from patient encounter and claim creation through payer adjudication, denials, remittances, payment allocation, appeals, and accounts receivable (AR).

> **Data disclaimer:** All records are synthetic/simulated. No real patient, provider, payer, or protected health information (PHI) is used. Payer names are suffixed with `(Simulated)`. Rates, payer behavior, and operational timings are modeling assumptions, not industry benchmarks.

## Project at a glance

| Area | Implementation |
|---|---|
| Source model | 33 business tables: 14 dimensions, 1 bridge, and 18 facts |
| Data volume | 4,252,280 rows across the 33 business tables |
| Service period | January 2024–December 2025 |
| Run-out cut-off | 31 March 2026 for payments, appeals, and AR snapshots |
| Python | Three executed notebooks, reusable modules, EDA, KPI calculations, and independent validation |
| Snowflake | `US_HEALTHCARE_DW` with `RAW`, `STAGING`, and `ANALYTICS` schemas |
| SQL Server | 33 tables / 4.25M rows loaded and verified; 21/67 nonclustered indexes created; T-SQL analytics executed |
| Power BI | Four-page report: Executive Overview, Denial Management, Collections & Payments, and AR Aging |

## Business questions

- How much was billed, collectible, collected, and left outstanding?
- Which payers and denial codes contribute most to initial denials?
- What are the clean claim, initial denial, and final denial rates?
- How successful are appeals, and how much is recovered?
- How much AR is aged beyond 120 days, and how is it distributed by payer and specialty?
- Which operational and financial patterns deserve management attention?

## Technology stack

- **Python:** Pandas, NumPy, Matplotlib, Seaborn, SciPy, Statsmodels, Jupyter
- **Data platforms:** Snowflake; SQL Server / SSMS scripts
- **Business intelligence:** Power BI, DAX, Power Query
- **Engineering:** SQL, ETL/ELT concepts, data validation, reconciliation, Git/GitHub

Saved notebook execution metadata records Python 3.12.7 for notebooks 01 and 02 and Python 3.13.7 for notebook 03. The current local `.venv` uses Python 3.13.7; dependency minimums are listed in `02_Python/requirements.txt`.

## End-to-end architecture

```text
33 synthetic source CSV tables
            |
            v
Python exploration, EDA, KPI calculations,
data-quality checks and financial reconciliation
            |
            v
Snowflake RAW (33 tables)
            |
            v
STAGING (4 standardized views)
            |
            v
ANALYTICS (2 business views + KPI queries)
            |
            v
Power BI semantic model and four report pages

SQL Server provides an alternative relational implementation path; database creation, CSV loading and analytical query execution have runtime evidence. Index creation is partially complete due local memory limits.
```

## Dataset model

The 33 business tables contain:

- **14 dimensions:** patient, coverage, payer, insurance plan, provider, facility, specialty, procedure, diagnosis, denial code, adjustment code, claim status, staff, and date.
- **1 bridge:** procedure-to-diagnosis combinations.
- **18 facts:** encounters, eligibility checks, prior authorizations, claims, service lines, claim status history, clearinghouse events, remittance batches, remittances, denials, appeals, patient payments, unapplied cash, payment allocations, patient responsibility, adjustments, AR snapshots, and work queue activity.

The model represents a 23-stage RCM lifecycle. Fact tables have different grains; claim, service-line, payment, denial, appeal, and month-end snapshot records must not be joined or aggregated without respecting their grain.

## Snowflake implementation

Database: `US_HEALTHCARE_DW`

| Layer | Objects |
|---|---|
| RAW | 33 source-aligned tables |
| STAGING | `STG_CLAIMS`, `STG_DENIALS`, `STG_APPEALS`, `STG_AR_SNAPSHOTS` |
| ANALYTICS | `VW_PAYER_PERFORMANCE`, `VW_DENIAL_SUMMARY`, ranking and KPI queries |

Six scripts are included under `03_Snowflake_SQL/`:

1. `01_setup_environment.sql`: database, schemas, named stage, CSV file format, and warehouse configuration.
2. `02_raw_tables_ddl.sql`: RAW table definitions.
3. `03_load_raw_data.sql`: 33 `COPY INTO` statements and load reconciliation.
4. `04_staging_views.sql`: four standardized staging views (updated `STG_CLAIMS` with `COPY GRANTS` and write-off columns).
5. `05_analytics_and_kpis.sql`: payer performance, denial summary, rankings, KPI checks, monthly `LAG()` trend (Q5), and payer share window query (Q6).
6. `06_refinement_validation.sql`: refinement validation evidence (`STG_CLAIMS` `COPY GRANTS` DDL, write-off checks, and Q05/Q06 test queries).

The Snowflake scripts were executed in the working environment and the resulting Snowflake objects were imported into Power BI (12 visible Snowflake model objects). See the [Snowflake load guide](04_Documentation/SNOWFLAKE_LOAD_GUIDE.md).

**Environment and load prerequisites:**
- **Warehouse:** `COMPUTE_WH` (`XSMALL`, auto-suspend/auto-resume; must exist before running `01_setup_environment.sql`).
- **Internal stage:** `US_HEALTHCARE_DW.RAW.RCM_FILE_STAGE`.
- **CSV file format:** `US_HEALTHCARE_DW.RAW.RCM_CSV_FORMAT` (`SKIP_HEADER = 1`, optional double-quote enclosure, whitespace trimming, empty fields as NULL).
- **Upload step:** Upload all 33 business CSV files (excluding `_row_counts.csv`) directly to the stage with original filenames before running `03_load_raw_data.sql`.

**Key business rules in the views:**
- Initial-denial summaries filter `DENIAL_SEQUENCE = 1` to avoid counting re-denials twice.
- Payer performance excludes self-pay claims with `IS_SELF_PAY_FLAG = 0`.
- `STG_APPEALS.IS_DECIDED_FLAG` marks appeals as decided only when the status is `Overturned` or `Upheld`.
- AR snapshot balances are semi-additive; analyze one `SNAPSHOT_DATE` at a time.

## Python notebooks and analysis

| Notebook | Purpose |
|---|---|
| `01_dataset_exploration.ipynb` | Initial profiling, table inventory, nulls, duplicates, and descriptive exploration |
| `02_Data_Cleaning_and_Validation.ipynb` | Row counts, primary/foreign keys, expected nulls, date rules, and financial tie-outs |
| `03_RCM_EDA_KPIs_and_Visualizations.ipynb` | Revenue, denial, appeal, operations and AR KPIs; descriptive statistics; 5 charts |

The notebooks are saved with executed cells and outputs. The [Python walkthrough](04_Documentation/PYTHON_WALKTHROUGH.md) explains the business reasoning, validation decisions, and interview-level concepts.

## Power BI report

The final report contains four pages:

1. **Executive Overview**: claims, billed charges, net collections, collection rate, clean claim rate, initial denial rate, monthly billed vs. collections, payer denial rates, AR aging, and top denial codes.
2. **Denial Management**: initial/final denial rates, denied dollars, preventable denials (`96.40%` synthetic assumption), appeals, monthly trend (with maturing-cohort note), **Initial Denied Dollars by Payer & Denial Code matrix**, specialty analysis, and top denial codes.
3. **Collections & Payments**: claims, billed, net collections, collection rate, **avg days to pay** (*first submission to first insurance payment, excl. Self-Pay*), **Total Write-offs (`$7.11M`)**, collections by payer/specialty, and monthly billed vs. collected.
4. **AR Aging Analysis**: latest snapshot AR, 120+ day AR, avg days to pay, net collection rate, appeals filed, **`% AR 120+` (`76.0%`)**, insurance vs. patient AR trend, payer/specialty distribution, and aging buckets.

The report uses Year, Payer, and Specialty slicers. The Year slicer represents **service period**; the latest AR snapshot remains a separate point-in-time measure at 31 March 2026. The semantic model's `_Measures` table holds **18 measures** (14 original + `Denial Write-offs`, `Patient Write-offs`, `Total Write-offs`, and `% AR 120+`). Versioned final page previews are stored under `powerbi/screenshots/final_2026-12-30/` (legacy previews are preserved untouched under `powerbi/screenshots/`). The PBIX and PDF exports remain local. See the [Power BI report notes](04_Documentation/POWER_BI_REPORT.md).

## Power BI dashboard previews

The final four-page report (rendered from `US_Healthcare_RCM_Analytics_Final.pdf`) is shown below. Note: on Page 2, the interactive Payer × Denial Code matrix scrolls horizontally and vertically inside Power BI Desktop, so some payers and denial codes (including `CO-4`, `CO-50`, and `CO-97`) are clipped in the static PDF/JPG export.

### Executive Overview
![Executive Overview](powerbi/screenshots/final_2026-12-30/01_executive_overview.jpg)

### Denial Management
![Denial Management](powerbi/screenshots/final_2026-12-30/02_denial_management.jpg)

### Collections & Payments
![Collections and Payments](powerbi/screenshots/final_2026-12-30/03_collections_payments.jpg)

### AR Aging Analysis
![AR Aging Analysis](powerbi/screenshots/final_2026-12-30/04_ar_aging.jpg)

## Python EDA visual outputs

The EDA notebook generates five portfolio charts:

| Analysis | Preview |
|---|---|
| Monthly claims and collections | [View chart](02_Python/outputs/charts/01_monthly_claims_and_collections.jpg) |
| Initial denial rate by payer | [View chart](02_Python/outputs/charts/02_denial_rate_by_payer.jpg) |
| Top denial codes by dollars | [View chart](02_Python/outputs/charts/03_top_denial_codes_by_dollars.jpg) |
| AR aging buckets (31 Mar 2026) | [View chart](02_Python/outputs/charts/04_ar_aging_buckets_2026_03_31.jpg) |
| Numeric correlation heatmap | [View chart](02_Python/outputs/charts/05_numeric_correlation_heatmap.jpg) |

## Selected synthetic dataset results

| Metric | Result |
|---|---:|
| Claims | 128,316 |
| Billed charges | $81,300,483.01 |
| Allowed amount | $30,349,570.65 |
| Net collections | $28,832,824.21 |
| Net collection rate | 75.14% |
| Total write-offs | $7,107,469.98 |
| ↳ Denial write-offs (billed value) | $5,884,134.86 |
| ↳ Patient write-offs | $1,223,335.12 |
| Clean claim rate | 73.71% |
| Initial denial rate | 15.24% |
| Final denial rate | 6.91% |
| Appeal success rate | 29.27% |
| Positive AR snapshot (31 Mar 2026) | $2,433,159.01 |
| AR aged 120+ days | $1,848,062.51 (76.0%) |

### Financial waterfall (`fact_claims`)

| Step | Amount (USD) | % of Collectible |
|---|---:|---:|
| Billed charges | $81,300,483.01 | - |
| Less: Contractual adjustments *(incl. $1,242,625.10 Self-Pay Discount)* | −$42,781,028.30 | - |
| Less: Other adjustments *(Sequestration)* | −$146,154.19 | - |
| **Collectible charges** | **$38,373,300.52** | **100.00%** |
| Net collections *(to date)* | $28,832,824.21 | 75.14% |
| Total write-offs *($5,884,134.86 denial + $1,223,335.12 patient)* | $7,107,469.98 | 18.52% |
| Open AR *(claim-level cut-off)* | $2,433,006.33 | 6.34% |

*(Note: Revenue leakage values written-off denials at **expected allowed value** of `$2,363,078.47`, whereas claim-level `denial_writeoff_amount` of `$5,884,134.86` uses **billed value**.)*

### Key findings & actions (synthetic dataset)

- **Write-offs explain most of the collectible gap:** Out of `$38.37M` collectible, **`75.14%`** was collected, **`18.52%` (`$7.11M`)** was written off (primarily denial write-offs), and **`6.34%` (`$2.43M`)** remained open in AR.
- **Medical necessity (`CO-50`) and prior auth (`CO-197`) dominate initial denials:** Together they account for the majority of the `$12.95M` initial denied dollars; tightening pre-bill medical-necessity edits and prior-auth checks offers the highest modeled recovery lever.
- **Aging concentration reflects run-out effects:** **`76.0%` (`$1.85M`)** of the `2026-03-31` positive AR snapshot sits in `120+ Days` because service activity stopped on 31 December 2025. Recent service months are still maturing, so late dips in final denial rates are not proof of improvement.
- **Payer timing & denial spread:** `Medicaid Managed Care Plan A (Simulated)` shows the slowest payment cycle (`36` avg days from first submission to first insurance payment) vs. `Medicare Part B (Simulated)` (`19` days), highlighting payer-specific follow-up priorities.

**KPI interpretation:** Net Collection Rate is `Net Collections / Collectible Charges`, where collectible charges equal billed charges less contractual and other adjustments. It is not net collections divided by gross billed charges. The rate includes open AR in the denominator and is a to-date measure.

**AR interpretation:** Claim-level net outstanding AR at cut-off ($2,433,006.33) differs slightly from positive-balance snapshot AR ($2,433,159.01). These are different calculations and should not be conflated. AR snapshots are semi-additive; analyze one snapshot date at a time. Project Q13 defines Days in AR as ending positive snapshot AR divided by trailing 90-day average daily billed charges, using claim_created_date. Recalculated from the source CSVs, the active-period snapshot (2025-12-31) is **52.60 days**: $5,875,009.62 ending positive AR / ($10,052,918.98 trailing-90-day billed charges / 90). At run-out (2026-03-31), it is **328.54 days**: $2,433,159.01 / ($666,531.75 / 90), based on 989 claims created during the trailing window. Their service dates span 26 February to 31 December 2025 (600 have December service dates). Because the service period ended on 31 December 2025, the run-out window has much lower newly created claim volume and billed charges; the 328.54-day result is a synthetic run-out distortion, not a steady-state operating benchmark.

**Synthetic assumptions:** Initial denial and preventable denial rates are intentionally high in this synthetic dataset. The 96.40% preventable denial rate is driven by the generated denial-code dictionary (8 of 9 generated codes are marked preventable). These numbers are not representative of US healthcare industry benchmarks.

## Validation evidence

The independent validator reads the CSV files (not generator state), and the saved validation reports document:

- 33/33 business-table row counts matched the manifest.
- 372/372 data-quality checks passed.
- 53/53 financial reconciliation tests passed.
- No primary-key duplicates, required-value failures, foreign-key mismatches, or unexplained reconciliation failures were reported.

The Python EDA notebook also reports 18/18 headline KPI matches against the validation summary. These are existing local validation results; rerun the validator after changing the dataset or transformation logic.

## Repository structure

```text
US_Healthcare_RCM_Analytics/
├── .gitignore
├── README.md
├── 01_Source_Data/       # generated locally; excluded from Git
├── 02_Python/
│   ├── notebooks/
│   ├── outputs/
│   └── reusable Python modules and scripts
├── 03_Snowflake_SQL/
├── 03_SQL_Server/
├── 04_Documentation/
├── 05_Validation/
├── docs/                 # Project status and data policy
├── powerbi/screenshots/  # Rendered four-page report previews
└── PowerBI Dashboard/    # PBIX excluded from Git
```

## Reproduce the Python workflow

The full CSV dataset is intentionally not committed because it is approximately 394 MB. The deterministic generator is included.

On Windows:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r 02_Python/requirements.txt

# Optional: regenerate the synthetic CSV source tables
python 02_Python/generate_rcm_dataset.py

# Validate the source CSVs and produce audit/reconciliation reports
python 02_Python/validate_rcm_dataset.py

# Open the executed notebooks
jupyter lab
```

Run the generator from the repository root. It writes the business CSV files under `01_Source_Data/` (ignored by Git). The validation script expects those source CSVs to exist. See `04_Documentation/PYTHON_WALKTHROUGH.md`.

## SQL Server implementation

The SQL Server implementation has been executed on SQL Server 2022 Developer Edition:

- `RCM_Analytics` database created successfully with 33 tables and 80 foreign keys.
- All 33 CSV tables loaded and reconciled to **4,252,280 rows**.
- Q01–Q20 produced outputs in the final batch run; Q21 and Q22 were also executed separately. Q19–Q21 each returned zero reconciliation mismatches.
- 21 of 67 generated nonclustered indexes are currently built. The remaining 46 are pending because the local 8 GB machine hit SQL Server memory-grant waits during index creation.

The loader uses a generic `@root` path placeholder. Before a new load, update it to a folder that the SQL Server Database Engine service account can read. A Windows user-readable OneDrive folder is not automatically accessible to the SQL Server service account. The tested local staging location was `C:\RCM_Data`; it is not hardcoded into the canonical project loader.

The SQL Server generator now preserves decimal CSV tokens for `base_charge`, `days_to_resolution` and `days_to_decision`. The generated index script is idempotent (`IF NOT EXISTS`) and can be rerun after additional RAM is available; do not reload the data just to finish indexing.

See the [SQL Server guide](04_Documentation/SQL_SERVER_GUIDE.md) and [SQL Server runtime validation evidence](05_Validation/SQL_SERVER_RUNTIME_VALIDATION.md).
## Scope and limitations

- All data, payers, identifiers, and operational behavior are synthetic.
- Secondary insurance / coordination of benefits and deductible accumulators are not modeled.
- CO-18 is present in the denial-code dictionary but duplicate-denial generation is not implemented.
- Denial and appeal assumptions are engineered to provide useful analytical cases, not to model the actual US payer market.
- The 31 March 2026 AR snapshot is a run-out snapshot after the service period ends in December 2025; run-out effects influence aging and days-in-AR interpretation.

## Current delivery status

- [x] Synthetic 33-table RCM data model and generator
- [x] Three executed Python notebooks and KPI/EDA outputs
- [x] Independent validation and financial reconciliation reports
- [x] Snowflake RAW, STAGING and ANALYTICS implementation executed in working environment
- [x] SQL Server database and 33-table CSV load runtime verified
- [ ] Complete remaining 46 of 67 nonclustered indexes when adequate memory is available
- [x] Four-page Power BI report built and visually reviewed
- [x] Versioned final dashboard screenshots (`powerbi/screenshots/final_2026-12-30/`) and Python EDA chart previews published
- [x] Fresh repository created with a clean Git history (GitHub `noreply` author); legacy repository retained separately as a `PRIVATE`, `ARCHIVED` backup
- [x] Public release live at `github.com/Kushankkashyap/US-Healthcare-RCM-Analytics`

> This curated source release is **publicly published** with a clean Git history. The legacy repository (`US-Healthcare-RCM-Analytics-Archive`) is retained separately as a **private, archived** backup. See the [project status](docs/PROJECT_STATUS.md) and [data publishing policy](docs/DATA_POLICY.md). Raw CSVs, the Python virtual environment, PBIX, PDF exports, and machine-specific helper artifacts remain excluded from the repository.

---

## Author

**Kushank Kashyap** — Data Analyst · Business Analyst · BI Analyst

[Portfolio](https://kushankkashyap.github.io/) · [LinkedIn](https://www.linkedin.com/in/kushankkashyap/) · [GitHub](https://github.com/Kushankkashyap)
