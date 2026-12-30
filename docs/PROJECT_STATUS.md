# Project Status

Last reviewed: 30 December 2026

## Verified local deliverables

- 33 synthetic business CSV tables (14 dimensions, 1 bridge, 18 facts), plus a row-count manifest.
- 4,252,280 rows across the 33 business tables.
- Three executed Python notebooks with saved outputs.
- Python dataset generator, reusable RCM modules, and an independent CSV-based validator.
- Six Snowflake SQL scripts: setup, RAW DDL, load, staging views (`04_staging_views.sql`), analytics/KPIs (`05_analytics_and_kpis.sql`), and refinement validation (`06_refinement_validation.sql`).
- Four SQL Server scripts: DDL, bulk load, indexes, and sample queries.
- ERD, data dictionary, KPI definitions, methodology, and Python walkthrough.
- Validation evidence: all-table audit, data-quality report, reconciliation report, and summary.
- Power BI PBIX and final four-page PDF remain in the local project folder.

## Current implementation status

| Workstream | Status |
|---|---|
| Synthetic data model and generator | Complete locally; 33 business tables / 4,252,280 rows |
| Python dataset exploration | Complete; notebook executed |
| Python cleaning and validation | Complete; notebook executed |
| Python EDA and KPI analysis | Complete; notebook executed; 18/18 headline KPI matches recorded |
| Independent data-quality validator | Saved report records 372/372 checks passing |
| Financial reconciliation | Saved report records 53/53 tests passing |
| Snowflake RAW / STAGING / ANALYTICS | Six SQL scripts locally: `04_staging_views.sql` updated with `COPY GRANTS` + write-off columns, `05_analytics_and_kpis.sql` updated with Q5 (`LAG()`) & Q6 (payer share), and new `06_refinement_validation.sql` added *(local pending push; not yet on GitHub `main`)* |
| Snowflake objects imported to Power BI | Confirmed by the author and evidenced by PBIX model metadata |
| SQL Server database and CSV load | Runtime verified on SQL Server 2022: 33 tables, 80 foreign keys, 4,252,280 rows; 33/33 row counts match |
| SQL Server analytical queries | Q01–Q20 executed in batch; Q21 and Q22 separately executed; Q19–Q21 each returned zero mismatch rows |
| SQL Server indexes | Partial: 21/67 nonclustered indexes created; 46 pending due local memory pressure |
| Power BI report | Final 4-page PBIX/PDF frozen locally (`US_Healthcare_RCM_Analytics_Final.*`); 18 measures (`Total Write-offs` `$7.11M`, `% AR 120+` `76.0%`), fixed Page 3 Days-to-Pay subtitle, Page 2 maturing-cohort note & matrix (static PDF clipping accepted); versioned JPGs saved locally in `powerbi/screenshots/final_2026-12-30/` *(not yet pushed to GitHub)* |
| GitHub current tree (`main`, commit `e5f39f7`) | Previously published baseline (62 files, legacy screenshots, 5 Snowflake scripts) is live and public; **the latest refinement changes (revised SQL `04`/`05`, new `06_refinement_validation.sql`, 4 `final_2026-12-30/` screenshots, and updated docs) are LOCAL ONLY and pending approval/push** |
| Git history hygiene | Fresh repository with a clean Git history, initialized from a curated and path-scrubbed source release using the GitHub `noreply` email; no legacy repository commits are included, and the legacy repository (`US-Healthcare-RCM-Analytics-Archive`) is retained separately as a `PRIVATE`, `ARCHIVED` backup |
| Public release, portfolio and LinkedIn | **LIVE / PUBLISHED** (repository is `PUBLIC`; portfolio and profile README live) |

SQL Server runtime evidence: `05_Validation/SQL_SERVER_RUNTIME_VALIDATION.md`.

## Snowflake objects

Database: `US_HEALTHCARE_DW`

**Schemas:**
- `RAW` — 33 tables
- `STAGING` — `STG_CLAIMS`, `STG_DENIALS`, `STG_APPEALS`, `STG_AR_SNAPSHOTS`
- `ANALYTICS` — `VW_PAYER_PERFORMANCE`, `VW_DENIAL_SUMMARY`

## Power BI pages

1. Executive Overview
2. Denial Management
3. Collections & Payments
4. AR Aging Analysis

The Year slicer represents service year. The latest AR snapshot is a separate point-in-time measure through 31 March 2026 and is intentionally independent of the service-year filter.

## Validation figures

The saved independent validation report documents:
- 33/33 source-table row counts matched the manifest.
- 372/372 data-quality checks passed.
- 53/53 financial reconciliation checks passed.
- The Python EDA notebook reports 18/18 headline KPI matches.

These are recorded dataset-validation results; they do not mean every platform script has been rerun on every publication pass.

## Publication boundaries

The repository is curated rather than a full data dump. The approximately 394 MB source CSV collection, local virtual environment, PBIX binary, machine-specific Gemini helper and internal inventory JSON are excluded. The synthetic-data disclaimer and methodology remain part of the curated release.

## Remaining tasks

1. Finish the remaining 46 SQL Server nonclustered indexes when adequate memory is available; verify the live count reaches 67.
2. Reconfirm live Snowflake RAW, STAGING and ANALYTICS objects and KPI outputs (including the updated `STG_CLAIMS` write-off columns).
3. Sync the local project folder with the current GitHub `main` without overwriting ignored local data, PBIX/PDF or backups.
4. Optionally export verbatim DAX formulas for the remaining 11 legacy measures directly from Power BI Desktop (7 formulas are documented: 3 previously reviewed + 4 new refinement measures).
5. Push the approved local refinement bundle (revised SQL `04`/`05`, new `06_refinement_validation.sql`, `powerbi/screenshots/final_2026-12-30/*.jpg`, and updated docs) to GitHub `main` after owner approval.

The public repository release is complete; technical follow-ups above remain open until verified.