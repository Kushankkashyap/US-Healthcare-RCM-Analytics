"""
build_documentation.py - writes 04_Documentation/*.md and README.md.
The data dictionary, ERD and row counts are generated from schema_metadata.py and the actual CSV files;
methodology and KPI text are authored here. Usage: python build_documentation.py
"""
import os
import sys
import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import schema_metadata as SM
import build_sql_server_scripts as SQLB

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..'))
SRC = os.path.join(ROOT, '01_Source_Data')
DOC = os.path.join(ROOT, '04_Documentation')
os.makedirs(DOC, exist_ok=True)

frames = {n: pd.read_csv(os.path.join(SRC, n + '.csv'), low_memory=False, keep_default_na=False, na_values=['']) for n in SM.T}
counts = {n: len(d) for n, d in frames.items()}
dq = pd.read_csv(os.path.join(ROOT, '05_Validation', 'data_quality_report.csv'))
rc = pd.read_csv(os.path.join(ROOT, '05_Validation', 'reconciliation_report.csv'))
claims = frames['fact_claims']
adj = claims[claims.payer_adjudicated_flag == 1]
den = frames['fact_denials']; ap = frames['fact_appeals']
decided = ap[ap.appeal_status.isin(['Overturned', 'Upheld'])]
# ---------------------------------------------------------------------------------------------- data dictionary
children = {n: [] for n in SM.T}
for n, m in SM.T.items():
    for col, parent, pcol in m['fks']:
        children[parent].append((n, col))
miss = []
L = ['# Data Dictionary\n', 'All records are **synthetic**. Types shown are the SQL Server types used in `03_SQL_Server/create_tables.sql` (profiled from the data). '
     'Sign conventions are defined in `methodology.md` section 6. `PK` = primary key, `FK` = foreign key.\n',
     '## Table index\n', '| Table | Layer | Rows | Grain |', '|---|---|---:|---|']
for n, m in SM.T.items():
    L.append(f'| [{n}](#{n}) | {m["layer"]} | {counts[n]:,} | {m["grain"]} |')
L.append('')
for n, m in SM.T.items():
    df = frames[n]
    keys = set(m['pk']) | {c for c, _, _ in m['fks']}
    L.append(f'## {n}\n')
    L.append(f'- **Business purpose:** {m["purpose"]}')
    L.append(f'- **Grain:** {m["grain"]}')
    L.append(f'- **Primary key:** `{", ".join(m["pk"])}`')
    if m['fks']:
        L.append('- **Foreign keys:** ' + '; '.join(f'`{c}` -> `{p}.{pc}`' for c, p, pc in m['fks']))
    else:
        L.append('- **Foreign keys:** none')
    if children[n]:
        L.append('- **Referenced by (relationships):** ' + '; '.join(f'`{cn}.{cc}` (one-to-many)' for cn, cc in children[n]))
    L.append(f'- **Rows:** {counts[n]:,}\n')
    L.append('| Column | SQL type | Null | Key | Definition |')
    L.append('|---|---|---|---|---|')
    for c in df.columns:
        d = SM.coldef(n, c)
        if not d:
            miss.append((n, c)); d = 'TODO'
        typ = SQLB.profile_column(df, c, c in keys)
        key = 'PK' if c in m['pk'] else ('FK' if c in {x for x, _, _ in m['fks']} else '')
        L.append(f'| `{c}` | {typ} | {"Y" if c in m["nullable"] and c not in m["pk"] else "N"} | {key} | {d} |')
    L.append('')
if miss:
    raise SystemExit(f'missing column definitions: {miss}')
open(os.path.join(DOC, 'data_dictionary.md'), 'w').write('\n'.join(L))

# ---------------------------------------------------------------------------------------------- ERD
E = ['# Entity Relationship Diagram and Relationship Documentation\n',
     'The model is a **star / constellation schema**: conformed dimensions (patient, provider, payer, plan, facility, specialty, procedure, diagnosis, date, status, staff) '
     'surround fact tables that are linked through `claim_id` (claim grain) and `service_line_id` (service-line grain). '
     'Every relationship below is a physical foreign key in `03_SQL_Server/create_tables.sql` and is validated by `05_Validation`.\n',
     '## 1. Core RCM lifecycle (Mermaid)\n', '```mermaid', 'erDiagram']
core = [('dim_patient', 'fact_encounters', 'patient_id'), ('dim_patient_coverage', 'fact_encounters', 'coverage_id'), ('dim_provider', 'fact_encounters', 'provider_id'),
        ('fact_encounters', 'fact_eligibility_checks', 'encounter_id'), ('fact_encounters', 'fact_claims', 'encounter_id'), ('dim_payer', 'fact_claims', 'payer_id'),
        ('fact_claims', 'fact_claim_service_lines', 'claim_id'), ('fact_claims', 'fact_claim_status_history', 'claim_id'), ('fact_claims', 'fact_clearinghouse_events', 'claim_id'),
        ('fact_remittance_batches', 'fact_remittances', 'batch_id'), ('fact_claims', 'fact_remittances', 'claim_id'), ('fact_claim_service_lines', 'fact_denials', 'service_line_id'),
        ('fact_remittances', 'fact_denials', 'remittance_id'), ('fact_denials', 'fact_appeals', 'denial_id'), ('fact_remittances', 'fact_payment_allocations', 'remittance_id'),
        ('fact_claim_service_lines', 'fact_payment_allocations', 'service_line_id'), ('fact_patient_payments', 'fact_payment_allocations', 'patient_payment_id'),
        ('fact_claim_service_lines', 'fact_adjustments', 'service_line_id'), ('fact_denials', 'fact_adjustments', 'denial_id'),
        ('fact_claim_service_lines', 'fact_patient_responsibility', 'service_line_id'), ('fact_patient_payments', 'fact_unapplied_cash', 'patient_payment_id'),
        ('fact_claims', 'fact_ar_snapshots', 'claim_id'), ('fact_claims', 'fact_work_queue', 'claim_id'), ('fact_claims', 'fact_prior_authorizations', 'claim_id'),
        ('dim_procedure', 'fact_claim_service_lines', 'procedure_code'), ('dim_denial_code', 'fact_denials', 'denial_code')]
for p, c, col in core:
    E.append(f'    {p} ||--o{{ {c} : "{col}"')
for n in sorted({x for t in core for x in t[:2]}):
    m = SM.T[n]
    fk = {c for c, _, _ in m['fks']}
    E.append(f'    {n} {{')
    for c in m['pk']:
        E.append(f'        string {c} PK')
    for c in sorted(fk - set(m['pk']))[:4]:
        E.append(f'        string {c} FK')
    E.append('    }')
E += ['```\n', '## 2. Dimension relationships (Mermaid)\n', '```mermaid', 'erDiagram']
dimrel = [('dim_specialty', 'dim_provider', 'specialty_id'), ('dim_facility', 'dim_provider', 'facility_id'), ('dim_payer', 'dim_insurance_plan', 'payer_id'),
          ('dim_insurance_plan', 'dim_patient_coverage', 'plan_id'), ('dim_patient', 'dim_patient_coverage', 'patient_id'), ('dim_specialty', 'dim_procedure', 'primary_specialty_id'),
          ('dim_procedure', 'bridge_procedure_diagnosis', 'procedure_code'), ('dim_diagnosis', 'bridge_procedure_diagnosis', 'diagnosis_code'),
          ('dim_claim_status', 'fact_claim_status_history', 'claim_status_code'), ('dim_staff', 'fact_work_queue', 'assigned_staff_id'), ('dim_staff', 'fact_appeals', 'assigned_staff_id')]
for p, c, col in dimrel:
    E.append(f'    {p} ||--o{{ {c} : "{col}"')
E += ['```\n', '## 3. Complete foreign-key list and cardinality\n', '| Child table | Child column | Parent table | Parent column | Cardinality | Nullable FK |', '|---|---|---|---|---|---|']
for n, m in SM.T.items():
    for col, parent, pcol in m['fks']:
        E.append(f'| {n} | {col} | {parent} | {pcol} | many-to-one (parent 1 : child 0..n) | {"Y" if col in m["nullable"] else "N"} |')
E += ['',
      '## 4. Key relationship rules\n',
      '- **One claim -> many service lines, status events, clearinghouse events, remittances, denials (via lines), appeals (via denials), allocations, adjustments, work items.** Each is a separate fact table at its own grain; no many-to-many relationship is physically modelled.',
      '- **One remittance batch -> many remittances (claims).** `fact_remittance_batches` is the payer payment / EFT header; `fact_remittances` is the claim-level ERA record. A remittance belongs to exactly one claim and one batch, so the many-to-many "remittance <-> claims" is resolved without a bridge.',
      '- **One payment -> many service lines.** `fact_payment_allocations` is the bridge between remittances / patient payments and service lines (one row per source per line, signed).',
      '- **Procedure <-> diagnosis** is the only many-to-many in the model and is resolved by `bridge_procedure_diagnosis` (used for validation of reasonable code pairs).',
      '- **Patient responsibility** moves between insurance AR and patient AR only through `fact_patient_responsibility` (explicit transfers, never payments).',
      '- **Denials re-denied after a corrected claim** link to the earlier denial through `parent_denial_id` (self-reference, `denial_sequence` = 2).',
      '- A claim has exactly one coverage in force on the service date (`fact_claims.coverage_id` -> `dim_patient_coverage`), whose payer must equal `fact_claims.payer_id` (validated).',
      '',
      '## 5. Power BI modelling guidance\n',
      '- Relate every fact to its dimensions with single-direction, one-to-many relationships (dimension filters fact).',
      '- Relate facts to each other through `fact_claims` (claim_id) or `fact_claim_service_lines` (service_line_id) as conformed hubs; avoid direct fact-to-fact relationships in the same filter path.',
      '- Create `dim_date` relationships as role-playing: `fact_claims[service_date]`, `fact_ar_snapshots[snapshot_date]`, `fact_denials[denial_date]`, `fact_remittances[remit_date]`, with the others inactive and activated through `USERELATIONSHIP` in DAX.',
      '- Snapshot measures (`fact_ar_snapshots`) must be evaluated on a single `snapshot_date` (semi-additive: use `LASTDATE` / the latest snapshot in context).',
      '- Signed tables (`fact_payment_allocations.allocated_amount`, `fact_patient_responsibility.pr_amount`, `fact_remittances.payment_amount`) can be summed directly for net amounts.']
open(os.path.join(DOC, 'ERD.md'), 'w').write('\n'.join(E))

# ---------------------------------------------------------------------------------------------- KPI definitions
K = r'''# KPI Definitions

Every KPI lists numerator, denominator and **calculation grain**. SQL references (Q##) point to `03_SQL_Server/sample_queries.sql`. Values quoted are from this generated dataset and reflect **synthetic assumptions**, not industry statistics.
"Payer-adjudicated claim" = `fact_claims.payer_adjudicated_flag = 1` (non-self-pay claim with at least one remittance by the 2026-03-31 cut-off).

## Revenue

| KPI | Numerator | Denominator | Grain / source | SQL |
|---|---|---|---|---|
| Total Billed Charges | SUM(`billed_amount`) | - | claim (`fact_claims`); equals SUM of service lines | Q01 |
| Total Allowed Amount | SUM(`allowed_amount`) (payer-established allowed on paid lines; 0 for denied-unrecovered / unadjudicated lines) | - | claim | Q01 |
| Total Payments (gross) | SUM(`insurance_paid_amount` + `patient_paid_amount`) | - | claim; equals positive rows of `fact_payment_allocations` | Q01 |
| Net Collections | SUM(`insurance_paid_amount` - `insurance_reversal_amount` + `patient_paid_amount` - `refund_amount`) | - | claim; equals SUM(`allocated_amount`) of `fact_payment_allocations` | Q01 |
| Collection Rate (Net Collection Rate) | Net Collections | SUM(`billed_amount` - `contractual_adjustment` - `other_adjustment`) = collectible charges | claim; includes open AR in the denominator, so it is a "to-date" rate. For a mature cohort filter `claim_closed_date IS NOT NULL` or older service months | Q01, Q03, Q17 |
| Outstanding AR | SUM(`outstanding_ar`) = insurance AR + patient AR at cut-off (negative = credit balance awaiting refund) | - | claim (cut-off) or `fact_ar_snapshots` (any month-end) | Q01, Q14 |
| Patient Responsibility | SUM(`patient_responsibility_amount`) = net insurance-to-patient AR transfers (self-pay: allowed amount) | - | claim / `fact_patient_responsibility` (transfers) | Q01 |
| Revenue Leakage | SUM(`fact_denials.expected_allowed_amount` WHERE `resolution_status` = 'Written Off') + SUM(patient bad-debt and small-balance write-offs) | - | denial line + adjustment | Q02 |

## Denials

| KPI | Numerator | Denominator | Grain / source | SQL |
|---|---|---|---|---|
| Initial Denial Rate | claims with `initial_denial_flag` = 1 (any line denied at first adjudication) | payer-adjudicated claims | claim | Q04, Q05 |
| Final Denial Rate | claims with `final_denial_flag` = 1 (any line ended as a denial write-off) | payer-adjudicated claims | claim | Q04, Q05 |
| Denial Amount | SUM(`denied_amount`) of `fact_denials` WHERE `denial_sequence` = 1 (billed charges of initially denied lines; informational, never added to billed) | - | denial line | Q07, Q08 |
| Denial Rate by Payer | as Initial Denial Rate, grouped by `payer_id` | adjudicated claims of the payer | claim | Q05 |
| Denial Rate by Specialty | as Initial Denial Rate, grouped by `specialty_id` | adjudicated claims of the specialty | claim | Q06 |
| Top Denial Reasons | COUNT and SUM(`denied_amount`) by `denial_code` / `root_cause` (rank by count or dollars) | total denials | denial line (`denial_sequence` = 1) | Q07 |
| Preventable Denial Rate | denials with `preventable_flag` = 1 | all denials (`denial_sequence` = 1) | denial line | Q08 |
| Appeal Success Rate | appeals with `appeal_status` = 'Overturned' | appeals with a decision (Overturned + Upheld); pending excluded | appeal (level 1 and 2 counted separately) | Q09 |
| Denial Recovery Rate | SUM(`recovery_amount`) = insurance payments received after the denial | SUM(`expected_insurance_payment`) of the denied lines | denial line (`denial_sequence` = 1) | Q10 |

## Operations

| KPI | Numerator | Denominator | Grain / source | SQL |
|---|---|---|---|---|
| Clean Claim Rate | payer-adjudicated claims with `clean_claim_flag` = 1 (no scrubber failure, no clearinghouse rejection, no initial denial) | payer-adjudicated claims | claim | Q11 |
| First Pass Acceptance Rate | claims with `first_pass_accepted_flag` = 1 (accepted by clearinghouse on first submission) | submitted non-self-pay claims (`first_submission_date` not null) | claim | Q11 |
| Claim Rejection Rate | claims with `clearinghouse_rejected_flag` = 1 | submitted non-self-pay claims | claim | Q11 |
| Average Days to Submit | AVG(`days_to_submit`) = first clearinghouse submission - service date | non-null | claim | Q12 |
| Average Days to Adjudicate | AVG(`days_to_adjudicate`) = adjudication date - payer submission date | non-null | claim | Q12 |
| Average Days to Pay | AVG(`days_to_pay`) = first insurance payment posting - first submission | non-null | claim | Q12 |
| Days in AR | Ending total AR on the snapshot date | average daily billed charges over the trailing 90 days (billed charges by `claim_created_date` / 90) | month-end snapshot | Q13 |
| Claims Pending | COUNT(claims) with `is_self_pay_flag` = 0 and `payer_adjudicated_flag` = 0 at cut-off | - | claim | Q15 |
| Work Queue Backlog | COUNT(work items) with `backlog_flag` = 1 (not completed at cut-off), by queue and age | - | work item | Q15 |

## Notes

- **AR aging** buckets: 0-30, 31-60, 61-90, 91-120, 120+ days; age = snapshot date - `claim_created_date` (charge posting date). Snapshots are month-end and contain only claims with positive AR.
- **Per-line variants**: every claim-grain rate can be computed at service-line grain from `fact_claim_service_lines.initial_denial_flag`; line-level and claim-level rates differ because one denied line flags the claim.
- Always filter denominators explicitly; mixing self-pay claims into payer KPIs is the most common error (self-pay claims never reach a clearinghouse or payer).
'''
open(os.path.join(DOC, 'KPI_definitions.md'), 'w').write(K)

# ---------------------------------------------------------------------------------------------- methodology
tot = lambda c: claims[c].sum()
M = f'''# Methodology, Assumptions and Disclosures

**All data are synthetic.** Payer organizations are labelled "(Simulated)" and are not real payer transactions. Payer behaviour parameters, denial probabilities and appeal probabilities are **engineering assumptions**, not industry statistics. CPT(R) is a registered trademark of the American Medical Association; descriptors are abbreviated and used only to label synthetic records. NPIs are Luhn-valid synthetic numbers, not real provider identifiers.

## 1. Reproducibility and run instructions

- Python 3.12, pandas 3.x, numpy 2.x; no paid services. Seed = `rcm_ref.SEED` (20260101); every random draw comes from one `numpy.random.default_rng(SEED)` stream, so re-running produces identical files.
- `python 02_Python/generate_rcm_dataset.py` (about one minute, < 3 GB RAM) -> `python 02_Python/validate_rcm_dataset.py` -> `python 02_Python/build_sql_server_scripts.py` -> `python 02_Python/build_documentation.py`.
- Generation is fully vectorized (numpy / pandas); the only Python loops are over specialty-category groups (~100 iterations) and a few thousand injected-defect rows. Large tables are built once in memory and written as CSV; no chunking was necessary.

## 2. Volume (verified, see `05_Validation/validation_summary.md`)

| Entity | Mandatory minimum | Actual |
|---|---:|---:|
| Patients | 25,000 | {counts['dim_patient']:,} |
| Encounters | 120,000 | {counts['fact_encounters']:,} |
| Claims (unique `claim_id`) | 100,000 | {counts['fact_claims']:,} |
| Claim service lines | 200,000 | {counts['fact_claim_service_lines']:,} |
| Providers | 500 | {counts['dim_provider']:,} |
| Facilities | 100 | {counts['dim_facility']:,} |
| Payers | 10-15 | {counts['dim_payer']:,} (11 payers + Self-Pay) |
| Eligibility checks | 120,000 | {counts['fact_eligibility_checks']:,} |
| Claim status history | 250,000 | {counts['fact_claim_status_history']:,} |
| Clearinghouse events | 100,000 | {counts['fact_clearinghouse_events']:,} |
| Denial records | 20,000 | {counts['fact_denials']:,} |
| Remittance records (claim-level ERA) | 75,000 | {counts['fact_remittances']:,} |
| Payment allocations | 150,000 | {counts['fact_payment_allocations']:,} |
| Adjustment records | 50,000 | {counts['fact_adjustments']:,} |
| Appeals | 10,000 | {counts['fact_appeals']:,} |
| AR snapshots | 300,000 | {counts['fact_ar_snapshots']:,} |
| Work queue activities | 50,000 | {counts['fact_work_queue']:,} |

Claims are never counted from other tables: `fact_claims.csv` holds one row per completed encounter.

## 3. Population and clinical content

- 26,000 adult patients (18-94) with a payer mix of Medicare 22%, Medicaid 17%, Commercial 54%, Self-Pay 7% at registration; ~8% of non-Medicare patients change coverage once (`dim_patient_coverage`, two periods).
- 10 specialties (Primary Care, Cardiology, Orthopedics, Radiology, Laboratory, Emergency Medicine, Physical Therapy, Dermatology, Gastroenterology, Behavioral Health), 520 providers, 100 facilities (Hospital Outpatient, Clinic, Imaging Center, Reference Laboratory, PT Center). Providers only practise at facility types compatible with their specialty.
- 86 CPT codes and 100 ICD-10-CM codes. **Reasonable procedure-diagnosis combinations** are enforced by clinical categories: an encounter draws a clinical category (e.g. `KNEE_OA`), its diagnoses come from that category, and procedures are selected only from those valid for it (`bridge_procedure_diagnosis`, 1,056 pairs). Service lines point to a claim diagnosis through `diagnosis_pointer`; validation confirms every pointed pair is in the bridge.
- Service types: office visits, specialist consultations, diagnostic tests, imaging, laboratory tests, emergency services, surgical procedures, physical therapy. Lines per claim 1-5 (mean {len(frames['fact_claim_service_lines']) / len(claims):.2f}).
- Charges = procedure base charge x facility chargemaster multiplier x small noise x units.
- Encounter status: Completed ~91%, Cancelled ~4%, No-Show ~5% (emergency encounters always complete). Only completed encounters produce a claim (one claim per encounter; secondary insurance / coordination of benefits is not modelled).

### Injected, labelled defects (ground truth for denial prediction)
Two coding defects are injected and recorded in `fact_claim_service_lines.synthetic_defect_label` (not available in real data): **Missing Modifier** (5% of lines that require GP / 26 / 25 / RT-LT) and **Dx-Procedure Mismatch** (1.2% of lines, at most one per claim, pointing to an unrelated diagnosis). They drive CO-4 and CO-11 denials with payer-dependent detection probability.

## 4. RCM lifecycle mapping (23 stages)

| # | Stage | Where it lives |
|---|---|---|
| 1 | Patient registration | `dim_patient.registration_date` (before first eligibility check / encounter) |
| 2 | Insurance information capture | `dim_patient_coverage` |
| 3 | Eligibility verification | `fact_eligibility_checks` (failed first checks are re-run; ~1% remain unverified and later deny with CO-27) |
| 4 | Encounter creation | `fact_encounters` |
| 5 | Medical service / procedure | `fact_claim_service_lines` (CPT + ICD-10 pointer), `fact_prior_authorizations` |
| 6 | Claim generation | `fact_claims.claim_created_date`, status `Created` |
| 7 | Claim scrubbing | status `Scrub Failed` / `Scrub Passed`, work queue "Claim Edits / Scrubbing" |
| 8 | Clearinghouse submission | `fact_clearinghouse_events` (`Claim Submitted`) |
| 9 | Clearinghouse acceptance / rejection | events `Claim Rejected` -> `Claim Resubmitted` -> `Claim Accepted by Clearinghouse` (up to 2 rejections) |
| 10 | Payer submission | event `Claim Forwarded to Payer`, status `Submitted to Payer` |
| 11 | Payer adjudication | status `Adjudicated - Paid / Partially Paid / Denied` |
| 12 | Claim acceptance / denial | `fact_denials` (line level), remittance `claim_status_code` |
| 13 | ERA / EOB generation | `fact_remittance_batches` (EFT header) -> `fact_remittances` (claim-level ERA) |
| 14 | Payment posting | `fact_payment_allocations` (signed, per service line) |
| 15 | Adjustment posting | `fact_adjustments` (contractual, sequestration, self-pay discount, write-offs) |
| 16 | Patient responsibility | `fact_patient_responsibility` (transfers), `fact_patient_payments`, `fact_unapplied_cash` |
| 17 | Denial management | `fact_denials.resolution_status`, work queues "Denial Management" |
| 18 | Appeal submission | `fact_appeals` (`appeal_submitted_date`) |
| 19 | Appeal review | `appeal_status` = `Pending Review` until decided |
| 20 | Appeal decision | `appeal_decision_date`, `Overturned` / `Upheld` |
| 21 | Additional payment / recovery | remittance types "Corrected Claim Adjudication", "Appeal Level 1/2 Payment", denial `recovery_amount` |
| 22 | AR follow-up | `fact_work_queue` (AR Follow-up), `fact_ar_snapshots.follow_up_status` |
| 23 | Claim closure | `claim_closed_date`, status `Closed` (only when total AR = 0) |

### Claim status graph
Pre-adjudication chain is strict: `Created` -> (`Scrub Failed` ->) `Scrub Passed` -> `Submitted to Clearinghouse` -> (`Clearinghouse Rejected` -> `Resubmitted to Clearinghouse`)* -> `Clearinghouse Accepted` -> `Submitted to Payer` -> `Adjudicated - Paid | Partially Paid | Denied` -> `ERA Posted`. After the first ERA, post-adjudication states (denial management, corrected claim, appeal submitted / overturned / upheld, payment reversed, corrected payment, patient billed / paid / refunded, write-offs) may interleave but never revert to pre-adjudication states; `Closed` is terminal and occurs only when outstanding AR is zero. Self-pay claims follow `Created` -> `Patient Billed` -> payments / write-off -> `Closed`. The graph is verified by `validate_rcm_dataset.py`.

## 5. Payer assumptions (`dim_payer`, synthetic)

Each payer has documented assumptions for: allowed-to-billed ratio (Medicare 0.36-0.38, Medicaid 0.27-0.29, Commercial 0.47-0.56), denial-risk factor (0.75-1.35, multiplies rule-based denial probabilities), mean adjudication days (13-27), payment lag, timely filing limit (90-365 days), prior-authorization policy rate (0-1.0), appeal success probability (0.30-0.45), appeal filing window (60-180 days), mean appeal decision days (30-60), clearinghouse rejection rate (3.5-7%), payment behaviour (Prompt / Standard / Slow), physical therapy visit limit, sequestration (Medicare) and patient full-pay probability. These are **not** industry statistics.

## 6. Financial model and sign conventions

All amounts are computed in integer cents and exported as USD with two decimals, so reconciliation is exact (difference = 0.00).

**Per service line (grain of all postings).**

- `billed` B. `allowed` A = B x payer ratio x service factor x lognormal noise (capped at B). `contractual` C = B - A.
- Cost sharing from the plan: first visit line = copay (PCP / specialist / ER) when the plan has one, otherwise coinsurance x A; other lines = coinsurance x A (deductible effects are folded into the HDHP coinsurance rate; no accumulators). Patient responsibility P <= A.
- Medicare payers: sequestration O = 2% x (A - P). Insurance payment I = A - P - O. So **B = C + I + P + O** for a paid line.
- Denied lines: no payment, **no adjustment is posted** and the denied billed amount stays in insurance AR until it is recovered or written off. `denied_amount` is informational and is never added to `billed_amount`.

**Sign conventions.** `fact_adjustments.adjustment_amount` is always positive and reduces AR. `fact_payment_allocations.allocated_amount` and `fact_remittances.payment_amount` are signed: payments positive, reversals / refunds negative. `fact_patient_responsibility.pr_amount` is signed (negative = reversal of a transfer). `fact_claims` / `fact_claim_service_lines` store magnitudes (`insurance_reversal_amount`, `refund_amount` positive). Negative `outstanding_patient_ar` means a credit balance awaiting refund.

**Identity (verified for every line and claim, and rebuilt independently from transactions).**
`billed = contractual + other adjustment + denial write-off + patient write-off + (insurance paid - insurance reversed) + (patient paid - refunded) + outstanding AR`,
and `outstanding AR = outstanding insurance AR + outstanding patient AR`.

**Transfers are not payments.** Moving P from insurance AR to patient AR is a row in `fact_patient_responsibility`; it never appears in `fact_payment_allocations`.

**Recoveries.** After a corrected claim or appeal overturn the line is adjudicated normally at that date: contractual adjustment, other adjustment, insurance payment **and patient responsibility are all recalculated and posted together** in the same remittance (no paid-amount update without a patient responsibility transfer).

**Explicit reversals and corrections.**
- *Payment reversal (recoupment)*: ~1.4% of fully paid claims; a negative remittance and negative allocations restore insurance AR, followed (10-45 days later) by a "Corrected Payment (Reprocessed)" remittance. Reversals whose re-payment falls after the cut-off remain in AR (explained exception).
- *Patient responsibility recalculation*: ~1.4% of full-pay claims; after the patient paid in full the payer reprocesses, pays an additional amount, reverses part of the patient transfer (negative `pr_amount`), the patient credit balance is refunded (negative patient payment / allocation, `Patient Refund Issued`).
- *Point-of-service copays* (70% of claims with a visit copay) are received on the service date, held in `fact_unapplied_cash` and applied to patient responsibility only after adjudication. This is the **documented exception** to "no payment before adjudication"; claims still awaiting adjudication at cut-off keep the cash as Unapplied.

## 7. Denials, appeals and resolution

Denial codes (CARC / RARC style, `dim_denial_code`): CO-4, CO-11, CO-16, CO-27, CO-29, CO-50, CO-97, CO-119, CO-197. CO-18 (duplicate claim) is in the dictionary but **not generated** (it would require duplicate claims, which the dataset deliberately excludes). Codes are rule-driven, not random:

| Code | Rule (probability x payer denial factor where stated) |
|---|---|
| CO-29 timely filing | payer receipt later than the payer filing limit (claim-level, 97%) |
| CO-27 eligibility | eligibility still unverified after re-check (claim-level, 85%) |
| CO-16 missing info | 1.8% of claims x payer factor |
| CO-197 prior auth | service needs authorization at that payer and authorization was not obtained (90%) |
| CO-4 modifier | line carries the injected missing-modifier defect (80% x factor) |
| CO-11 diagnosis | line carries the injected dx mismatch (85%) |
| CO-119 benefit limit | physical therapy visits per patient-year above the payer limit (90%) |
| CO-97 bundling | procedure bundling-risk tier x factor |
| CO-50 medical necessity | procedure medical-necessity risk tier x 2.2 x factor |

Claim-level reasons deny all lines; line-level reasons deny the line. Priority when several apply: CO-29 > CO-27 > CO-16 > CO-197 > CO-4 > CO-11 > CO-119 > CO-97 > CO-50.

**Resolution paths per denied line** (probabilities are assumptions): correctable codes -> corrected claim (78%), write-off (12%), still open (10%); corrected claims are paid (88%) or denied again (12%, `denial_sequence` 2). Appealable codes -> appeal (78%), write-off (12%), open (10%); codes that are neither correctable nor appealable -> write-off (85%) or open (15%); appeal success = payer success probability x code factor; 35% of upheld level-1 appeals go to level 2 (success x 0.55); unsuccessful appeals are written off. All dates respect payer filing windows and decision times, and anything after 2026-03-31 stays pending / open.

**Calibration disclosure.** To satisfy the mandatory minimums (>= 20,000 denial records and >= 10,000 appeals) with 128k claims, denial rates are deliberately **higher than typical industry averages**: initial denial rate {adj.initial_denial_flag.mean():.1%} of payer-adjudicated claims, final denial rate {adj.final_denial_flag.mean():.1%}, appeal success {(decided.appeal_status == 'Overturned').mean():.1%}. Treat the dataset as denial-rich practice data, not a benchmark.

## 8. Patient payments and AR

- Patient statements are issued after the **last** patient-responsibility transfer of the claim (statement hold until the claim's adjudication / recovery activity has posted).
- Payment classes by payer: full pay (55-78%), partial (25-75% of balance) and non-payers; 35% of full payers use two installments.
- Unpaid patient balances: balances below $5 are written off as small balances 45-90 days after statement, others as bad debt 100-180 days after statement; balances not yet at that age at the cut-off remain in patient AR.
- Self-pay claims: charges start in patient AR, a self-pay discount (about 55% of charges retained as the self-pay price) is posted at statement, then the same payment / write-off behaviour applies.
- **AR snapshots** are month-end (27 dates, Jan 2024 - Mar 2026) and contain one row per claim with total AR > 0, derived from the transaction ledger (charge, adjustments, allocations, transfers dated by posting date). AR age = snapshot date - `claim_created_date`. A closed claim never appears after its closure date. Credit balances are excluded from snapshots (there were {(claims.outstanding_ar < 0).sum()} at the cut-off).
- Claim closure: `claim_closed_date` = last activity date (0-2 days) once total AR = 0.

## 9. Date range
Service period 2024-01-01 to 2025-12-31; processing, payment, appeal and AR run-out through 2026-03-31 (no event is dated later; a handful of claims with very late coding are capped so the claim itself is created on or before the cut-off).

## 10. Validation
`validate_rcm_dataset.py` reads only the CSV files and runs {len(dq)} data-quality checks and {len(rc)} financial reconciliation tests: primary key uniqueness, foreign key integrity, required values, invalid codes, ISO dates and cut-off, chronology across the lifecycle, status transitions, duplicate claims / lines / transactions, negative values, allocation-to-remittance and batch reconciliation, claim-to-line reconciliation, an independent ledger rebuild that is compared with every AR snapshot row, and payer relationship rules. Result: **{int((dq.status == 'PASS').sum())} / {len(dq)} checks pass and {int((rc.status == 'PASS').sum())} / {len(rc)} reconciliation tests pass, zero unexplained financial reconciliation failures**. Critical issues found during development (labels on multi-defect lines, appeal level-2 due dates, work-item sequencing, self-pay payment chronology, unrealistic PA re-denials, duplicate same-day encounters) were fixed in the generator and the full suite was re-run.

## 11. Known limitations and requirements not fully modelled

1. **CO-18 duplicate-claim denials** are not generated (dictionary only).
2. **Secondary insurance / coordination of benefits**, deductible accumulators and out-of-pocket maximums are not modelled; cost sharing is plan-level copay / coinsurance.
3. **EOB** (paper explanation of benefits) is represented by the same remittance records as the ERA.
4. The population is adult-only; one claim per encounter; no inpatient stays.
5. Denial and appeal rates are calibrated upward (section 7) and are not industry benchmarks.
6. Revenue-cycle staffing, SLAs and queue volumes in `fact_work_queue` are simplified (priority by claim billed amount; SLA 3 / 7 / 14 days).
7. `synthetic_defect_label` and `dim_payer` parameter columns are ground truth that would not exist in real data; drop them when simulating a production feed.
'''
open(os.path.join(DOC, 'methodology.md'), 'w').write(M)

# ---------------------------------------------------------------------------------------------- README
R = f'''# US Healthcare RCM Analytics - Synthetic Dataset

A large, internally consistent **synthetic** US Healthcare Revenue Cycle Management (RCM) dataset for end-to-end analytics engineering with **Python, pandas, SQL Server / SSMS, Power BI, DAX and GitHub**. No real patient, provider or payer data. Payers are labelled "(Simulated)".

* **{counts['fact_claims']:,} claims**, {counts['fact_claim_service_lines']:,} service lines, {counts['dim_patient']:,} patients, {counts['fact_encounters']:,} encounters, {counts['fact_denials']:,} denials, {counts['fact_appeals']:,} appeals, {counts['fact_ar_snapshots']:,} AR snapshot rows
* Service period Jan 2024 - Dec 2025, payment / appeal / AR run-out through 31 Mar 2026
* Full 23-stage RCM lifecycle with logical claim status transitions, CARC/RARC-style denials, ERA batches, allocations, adjustments, patient responsibility, refunds, reversals, unapplied cash, month-end AR
* **Financial reconciliation:** {int((rc.status == 'PASS').sum())}/{len(rc)} tests pass; {int((dq.status == 'PASS').sum())}/{len(dq)} data-quality checks pass (independent validator reading only the CSVs)

## Folder structure

```
US_Healthcare_RCM_Analytics/
  01_Source_Data/     {len(SM.T)} CSV files (dimensions, facts, bridge) + _row_counts.csv
  02_Python/          generate_rcm_dataset.py (orchestrator) + rcm_*.py modules, validate_rcm_dataset.py,
                      build_sql_server_scripts.py, build_documentation.py, schema_metadata.py
  03_SQL_Server/      create_tables.sql, load_data.sql (BULK INSERT), create_indexes.sql, sample_queries.sql
  04_Documentation/   data_dictionary.md, ERD.md, KPI_definitions.md, methodology.md
  05_Validation/      data_quality_report.csv, reconciliation_report.csv, validation_summary.md
  README.md
```

## Quick start

1. **Regenerate (optional)**: `pip install pandas numpy` then `python 02_Python/generate_rcm_dataset.py` (about a minute, deterministic seed).
2. **Validate**: `python 02_Python/validate_rcm_dataset.py` (writes `05_Validation/*`; exits non-zero on any critical failure).
3. **SQL Server**: run `03_SQL_Server/create_tables.sql`, edit the folder path in `load_data.sql` and run it (SQL Server 2017+ for `FORMAT = 'CSV'`), then `create_indexes.sql`, then try `sample_queries.sql` (22 queries covering every KPI plus three reconciliation queries that must return zero rows).
4. **Power BI**: import the tables from SQL Server (or the CSVs), follow `04_Documentation/ERD.md` section 5 for relationships and `KPI_definitions.md` for DAX measure logic.

## Key modelling features

| Topic | Design |
|---|---|
| Claim to remittance | One batch (EFT) -> many claim-level remittances; one claim -> many lines, status events, denials, appeals |
| Payments | Signed allocations to service lines; reversals and refunds are explicit negative transactions; POS cash held as unapplied until adjudication |
| Patient responsibility | Explicit transfers insurance AR -> patient AR (never counted as payments); recalculated whenever a recovery posts |
| Denials | Rule-driven CARC codes, line level, re-denials linked by `parent_denial_id`, corrected-claim and 2-level appeal paths |
| AR | Month-end snapshots rebuilt from the ledger; closed claims drop out; aging 0-30 / 31-60 / 61-90 / 91-120 / 120+ |
| Ground truth for ML | `fact_claim_service_lines.synthetic_defect_label` marks injected coding defects (use for denial-prediction projects) |

## Important disclosures

* Synthetic data; payer parameters and denial / appeal probabilities are assumptions, not industry statistics. Denial rates are calibrated high (initial {adj.initial_denial_flag.mean():.1%}) to meet the mandatory denial / appeal volumes.
* Not modelled: CO-18 duplicate denials (dictionary only), secondary insurance / COB, deductible accumulators. See `04_Documentation/methodology.md` section 11.
* CPT(R) is a trademark of the AMA; descriptors are abbreviated. NPIs are synthetic and not real identifiers.
'''
open(os.path.join(ROOT, 'README.md'), 'w').write(R)
print('documentation written')
