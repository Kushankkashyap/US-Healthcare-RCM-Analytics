# SQL Server / SSMS Implementation Guide

## Current runtime status

The SQL Server implementation has now been executed on SQL Server 2022 Developer Edition (16.0.1000.6) using Windows Authentication:

- `RCM_Analytics` created successfully.
- 33 tables and 80 foreign-key constraints verified.
- All 33 business CSV tables loaded successfully: **4,252,280 rows** total; each table count matches the source manifest.
- Q01–Q20 produced outputs in the final batch run; Q21 and Q22 were successfully tested separately. Q19, Q20 and Q21 each returned zero reconciliation mismatches.
- **21 of 67** generated nonclustered indexes currently exist. The remaining 46 are pending because index builds encountered memory-grant waits on an 8 GB machine.

See [`SQL_SERVER_RUNTIME_VALIDATION.md`](../05_Validation/SQL_SERVER_RUNTIME_VALIDATION.md) for the execution evidence, datatype correction and resource notes.

## Run order

1. Open `03_SQL_Server/create_tables.sql` in SSMS and create the `RCM_Analytics` database objects. **Warning:** this script drops/recreates project tables; do not rerun it on a database containing data you need to preserve.
2. Stage the source CSV files in a folder readable by the SQL Server Database Engine service account.
3. Open `03_SQL_Server/load_data.sql` and update the generic `@root` variable to the staged CSV folder, including its trailing backslash.
4. Run `load_data.sql` and confirm that all 33 table counts match the 4,252,280-row manifest total.
5. Run `create_indexes.sql`. It is idempotent and skips indexes that already exist. On machines with limited free RAM, close memory-heavy applications before building the remaining indexes.
6. Run `sample_queries.sql` and review KPI and reconciliation outputs. Q19–Q21 should return zero rows.

## Example path configuration

The script includes a generic placeholder:

```sql
DECLARE @root NVARCHAR(400) =
    N'C:\PATH\TO\US_Healthcare_RCM_Analytics\01_Source_Data\';
```

Replace it with the folder path visible to the SQL Server service account. A path visible to your signed-in Windows account is not automatically visible to the Database Engine service. Do not commit a personal machine path to GitHub.

## Compatibility and troubleshooting

- The bulk-load script uses `BULK INSERT ... FORMAT = 'CSV'`, which requires SQL Server 2017 or later.
- Grant Read/Execute to the Database Engine service account on the staged CSV folder.
- The generated SQL Server DDL profiles data types from the source CSVs. Decimal tokens such as `145.00` must use a DECIMAL target even if the value is mathematically whole; the generator now explicitly preserves decimal scale for `base_charge`, `days_to_resolution` and `days_to_decision`.
- Load parent/reference tables before dependent facts; the supplied loader follows the generated dependency order.
- `load_data.sql` does not use a transaction/error-file recovery wrapper. If loading fails partway through, inspect the first failed table. Do not blindly rerun it into populated tables; recreate the empty schema only when a reset is intended.
- Index builds can require additional memory. The script uses `MAXDOP = 1`, `SORT_IN_TEMPDB = ON` and `IF NOT EXISTS` guards. If `RESOURCE_SEMAPHORE` occurs, free memory and rerun the idempotent index script; do not reload the CSVs.

## Dataset and grain notes

The schema models dimensions, a procedure-diagnosis bridge, and facts at different grains. Avoid joining multiple one-to-many fact tables without pre-aggregation; otherwise claim, payment, denial or service-line amounts may be multiplied.