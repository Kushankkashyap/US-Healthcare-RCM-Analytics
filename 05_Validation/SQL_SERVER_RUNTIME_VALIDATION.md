# SQL Server Runtime Validation

**Execution date:** 29 December 2026  
**Engine:** SQL Server 2022 Developer Edition (16.0.1000.6), 64-bit  
**Connection:** Windows Authentication through `sqlcmd`  
**Database:** `RCM_Analytics`

## Executive result

| Component | Runtime result | Evidence |
|---|---|---|
| Source CSV staging | PASS | 34 files copied; 413,321,110 bytes at source and destination; SQL Server service can read staged CSVs |
| Database and tables | PASS | `RCM_Analytics` created; 33 tables present |
| Foreign keys | PASS | 80 foreign-key constraints present in `sys.foreign_keys` |
| CSV load | PASS | 33/33 business tables loaded; 4,252,280 total rows |
| Row-count reconciliation | PASS | All 33 table counts match the source manifest |
| Nonclustered indexes | PARTIAL | 21 of 67 generated indexes currently present; 46 remain |
| Analytical queries | PASS, with low-memory query tuning | Q01–Q20 completed in the final batch; Q21 and Q22 were separately executed successfully |
| Financial reconciliation queries | PASS | Q19, Q20 and Q21 each returned zero mismatch rows |

## Data access and staging

The SQL Server Database Engine service account was `NT SERVICE\MSSQLSERVER`. The original OneDrive source folder was not visible from the SQL Server service context, even though it was readable by the signed-in Windows user.

To avoid changing OneDrive permissions, the 34 CSV files (33 business tables plus `_row_counts.csv`) were copied to local staging folder `C:\RCM_Data`. The source and destination both contained 34 CSV files with an exact total size of 413,321,110 bytes. The SQL Server service account was granted Read/Execute on `C:\RCM_Data`; the signed-in Windows account retained Modify access. SQL Server `xp_fileexist` confirmed that `C:\RCM_Data\dim_patient.csv` was visible.

The original source CSV folder was not modified. The canonical `03_SQL_Server/load_data.sql` still contains a generic `@root` placeholder. Runtime loading used a temporary execution copy with `@root = N'C:\RCM_Data\'`; no personal machine path was written into the canonical loader.

## Runtime issue found and repaired

The first bulk-load attempt stopped at `dim_procedure.base_charge`. The CSV stores decimal tokens such as `145.00`, but the generated SQL Server DDL inferred `INT` because the numeric values were mathematically whole. The same issue existed in `fact_denials.days_to_resolution` and `fact_appeals.days_to_decision`.

The SQL Server script generator was corrected with explicit `DECIMAL(14,2)` overrides for:

- `dim_procedure.base_charge`
- `fact_denials.days_to_resolution`
- `fact_appeals.days_to_decision`

The original integer inference remains in place for other integer-like columns, preserving foreign-key datatype compatibility (for example, `previous_status_code` and `claim_status_code` remain `INT`). A second all-table scan found zero remaining integer-vs-decimal token mismatches. The generator was rerun and the corrected `create_tables.sql` executed successfully.

## Database and load evidence

- `create_tables.sql`: `sqlcmd` exit code 0.
- 33 user tables created.
- 80 foreign-key constraints verified in the live database.
- `load_data.sql`: `sqlcmd` exit code 0.
- 33/33 business tables loaded.
- Total rows verified from `sys.tables` / `sys.partitions`: **4,252,280**.
- Per-table row counts match the source manifest, including `fact_claim_status_history` (1,354,645 rows), `fact_payment_allocations` (456,332), and `fact_ar_snapshots` (321,238).

## Index status and resource limitation

The generated index script contains 67 idempotent `IF NOT EXISTS` index statements. They use `MAXDOP = 1` and `SORT_IN_TEMPDB = ON`, so the script can be safely rerun: already-created indexes are skipped.

Currently, **21 of 67** user nonclustered indexes are present. The remaining 46 are pending. Index creation repeatedly encountered `RESOURCE_SEMAPHORE` on this 8 GB machine while Windows had less than 1 GB free memory. This is a resource limitation, not a data-load or foreign-key failure. Index creation was stopped rather than left waiting indefinitely.

After closing memory-heavy applications and freeing RAM, rerun `03_SQL_Server/create_indexes.sql`. Do not rerun `create_tables.sql` or `load_data.sql` merely to finish indexing. The index script is idempotent and skips indexes that already exist.

## Analytical query execution

The sample-query file contains 22 query blocks. Q01–Q20 completed in the final batch run. Q21 and Q22 were then tested separately because the full batch reached a memory wait on Q21. Each query has runtime evidence; the complete 22-query script has not yet completed as one uninterrupted batch.

Low-memory query improvements applied to `03_SQL_Server/sample_queries.sql`:

- Q03 now excludes self-pay claims from payer-wise Net Collection Rate, aligning with Snowflake `VW_PAYER_PERFORMANCE`.
- Q07 ranks top denial reasons by denied dollars, aligning with the Python / Power BI dollar-based chart.
- Q13 uses a month-start date key with `DATEFROMPARTS` and `CROSS APPLY`, retaining the trailing-90-day Days in AR definition.
- Q14 uses a single-threaded, capped memory grant for the latest snapshot AR aging distribution.
- Q17 groups by a month-start `DATE` rather than `FORMAT()` month strings and retains the 3-month moving average.
- Q19 uses an indexed `OUTER APPLY` check per claim to compare claim totals with service-line totals.
- Q19–Q21 use low-memory execution hints where tested.

### Selected results

| Test | Result |
|---|---:|
| Q01 total billed | $81,300,483.01 |
| Q01 net collections | $28,832,824.21 |
| Q01 net collection rate | 75.14% |
| Q01 outstanding AR | $2,433,006.33 |
| Q08 preventable denial rate | 96.40% |
| Q11 clean claim rate | 73.71% |
| Q13 Days in AR — 31 Dec 2025 | 52.6 days |
| Q13 Days in AR — 31 Mar 2026 | 328.5 days |
| Q19 claim vs service-line reconciliation | 0 rows |
| Q20 remittance vs allocation reconciliation | 0 rows |
| Q21 independent AR ledger roll-forward | 0 rows |

Q13's 328.5-day March 2026 output is the documented synthetic run-out distortion, not a steady-state benchmark.

Q22 root-cause analysis returned four line groups: Missing Modifier + Dx-Procedure Mismatch (31 lines), Dx-Procedure Mismatch (2,852), Missing Modifier (2,463), and No injected defect (228,943).

## Final SQL Server status

**Database creation and data loading: VERIFIED COMPLETE.**  
**Analytical checks: individually executed; Q19–Q21 reconciliations returned zero rows.**  
**Indexes: PARTIAL (21/67); remaining work is a local RAM/resource constraint.**  
**One-pass sample-query script: not yet verified end-to-end; Q21 and Q22 were run separately.**

Do not describe all 67 indexes as complete until the live index count reaches 67. Do not rerun the destructive table-creation script on this loaded database; it drops and recreates project tables.