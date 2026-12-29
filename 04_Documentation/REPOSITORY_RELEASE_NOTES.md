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

## Before making the repository public

1. This is a fresh repository with a clean history (no legacy pre-scrub objects). The legacy repository (`US-Healthcare-RCM-Analytics-Archive`) is retained separately as a `PRIVATE`, `ARCHIVED` backup. Complete final review before changing visibility to public.
2. Review the full reachable history for secrets, PHI, credentials, account IDs, or connection strings.
3. Run the published generator and validator from a clean environment if full reproducibility is required.
4. Keep only the reviewed JPG page previews in Git; the PBIX and full PDF remain local.
5. Update the README with the final public demo links and portfolio URL.
