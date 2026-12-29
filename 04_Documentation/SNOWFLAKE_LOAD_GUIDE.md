# Snowflake Setup and Load Guide

## Environment

- Database: `US_HEALTHCARE_DW`
- Schemas: `RAW`, `STAGING`, `ANALYTICS`
- Warehouse expected by the scripts: `COMPUTE_WH`
- Named internal stage: `RCM_FILE_STAGE`
- CSV file format: `RCM_CSV_FORMAT`

The setup script creates the database, schemas, stage, and file format. It references an existing `COMPUTE_WH` warehouse and configures it as X-Small with auto-suspend/auto-resume settings. Confirm that the active Snowflake role has the required database, schema, stage, table, and warehouse privileges before running the scripts.

## Run order

Follow these six steps in order (five SQL scripts plus one CSV stage upload step):

1. `03_Snowflake_SQL/01_setup_environment.sql`
2. `03_Snowflake_SQL/02_raw_tables_ddl.sql`
3. Upload all 33 business CSV files (not the `_row_counts.csv` manifest) into the `RCM_FILE_STAGE` internal stage. Preserve the original filenames.
4. `03_Snowflake_SQL/03_load_raw_data.sql`
5. `03_Snowflake_SQL/04_staging_views.sql`
6. `03_Snowflake_SQL/05_analytics_and_kpis.sql`

Use the Snowsight stage file browser or an approved SnowSQL upload workflow to upload the CSVs. The `COPY INTO` statements expect each file directly under `@US_HEALTHCARE_DW.RAW.RCM_FILE_STAGE/` with its original filename.

## Objects created

- RAW: 33 tables.
- STAGING: `STG_CLAIMS`, `STG_DENIALS`, `STG_APPEALS`, `STG_AR_SNAPSHOTS`.
- ANALYTICS: `VW_PAYER_PERFORMANCE`, `VW_DENIAL_SUMMARY`, plus KPI and payer-ranking queries.

## Validation approach

After loading, compare RAW table counts with the local `05_Validation/all_33_tables_audit.csv` and `01_Source_Data/_row_counts.csv` manifest. The staging script runs a claim-level financial summary; the analytics script includes selected KPI reconciliation queries.

## Business rules to preserve

- `STG_CLAIMS` is one row per claim.
- Net Collections = insurance paid less insurance reversals, plus patient paid less refunds.
- Collectible Charges = billed charges less contractual and other adjustments.
- Net Collection Rate = Net Collections / Collectible Charges.
- `STG_DENIALS` retains denial sequence; use sequence 1 for initial-denial analysis.
- AR snapshots are semi-additive: evaluate one `SNAPSHOT_DATE` at a time.

## Execution status

The author has run the Snowflake scripts in the working environment and imported the Snowflake objects into Power BI. This documentation describes the local project implementation; users should run the scripts in their own Snowflake account and validate object counts and totals independently. No account identifiers, passwords, or credentials are part of this repository.