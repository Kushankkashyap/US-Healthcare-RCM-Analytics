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

The main branch history has been rewritten, and a scan of all reachable commits now returns zero matches for the old local Windows project path and the Notebook 01 interpreter path. However, GitHub's API still resolves the old unreferenced notebook-add commit SHAs. These old commits are no longer on any branch or tag, but the repository must remain private until GitHub purges those unreferenced objects or GitHub Support confirms removal. This is local machine information, not a credential or PHI.

## Before making the repository public

1. Confirm GitHub no longer serves the old unreferenced pre-scrub commit SHAs. GitHub's published policy says Support does not remove non-sensitive data, so a Support request may not be eligible for this local-path exposure; use the support portal to ask for a review rather than assuming it will be purged.
2. Confirm that no source CSVs, PBIX connection metadata, PHI, credentials, or private account details are present.
3. Re-run the generator/validator in a clean environment if full reproducibility is required.
4. Check GitHub file sizes and repository footprint.
5. Confirm all synthetic-data disclaimers and modeling limitations remain visible.
6. Obtain the owner's approval before changing repository visibility.
