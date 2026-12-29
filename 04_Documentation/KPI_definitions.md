# KPI Definitions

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
