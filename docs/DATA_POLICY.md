# Data and Repository Publishing Policy

## Dataset classification

This project uses generated synthetic US healthcare RCM data. The project methodology states that the patient, provider, payer, claim, denial, and financial records are simulated. Payers are suffixed with `(Simulated)`. The metrics are outputs of engineering assumptions, not industry benchmarks.

## Publish in the curated repository

- Python notebooks, reusable source modules, dataset generator, and validator.
- Python requirements file and reproducibility instructions.
- Snowflake and SQL Server scripts after checking for secrets and machine-specific values.
- ERD, data dictionary, KPI definitions, methodology, and walkthrough documentation.
- Validation summary, quality checks, reconciliation report, and selected analytical summaries.
- Power BI report documentation and rendered page previews (compressed JPG files).

## Keep local initially

- The 33-table CSV dataset (~394 MB); the deterministic generator can recreate it.
- The Python virtual environment (~614 MB).
- Power BI PBIX binary (~20.6 MB), until model metadata and connection settings have been reviewed.
- PDF exports (`*.pdf`), which are excluded by `.gitignore`.
- Temporary PDF exports and local backup files.
- Machine-specific helper scripts and internal file-inventory JSON.

## Never publish

- Snowflake passwords, private keys, access tokens, secrets, or personal account identifiers.
- Real patient data, PHI, or confidential payer/provider/business data.
- `.env` files containing secrets.
- Personal absolute paths, local environment configuration, temporary files, or unreviewed logs.

## Git history status

The active repository (`US-Healthcare-RCM-Analytics`) is a fresh **public** repository with a clean Git history, initialized from a curated and path-scrubbed source release using the owner's GitHub `noreply` email; no legacy repository commits or unreferenced pre-scrub objects are included. The legacy repository (`US-Healthcare-RCM-Analytics-Archive`) is retained separately as a **private, archived** backup because its rewritten history still had legacy pre-scrub SHAs resolvable via GitHub's API.

## Ongoing post-publication controls

The curated repository is now **public**. Continue enforcing these rules on every future update:

1. Maintain clean Git history and visibility settings (no legacy pre-scrub SHAs are part of this fresh repository).
2. Confirm that no source CSVs, PBIX connection metadata, PDF exports, PHI, credentials, or private account details are committed.
3. Re-run the generator/validator in a clean environment whenever data or transformation logic changes.
4. Monitor GitHub file sizes and repository footprint.
5. Keep all synthetic-data disclaimers and modeling limitations clearly visible.
6. Keep the legacy repository (`US-Healthcare-RCM-Analytics-Archive`) separately retained as a **private, archived** backup.
