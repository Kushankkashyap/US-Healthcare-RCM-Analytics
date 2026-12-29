# Repository Release Notes

## Curated source release

The public-facing repository should contain code, notebooks, SQL scripts, documentation, and validation evidence. The full generated CSV collection (~394 MB), the local virtual environment (~614 MB), the PBIX, machine-specific helper scripts, and internal inventory artifacts are excluded.

## Included

- Three executed Python notebooks and their source outputs.
- Reusable dataset-generation and validation modules.
- Snowflake setup, RAW DDL, load, staging, and analytics scripts.
- SQL Server DDL, bulk-load, indexes, and sample queries.
- ERD, data dictionary, KPI definitions, methodology, and Python walkthrough.
- Validation summary, table audit, data-quality report, reconciliation report, and selected EDA summaries.

## Excluded

- `01_Source_Data/`: full source CSV files (regenerate locally with the included deterministic generator).
- `.venv/`: local Python virtual environment.
- `PowerBI Dashboard/*.pbix`: binary report/model with connection metadata.
- `PowerBI Dashboard/*.pdf`: full PDF export kept local; page-wise previews are published as compressed JPG images.
- `02_Python/build_gemini_context_report.py`: helper with a hard-coded local Windows path.
- `05_Validation/gemini_file_inventory.json`: machine-specific inventory artifact.
- `backup files/`: old notebook backup.

## Post-publication status and ongoing checks

1. Publication is **complete** — this is a fresh, public repository with a clean Git history (no legacy pre-scrub objects). The legacy repository (`US-Healthcare-RCM-Analytics-Archive`) is retained separately as a `PRIVATE`, `ARCHIVED` backup.
2. Continue reviewing any future commits for secrets, PHI, credentials, account IDs, or connection strings.
3. Run the published generator and validator from a clean environment whenever data or transformation logic changes.
4. Keep only the reviewed JPG page previews in Git; the PBIX and full PDF remain local.
5. Update the README with final portfolio URL and live demo links as needed.
