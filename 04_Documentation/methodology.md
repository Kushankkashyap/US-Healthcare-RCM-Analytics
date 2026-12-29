# Methodology, Assumptions and Disclosures

**All data are synthetic.** Payer organizations are labelled "(Simulated)" and are not real payer transactions. Payer behaviour parameters, denial probabilities and appeal probabilities are **engineering assumptions**, not industry statistics. CPT(R) is a registered trademark of the American Medical Association; descriptors are abbreviated and used only to label synthetic records. NPIs are Luhn-valid synthetic numbers, not real provider identifiers.

## 1. Reproducibility and run instructions

- Saved notebook execution metadata records Python 3.12.7 for notebooks 01 and 02, and Python 3.13.7 for notebook 03. The current local `.venv` uses Python 3.13.7; dependency minimums are listed in `02_Python/requirements.txt`. No paid services are required. Seed = `rcm_ref.SEED` (20260101); every random draw comes from one `numpy.random.default_rng(SEED)` stream, so re-running produces identical files.
- `python 02_Python/generate_rcm_dataset.py` (about one minute, < 3 GB RAM) -> `python 02_Python/validate_rcm_dataset.py` -> `python 02_Python/build_sql_server_scripts.py` -> `python 02_Python/build_documentation.py`.
- Generation is fully vectorized (numpy / pandas); the only Python loops are over specialty-category groups (~100 iterations) and a few thousand injected-defect rows. Large tables are built once in memory and written as CSV; no chunking was necessary.

## 2. Volume (verified, see `05_Validation/validation_summary.md`)

| Entity | Mandatory minimum | Actual |
|---|---:|---:|
| Patients | 25,000 | 26,000 |
| Encounters | 120,000 | 140,000 |
| Claims (unique `claim_id`) | 100,000 | 128,316 |
| Claim service lines | 200,000 | 242,986 |
| Providers | 500 | 520 |
| Facilities | 100 | 100 |
| Payers | 10-15 | 12 (11 payers + Self-Pay) |
| Eligibility checks | 120,000 | 144,698 |
| Claim status history | 250,000 | 1,354,645 |
| Clearinghouse events | 100,000 | 411,278 |
| Denial records | 20,000 | 24,797 |
| Remittance records (claim-level ERA) | 75,000 | 138,726 |
| Payment allocations | 150,000 | 456,332 |
| Adjustment records | 50,000 | 360,245 |
| Appeals | 10,000 | 13,086 |
| AR snapshots | 300,000 | 321,238 |
| Work queue activities | 50,000 | 95,694 |

Claims are never counted from other tables: `fact_claims.csv` holds one row per completed encounter.

## 3. Population and clinical content

- 26,000 adult patients (18-94) with a payer mix of Medicare 22%, Medicaid 17%, Commercial 54%, Self-Pay 7% at registration; ~8% of non-Medicare patients change coverage once (`dim_patient_coverage`, two periods).
- 10 specialties (Primary Care, Cardiology, Orthopedics, Radiology, Laboratory, Emergency Medicine, Physical Therapy, Dermatology, Gastroenterology, Behavioral Health), 520 providers, 100 facilities (Hospital Outpatient, Clinic, Imaging Center, Reference Laboratory, PT Center). Providers only practise at facility types compatible with their specialty.
- 86 CPT codes and 100 ICD-10-CM codes. **Reasonable procedure-diagnosis combinations** are enforced by clinical categories: an encounter draws a clinical category (e.g. `KNEE_OA`), its diagnoses come from that category, and procedures are selected only from those valid for it (`bridge_procedure_diagnosis`, 1,056 pairs). Service lines point to a claim diagnosis through `diagnosis_pointer`; validation confirms every pointed pair is in the bridge.
- Service types: office visits, specialist consultations, diagnostic tests, imaging, laboratory tests, emergency services, surgical procedures, physical therapy. Lines per claim 1-5 (mean 1.89).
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

**Calibration disclosure.** To satisfy the mandatory minimums (>= 20,000 denial records and >= 10,000 appeals) with 128k claims, denial rates are deliberately **higher than typical industry averages**: initial denial rate 15.2% of payer-adjudicated claims, final denial rate 6.9%, appeal success 29.3%. Treat the dataset as denial-rich practice data, not a benchmark.

## 8. Patient payments and AR

- Patient statements are issued after the **last** patient-responsibility transfer of the claim (statement hold until the claim's adjudication / recovery activity has posted).
- Payment classes by payer: full pay (55-78%), partial (25-75% of balance) and non-payers; 35% of full payers use two installments.
- Unpaid patient balances: balances below $5 are written off as small balances 45-90 days after statement, others as bad debt 100-180 days after statement; balances not yet at that age at the cut-off remain in patient AR.
- Self-pay claims: charges start in patient AR, a self-pay discount (about 55% of charges retained as the self-pay price) is posted at statement, then the same payment / write-off behaviour applies.
- **AR snapshots** are month-end (27 dates, Jan 2024 - Mar 2026) and contain one row per claim with total AR > 0, derived from the transaction ledger (charge, adjustments, allocations, transfers dated by posting date). AR age = snapshot date - `claim_created_date`. A closed claim never appears after its closure date. Credit balances are excluded from snapshots (there were 4 at the cut-off).
- Claim closure: `claim_closed_date` = last activity date (0-2 days) once total AR = 0.

## 9. Date range
Service period 2024-01-01 to 2025-12-31; processing, payment, appeal and AR run-out through 2026-03-31 (no event is dated later; a handful of claims with very late coding are capped so the claim itself is created on or before the cut-off).

## 10. Validation
`validate_rcm_dataset.py` reads only the CSV files and runs 372 data-quality checks and 53 financial reconciliation tests: primary key uniqueness, foreign key integrity, required values, invalid codes, ISO dates and cut-off, chronology across the lifecycle, status transitions, duplicate claims / lines / transactions, negative values, allocation-to-remittance and batch reconciliation, claim-to-line reconciliation, an independent ledger rebuild that is compared with every AR snapshot row, and payer relationship rules. Result: **372 / 372 checks pass and 53 / 53 reconciliation tests pass, zero unexplained financial reconciliation failures**. Critical issues found during development (labels on multi-defect lines, appeal level-2 due dates, work-item sequencing, self-pay payment chronology, unrealistic PA re-denials, duplicate same-day encounters) were fixed in the generator and the full suite was re-run.

## 11. Known limitations and requirements not fully modelled

1. **CO-18 duplicate-claim denials** are not generated (dictionary only).
2. **Secondary insurance / coordination of benefits**, deductible accumulators and out-of-pocket maximums are not modelled; cost sharing is plan-level copay / coinsurance.
3. **EOB** (paper explanation of benefits) is represented by the same remittance records as the ERA.
4. The population is adult-only; one claim per encounter; no inpatient stays.
5. Denial and appeal rates are calibrated upward (section 7) and are not industry benchmarks.
6. Revenue-cycle staffing, SLAs and queue volumes in `fact_work_queue` are simplified (priority by claim billed amount; SLA 3 / 7 / 14 days).
7. `synthetic_defect_label` and `dim_payer` parameter columns are ground truth that would not exist in real data; drop them when simulating a production feed.