# Data Dictionary

All records are **synthetic**. Types shown are the SQL Server types used in `03_SQL_Server/create_tables.sql` (profiled from the data). Sign conventions are defined in `methodology.md` section 6. `PK` = primary key, `FK` = foreign key.

## Table index

| Table | Layer | Rows | Grain |
|---|---|---:|---|
| [dim_specialty](#dim_specialty) | Dimension | 10 | One row per specialty |
| [dim_facility](#dim_facility) | Dimension | 100 | One row per facility |
| [dim_provider](#dim_provider) | Dimension | 520 | One row per provider |
| [dim_payer](#dim_payer) | Dimension | 12 | One row per payer |
| [dim_insurance_plan](#dim_insurance_plan) | Dimension | 35 | One row per plan |
| [dim_procedure](#dim_procedure) | Dimension | 86 | One row per procedure code |
| [dim_diagnosis](#dim_diagnosis) | Dimension | 100 | One row per diagnosis code |
| [bridge_procedure_diagnosis](#bridge_procedure_diagnosis) | Bridge | 1,056 | One row per (procedure, diagnosis) pair |
| [dim_patient](#dim_patient) | Dimension | 26,000 | One row per patient |
| [dim_patient_coverage](#dim_patient_coverage) | Dimension | 27,581 | One row per patient coverage period |
| [dim_denial_code](#dim_denial_code) | Dimension | 10 | One row per denial code |
| [dim_adjustment_code](#dim_adjustment_code) | Dimension | 7 | One row per adjustment code |
| [dim_staff](#dim_staff) | Dimension | 60 | One row per staff member |
| [dim_date](#dim_date) | Dimension | 1,461 | One row per calendar date |
| [dim_claim_status](#dim_claim_status) | Dimension | 26 | One row per claim status |
| [fact_encounters](#fact_encounters) | Fact | 140,000 | One row per encounter |
| [fact_eligibility_checks](#fact_eligibility_checks) | Fact | 144,698 | One row per eligibility check attempt |
| [fact_prior_authorizations](#fact_prior_authorizations) | Fact | 10,051 | One row per claim requiring prior authorization |
| [fact_claims](#fact_claims) | Fact | 128,316 | One row per claim (one claim per completed encounter) |
| [fact_claim_service_lines](#fact_claim_service_lines) | Fact | 242,986 | One row per claim service line |
| [fact_claim_status_history](#fact_claim_status_history) | Fact | 1,354,645 | One row per claim status event |
| [fact_clearinghouse_events](#fact_clearinghouse_events) | Fact | 411,278 | One row per clearinghouse event |
| [fact_remittance_batches](#fact_remittance_batches) | Fact | 8,722 | One row per payer payment batch |
| [fact_remittances](#fact_remittances) | Fact | 138,726 | One row per claim per remittance event |
| [fact_denials](#fact_denials) | Fact | 24,797 | One row per denied service line per denial event |
| [fact_appeals](#fact_appeals) | Fact | 13,086 | One row per appeal level per denial |
| [fact_patient_payments](#fact_patient_payments) | Fact | 123,386 | One row per patient payment or refund transaction |
| [fact_unapplied_cash](#fact_unapplied_cash) | Fact | 31,646 | One row per unapplied POS payment |
| [fact_payment_allocations](#fact_payment_allocations) | Fact | 456,332 | One row per payment source per service line allocation |
| [fact_patient_responsibility](#fact_patient_responsibility) | Fact | 189,370 | One row per service line per transfer event |
| [fact_adjustments](#fact_adjustments) | Fact | 360,245 | One row per service line adjustment |
| [fact_ar_snapshots](#fact_ar_snapshots) | Fact | 321,238 | One row per claim per snapshot date (claims with total AR > 0) |
| [fact_work_queue](#fact_work_queue) | Fact | 95,694 | One row per work item |

## dim_specialty

- **Business purpose:** Medical specialties delivered (10).
- **Grain:** One row per specialty
- **Primary key:** `specialty_id`
- **Foreign keys:** none
- **Referenced by (relationships):** `dim_provider.specialty_id` (one-to-many); `dim_procedure.primary_specialty_id` (one-to-many); `fact_encounters.specialty_id` (one-to-many); `fact_claims.specialty_id` (one-to-many); `fact_denials.specialty_id` (one-to-many); `fact_ar_snapshots.specialty_id` (one-to-many)
- **Rows:** 10

| Column | SQL type | Null | Key | Definition |
|---|---|---|---|---|
| `specialty_id` | VARCHAR(8) | N | PK | Surrogate key of the specialty (SPC##). |
| `specialty_code` | VARCHAR(10) | N |  | Short code (PC, CARD, ORTH, RAD, LAB, ED, PT, DERM, GI, BH). |
| `specialty_name` | VARCHAR(30) | N |  | Specialty name. |
| `taxonomy_code` | VARCHAR(20) | N |  | NUCC provider taxonomy code representing the specialty. |
| `default_encounter_type` | VARCHAR(30) | N |  | Default encounter type used for the specialty when no service line exists (cancelled / no-show). |

## dim_facility

- **Business purpose:** Organizations / facilities where services are rendered (100).
- **Grain:** One row per facility
- **Primary key:** `facility_id`
- **Foreign keys:** none
- **Referenced by (relationships):** `dim_provider.facility_id` (one-to-many); `fact_encounters.facility_id` (one-to-many); `fact_claims.facility_id` (one-to-many)
- **Rows:** 100

| Column | SQL type | Null | Key | Definition |
|---|---|---|---|---|
| `facility_id` | VARCHAR(8) | N | PK | Key of the facility / organization (FAC###). |
| `facility_name` | VARCHAR(50) | N |  | Synthetic facility name. |
| `facility_type` | VARCHAR(30) | N |  | Hospital Outpatient, Clinic, Imaging Center, Reference Laboratory or PT Center. |
| `place_of_service_code` | INT | N |  | CMS place-of-service code. |
| `claim_form_type` | VARCHAR(50) | N |  | Claim form family used by the facility. |
| `city` | VARCHAR(20) | N |  | City (synthetic). |
| `state` | VARCHAR(10) | N |  | US state (two-letter). |
| `zip_code` | INT | N |  | Five-digit ZIP (synthetic). |
| `facility_npi` | INT | N |  | Synthetic organization NPI (Luhn-valid, not a real NPI). |
| `charge_multiplier` | DECIMAL(14,2) | N |  | Facility chargemaster multiplier applied to procedure base charge. |
| `is_simulated` | TINYINT | N |  | 1 = synthetic record. All records in the dataset are simulated. |

## dim_provider

- **Business purpose:** Rendering / billing providers (520) with specialty and primary facility.
- **Grain:** One row per provider
- **Primary key:** `provider_id`
- **Foreign keys:** `specialty_id` -> `dim_specialty.specialty_id`; `facility_id` -> `dim_facility.facility_id`
- **Referenced by (relationships):** `fact_encounters.provider_id` (one-to-many); `fact_claims.provider_id` (one-to-many)
- **Rows:** 520

| Column | SQL type | Null | Key | Definition |
|---|---|---|---|---|
| `provider_id` | VARCHAR(9) | N | PK | Key of the provider (PRV####). |
| `provider_name` | VARCHAR(30) | N |  | Synthetic provider name with credential. |
| `provider_npi` | INT | N |  | Synthetic provider NPI (Luhn-valid, not a real NPI). |
| `credential` | VARCHAR(10) | N |  | Provider credential (MD, DO, NP, PA, DPT, PT, PsyD, LCSW, PhD, MLS). |
| `specialty_id` | VARCHAR(8) | N | FK | Surrogate key of the specialty (SPC##). |
| `facility_id` | VARCHAR(8) | N | FK | Key of the facility / organization (FAC###). |
| `years_experience` | INT | N |  | Years of experience. |
| `employment_type` | VARCHAR(20) | N |  | Employed, Contracted or Locum. |
| `is_simulated` | TINYINT | N |  | 1 = synthetic record. All records in the dataset are simulated. |

## dim_payer

- **Business purpose:** Simulated payer organizations plus Self-Pay, with documented behaviour assumptions (reimbursement ratio, denial factor, adjudication time, timely filing, prior auth, appeal success).
- **Grain:** One row per payer
- **Primary key:** `payer_id`
- **Foreign keys:** none
- **Referenced by (relationships):** `dim_insurance_plan.payer_id` (one-to-many); `dim_patient_coverage.payer_id` (one-to-many); `fact_eligibility_checks.payer_id` (one-to-many); `fact_prior_authorizations.payer_id` (one-to-many); `fact_claims.payer_id` (one-to-many); `fact_clearinghouse_events.payer_id` (one-to-many); `fact_remittance_batches.payer_id` (one-to-many); `fact_remittances.payer_id` (one-to-many); `fact_denials.payer_id` (one-to-many); `fact_appeals.payer_id` (one-to-many); `fact_ar_snapshots.payer_id` (one-to-many); `fact_work_queue.payer_id` (one-to-many)
- **Rows:** 12

| Column | SQL type | Null | Key | Definition |
|---|---|---|---|---|
| `payer_id` | VARCHAR(8) | N | PK | Key of the payer (PAY##). |
| `payer_name` | VARCHAR(50) | N |  | Simulated payer name (suffix '(Simulated)'). |
| `payer_type` | VARCHAR(20) | N |  | Medicare, Medicaid, Commercial or Self-Pay. |
| `payer_group` | VARCHAR(20) | N |  | Government, Commercial or Self-Pay grouping. |
| `allowed_to_billed_ratio` | DECIMAL(14,2) | N |  | ASSUMPTION: average allowed amount as a share of billed charges for this payer. |
| `denial_risk_factor` | DECIMAL(14,2) | N |  | ASSUMPTION: multiplier applied to rule-based denial probabilities (1.0 = baseline). |
| `avg_adjudication_days` | INT | N |  | ASSUMPTION: mean days from payer submission to adjudication. |
| `avg_payment_lag_days` | INT | N |  | ASSUMPTION: mean days from adjudication to remittance / payment date. |
| `timely_filing_limit_days` | INT | N |  | ASSUMPTION: days from service date within which the claim must reach the payer. |
| `prior_auth_policy_rate` | DECIMAL(14,2) | N |  | ASSUMPTION: probability that a prior-auth-flagged service requires authorization at this payer. |
| `requires_prior_auth_flag` | TINYINT | N |  | 1 if the payer has a prior authorization policy. |
| `appeal_success_probability` | DECIMAL(14,2) | N |  | ASSUMPTION: baseline probability that a level-1 appeal is overturned (scaled by denial code factor). |
| `appeal_filing_window_days` | INT | N |  | ASSUMPTION: days from denial within which an appeal must be filed. |
| `avg_appeal_decision_days` | INT | N |  | ASSUMPTION: mean days for the payer to decide an appeal. |
| `clearinghouse_rejection_rate` | DECIMAL(14,2) | N |  | ASSUMPTION: probability that the first clearinghouse submission is rejected. |
| `payment_behavior` | VARCHAR(20) | N |  | ASSUMPTION: Prompt, Standard or Slow payer. |
| `pt_visit_limit_per_year` | INT | N |  | ASSUMPTION: physical therapy visits per calendar year before benefit-limit denials (CO-119). |
| `sequestration_flag` | TINYINT | N |  | 1 if a 2% sequestration reduction applies to the insurance payment (Medicare). |
| `patient_full_pay_probability` | DECIMAL(14,2) | N |  | ASSUMPTION: probability that the patient pays the full balance after statement. |
| `is_simulated` | TINYINT | N |  | 1 = synthetic record. All records in the dataset are simulated. |
| `assumption_note` | VARCHAR(100) | N |  | Reminder that payer parameters are synthetic assumptions, not industry statistics. |

## dim_insurance_plan

- **Business purpose:** Insurance plan products per payer with cost-sharing terms used to compute patient responsibility.
- **Grain:** One row per plan
- **Primary key:** `plan_id`
- **Foreign keys:** `payer_id` -> `dim_payer.payer_id`
- **Referenced by (relationships):** `dim_patient_coverage.plan_id` (one-to-many); `fact_claims.plan_id` (one-to-many)
- **Rows:** 35

| Column | SQL type | Null | Key | Definition |
|---|---|---|---|---|
| `plan_id` | VARCHAR(8) | N | PK | Key of the insurance plan (PLN###). |
| `payer_id` | VARCHAR(8) | N | FK | Key of the payer (PAY##). |
| `plan_name` | VARCHAR(60) | N |  | Plan name. |
| `plan_type` | VARCHAR(30) | N |  | HMO, PPO, EPO, HDHP, Original Medicare, Medicaid or Self-Pay. |
| `copay_primary_care` | INT | N |  | Copay (USD) for a primary care visit line. |
| `copay_specialist` | INT | N |  | Copay (USD) for a specialist / other visit line. |
| `copay_emergency` | INT | N |  | Copay (USD) for an emergency department visit line. |
| `coinsurance_rate` | DECIMAL(14,2) | N |  | Coinsurance share of the allowed amount owed by the patient on non-copay lines (deductible effects are folded into this rate). |
| `annual_deductible` | INT | N |  | Informational annual deductible; not separately modelled in line-level cost sharing. |
| `out_of_pocket_max` | INT | N |  | Informational out-of-pocket maximum; not separately modelled. |

## dim_procedure

- **Business purpose:** CPT procedure catalogue (chargemaster base charge, service type, modifier / prior-auth / risk attributes).
- **Grain:** One row per procedure code
- **Primary key:** `procedure_code`
- **Foreign keys:** `primary_specialty_id` -> `dim_specialty.specialty_id`
- **Referenced by (relationships):** `bridge_procedure_diagnosis.procedure_code` (one-to-many); `fact_claim_service_lines.procedure_code` (one-to-many); `fact_denials.procedure_code` (one-to-many)
- **Rows:** 86

| Column | SQL type | Null | Key | Definition |
|---|---|---|---|---|
| `procedure_code` | INT | N | PK | CPT procedure code (paraphrased descriptor; CPT is a trademark of the AMA). |
| `procedure_description` | VARCHAR(90) | N |  | Abbreviated procedure descriptor. |
| `code_type` | VARCHAR(10) | N |  | Code system (CPT). |
| `primary_specialty_id` | VARCHAR(8) | N | FK | Specialty that primarily performs the procedure. |
| `service_type` | VARCHAR(30) | N |  | Office Visit, Specialist Consultation, Diagnostic Test, Imaging, Laboratory Test, Emergency Service, Surgical Procedure or Physical Therapy. |
| `base_charge` | INT | N |  | Chargemaster base charge (USD) per unit before facility multiplier. |
| `typical_units_min` | INT | N |  | Minimum billed units. |
| `typical_units_max` | INT | N |  | Maximum billed units. |
| `prior_auth_commonly_required_flag` | TINYINT | N |  | 1 if the procedure is commonly subject to prior authorization. |
| `modifier_rule` | VARCHAR(40) | N |  | Modifier rule applied (GP, 26 at hospital, 25 with same-day procedure, RT/LT). |
| `medical_necessity_risk_tier` | VARCHAR(10) | N |  | Low / Medium / High risk of CO-50 medical necessity denial. |
| `bundling_risk_tier` | VARCHAR(10) | N |  | Low / Medium risk of CO-97 bundling denial. |
| `is_em_code` | TINYINT | N |  | 1 if evaluation and management visit code. |

## dim_diagnosis

- **Business purpose:** ICD-10-CM diagnosis catalogue with clinical category.
- **Grain:** One row per diagnosis code
- **Primary key:** `diagnosis_code`
- **Foreign keys:** none
- **Referenced by (relationships):** `bridge_procedure_diagnosis.diagnosis_code` (one-to-many); `fact_claims.primary_diagnosis_code` (one-to-many); `fact_claim_service_lines.diagnosis_code` (one-to-many)
- **Rows:** 100

| Column | SQL type | Null | Key | Definition |
|---|---|---|---|---|
| `diagnosis_code` | VARCHAR(10) | N | PK | ICD-10-CM diagnosis code. |
| `diagnosis_description` | VARCHAR(120) | N |  | ICD-10-CM descriptor. |
| `icd_version` | VARCHAR(20) | N |  | ICD version (ICD-10-CM). |
| `clinical_category` | VARCHAR(20) | N |  | Clinical grouping used to keep procedure-diagnosis combinations reasonable. |
| `chronic_condition_flag` | TINYINT | N |  | 1 if the diagnosis represents a chronic condition. |

## bridge_procedure_diagnosis

- **Business purpose:** Medically reasonable procedure-diagnosis pairs; used to validate that service lines do not carry unrelated codes.
- **Grain:** One row per (procedure, diagnosis) pair
- **Primary key:** `procedure_code, diagnosis_code`
- **Foreign keys:** `procedure_code` -> `dim_procedure.procedure_code`; `diagnosis_code` -> `dim_diagnosis.diagnosis_code`
- **Rows:** 1,056

| Column | SQL type | Null | Key | Definition |
|---|---|---|---|---|
| `procedure_code` | INT | N | PK | CPT procedure code (paraphrased descriptor; CPT is a trademark of the AMA). |
| `diagnosis_code` | VARCHAR(10) | N | PK | ICD-10-CM diagnosis code. |
| `relationship` | VARCHAR(30) | N |  | Relationship type of the pair (Medically Reasonable). |

## dim_patient

- **Business purpose:** Patient registration master (synthetic, adult-only population).
- **Grain:** One row per patient
- **Primary key:** `patient_id`
- **Foreign keys:** none
- **Referenced by (relationships):** `dim_patient_coverage.patient_id` (one-to-many); `fact_encounters.patient_id` (one-to-many); `fact_eligibility_checks.patient_id` (one-to-many); `fact_prior_authorizations.patient_id` (one-to-many); `fact_claims.patient_id` (one-to-many); `fact_patient_payments.patient_id` (one-to-many)
- **Rows:** 26,000

| Column | SQL type | Null | Key | Definition |
|---|---|---|---|---|
| `patient_id` | VARCHAR(11) | N | PK | Key of the patient (PAT######). |
| `date_of_birth` | DATE | N |  | Synthetic date of birth. |
| `sex` | VARCHAR(10) | N |  | Sex (F / M). |
| `state` | VARCHAR(10) | N |  | US state (two-letter). |
| `zip_code` | INT | N |  | Five-digit ZIP (synthetic). |
| `preferred_language` | VARCHAR(10) | N |  | Preferred language. |
| `primary_payer_type` | VARCHAR(20) | N |  | Payer type of the patient's primary coverage at registration. |
| `registration_date` | DATE | N |  | Date the patient was registered (on or before first eligibility check and encounter). |
| `registration_channel` | VARCHAR(20) | N |  | How the patient was registered. |

## dim_patient_coverage

- **Business purpose:** Insurance information captured at registration: coverage periods per patient (about 8% of patients change coverage once).
- **Grain:** One row per patient coverage period
- **Primary key:** `coverage_id`
- **Foreign keys:** `patient_id` -> `dim_patient.patient_id`; `plan_id` -> `dim_insurance_plan.plan_id`; `payer_id` -> `dim_payer.payer_id`
- **Referenced by (relationships):** `fact_encounters.coverage_id` (one-to-many); `fact_eligibility_checks.coverage_id` (one-to-many); `fact_claims.coverage_id` (one-to-many)
- **Rows:** 27,581

| Column | SQL type | Null | Key | Definition |
|---|---|---|---|---|
| `coverage_id` | VARCHAR(11) | N | PK | Key of the coverage period (COV######). |
| `patient_id` | VARCHAR(11) | N | FK | Key of the patient (PAT######). |
| `plan_id` | VARCHAR(8) | N | FK | Key of the insurance plan (PLN###). |
| `payer_id` | VARCHAR(8) | N | FK | Key of the payer (PAY##). |
| `member_id` | VARCHAR(20) | Y |  | Synthetic member ID (blank for self-pay). |
| `group_number` | VARCHAR(10) | Y |  | Synthetic group number (commercial only). |
| `subscriber_relationship` | VARCHAR(10) | N |  | Relationship of patient to subscriber. |
| `coverage_rank` | INT | N |  | 1 = primary coverage (secondary coverage is not modelled). |
| `effective_date` | DATE | N |  | Coverage start date. |
| `termination_date` | DATE | Y |  | Coverage end date; blank if still active. |
| `coverage_status` | VARCHAR(20) | N |  | Active or Terminated. |
| `insurance_info_captured_flag` | TINYINT | N |  | 1 = insurance information captured at registration. |

## dim_denial_code

- **Business purpose:** Controlled CARC / RARC-style denial code dictionary with root cause, responsible party and default business rules.
- **Grain:** One row per denial code
- **Primary key:** `denial_code`
- **Foreign keys:** none
- **Referenced by (relationships):** `fact_denials.denial_code` (one-to-many)
- **Rows:** 10

| Column | SQL type | Null | Key | Definition |
|---|---|---|---|---|
| `denial_code` | VARCHAR(8) | N | PK | Denial code such as CO-50 (group code + CARC). |
| `group_code` | VARCHAR(10) | N |  | Adjustment group code (CO, PR, OA, SP, WO). |
| `carc_code` | INT | N |  | Claim adjustment reason code number. |
| `denial_category` | VARCHAR(30) | N |  | Business category of the denial. |
| `denial_description` | VARCHAR(100) | N |  | Paraphrased CARC description. |
| `rarc_code` | VARCHAR(10) | N |  | Illustrative RARC supplemental code; NONE where not applicable. |
| `root_cause` | VARCHAR(60) | N |  | Root cause of the denial. |
| `responsible_party` | VARCHAR(30) | N |  | Department / party responsible for prevention. |
| `default_correctable_flag` | TINYINT | N |  | 1 if the denial is normally fixed with a corrected claim. |
| `default_appeal_eligible_flag` | TINYINT | N |  | 1 if the denial can be appealed. |
| `preventable_flag` | TINYINT | N |  | 1 if the denial is preventable by the provider organization. |
| `appeal_success_factor` | DECIMAL(14,2) | N |  | ASSUMPTION: multiplier on payer appeal success probability for this code. |
| `generated_in_dataset_flag` | TINYINT | N |  | 1 if the code is generated in this dataset (0 = dictionary only). |

## dim_adjustment_code

- **Business purpose:** Adjustment / write-off code dictionary (contractual, other, write-off, patient responsibility).
- **Grain:** One row per adjustment code
- **Primary key:** `adjustment_code`
- **Foreign keys:** none
- **Rows:** 7

| Column | SQL type | Null | Key | Definition |
|---|---|---|---|---|
| `adjustment_code` | VARCHAR(9) | N | PK | Adjustment code (group-CARC). |
| `group_code` | VARCHAR(10) | N |  | Adjustment group code (CO, PR, OA, SP, WO). |
| `carc_code` | VARCHAR(10) | N |  | Claim adjustment reason code number. |
| `adjustment_category` | VARCHAR(30) | N |  | Contractual, Other, Write-off or Patient Responsibility. |
| `adjustment_description` | VARCHAR(110) | N |  | Adjustment descriptor. |

## dim_staff

- **Business purpose:** Revenue-cycle staff who own work items and appeals (synthetic).
- **Grain:** One row per staff member
- **Primary key:** `staff_id`
- **Foreign keys:** none
- **Referenced by (relationships):** `fact_appeals.assigned_staff_id` (one-to-many); `fact_work_queue.assigned_staff_id` (one-to-many)
- **Rows:** 60

| Column | SQL type | Null | Key | Definition |
|---|---|---|---|---|
| `staff_id` | VARCHAR(8) | N | PK | Key of staff member (STF###). |
| `staff_name` | VARCHAR(30) | N |  | Synthetic staff name. |
| `team` | VARCHAR(30) | N |  | Revenue cycle team. |
| `role` | VARCHAR(30) | N |  | Staff role. |
| `hire_year` | INT | N |  | Year of hire. |

## dim_date

- **Business purpose:** Calendar dimension 2023-2026 for Power BI time intelligence.
- **Grain:** One row per calendar date
- **Primary key:** `date_key`
- **Foreign keys:** none
- **Rows:** 1,461

| Column | SQL type | Null | Key | Definition |
|---|---|---|---|---|
| `date_key` | INT | N | PK | Integer date key YYYYMMDD. |
| `full_date` | DATE | N |  | Calendar date. |
| `year` | INT | N |  | Calendar year. |
| `quarter` | INT | N |  | Calendar quarter. |
| `month` | INT | N |  | Calendar month number. |
| `month_name` | VARCHAR(20) | N |  | Month name. |
| `year_month` | VARCHAR(10) | N |  | YYYY-MM. |
| `day_of_month` | INT | N |  | Day of month. |
| `day_of_week` | INT | N |  | ISO weekday (1 = Monday). |
| `day_name` | VARCHAR(20) | N |  | Weekday name. |
| `is_weekend` | TINYINT | N |  | 1 if Saturday or Sunday. |
| `month_start_date` | DATE | N |  | First day of the month. |
| `month_end_date` | DATE | N |  | Last day of the month. |

## dim_claim_status

- **Business purpose:** Claim lifecycle status dictionary with stage order.
- **Grain:** One row per claim status
- **Primary key:** `claim_status_code`
- **Foreign keys:** none
- **Referenced by (relationships):** `fact_claim_status_history.claim_status_code` (one-to-many); `fact_claim_status_history.previous_status_code` (one-to-many)
- **Rows:** 26

| Column | SQL type | Null | Key | Definition |
|---|---|---|---|---|
| `claim_status_code` | INT | N | PK | Status code on the remittance (Processed as Primary, with Denials, Denied, Reversal). |
| `claim_status_name` | VARCHAR(40) | N |  | Claim status name. |
| `lifecycle_stage` | VARCHAR(60) | N |  | Lifecycle stage grouping of the status. |
| `stage_order` | INT | N |  | Sort order of the status in the lifecycle. |
| `is_terminal_flag` | TINYINT | N |  | 1 for the terminal status (Closed). |

## fact_encounters

- **Business purpose:** Patient encounters (completed, cancelled, no-show). Stage 4 of the RCM lifecycle.
- **Grain:** One row per encounter
- **Primary key:** `encounter_id`
- **Foreign keys:** `patient_id` -> `dim_patient.patient_id`; `coverage_id` -> `dim_patient_coverage.coverage_id`; `provider_id` -> `dim_provider.provider_id`; `facility_id` -> `dim_facility.facility_id`; `specialty_id` -> `dim_specialty.specialty_id`
- **Referenced by (relationships):** `fact_eligibility_checks.encounter_id` (one-to-many); `fact_prior_authorizations.encounter_id` (one-to-many); `fact_claims.encounter_id` (one-to-many); `fact_unapplied_cash.encounter_id` (one-to-many)
- **Rows:** 140,000

| Column | SQL type | Null | Key | Definition |
|---|---|---|---|---|
| `encounter_id` | VARCHAR(12) | N | PK | Key of the encounter (ENC#######). |
| `patient_id` | VARCHAR(11) | N | FK | Key of the patient (PAT######). |
| `coverage_id` | VARCHAR(11) | N | FK | Key of the coverage period (COV######). |
| `provider_id` | VARCHAR(9) | N | FK | Key of the provider (PRV####). |
| `facility_id` | VARCHAR(8) | N | FK | Key of the facility / organization (FAC###). |
| `specialty_id` | VARCHAR(8) | N | FK | Surrogate key of the specialty (SPC##). |
| `encounter_date` | DATE | N |  | Date of service of the encounter. |
| `encounter_type` | VARCHAR(30) | N |  | Type of encounter derived from first service line. |
| `encounter_status` | VARCHAR(20) | N |  | Completed, Cancelled or No-Show (only Completed encounters generate claims). |
| `visit_reason_category` | VARCHAR(20) | N |  | Clinical category of the visit. |
| `new_to_specialty_flag` | TINYINT | N |  | 1 if first encounter of the patient in this specialty within the dataset. |
| `patient_age_at_encounter` | INT | N |  | Age in years at encounter. |
| `eligibility_verified_flag` | TINYINT | N |  | 1 if coverage was verified active (or self-pay) after the final check. |
| `prior_auth_required_flag` | TINYINT | N |  | 1 if a service requires prior authorization at this payer. |
| `claim_generated_flag` | TINYINT | N |  | 1 if the encounter produced a claim. |

## fact_eligibility_checks

- **Business purpose:** Eligibility verification attempts (270/271-style) before the encounter; failed checks are re-run after registration correction.
- **Grain:** One row per eligibility check attempt
- **Primary key:** `eligibility_check_id`
- **Foreign keys:** `encounter_id` -> `fact_encounters.encounter_id`; `patient_id` -> `dim_patient.patient_id`; `coverage_id` -> `dim_patient_coverage.coverage_id`; `payer_id` -> `dim_payer.payer_id`
- **Rows:** 144,698

| Column | SQL type | Null | Key | Definition |
|---|---|---|---|---|
| `eligibility_check_id` | VARCHAR(12) | N | PK | Key of the eligibility check (ELG#######). |
| `encounter_id` | VARCHAR(12) | N | FK | Key of the encounter (ENC#######). |
| `patient_id` | VARCHAR(11) | N | FK | Key of the patient (PAT######). |
| `coverage_id` | VARCHAR(11) | N | FK | Key of the coverage period (COV######). |
| `payer_id` | VARCHAR(8) | N | FK | Key of the payer (PAY##). |
| `check_sequence` | INT | N |  | 1 = initial check, 2 = re-check after registration correction. |
| `check_date` | DATE | N |  | Date the check was performed. |
| `check_method` | VARCHAR(20) | N |  | 270/271 EDI, Payer Portal or Phone. |
| `result_status` | VARCHAR(30) | N |  | Active, Inactive, Member Not Found, Plan Mismatch or Self-Pay - No Coverage. |
| `eligibility_verified_flag` | TINYINT | N |  | 1 if coverage was verified active (or self-pay) after the final check. |
| `coinsurance_rate` | DECIMAL(14,2) | N |  | Coinsurance share of the allowed amount owed by the patient on non-copay lines (deductible effects are folded into this rate). |
| `deductible_remaining` | DECIMAL(14,2) | N |  | Informational remaining deductible returned by the check (USD). |
| `response_seconds` | DECIMAL(14,2) | N |  | Response time in seconds. |

## fact_prior_authorizations

- **Business purpose:** Prior authorization requests for claims that contain prior-auth-required services at payers with a PA policy.
- **Grain:** One row per claim requiring prior authorization
- **Primary key:** `prior_auth_id`
- **Foreign keys:** `encounter_id` -> `fact_encounters.encounter_id`; `claim_id` -> `fact_claims.claim_id`; `patient_id` -> `dim_patient.patient_id`; `payer_id` -> `dim_payer.payer_id`
- **Rows:** 10,051

| Column | SQL type | Null | Key | Definition |
|---|---|---|---|---|
| `prior_auth_id` | VARCHAR(11) | N | PK | Key of the prior authorization (PA#######). |
| `encounter_id` | VARCHAR(12) | N | FK | Key of the encounter (ENC#######). |
| `claim_id` | VARCHAR(12) | N | FK | Key of the claim (CLM#######). |
| `patient_id` | VARCHAR(11) | N | FK | Key of the patient (PAT######). |
| `payer_id` | VARCHAR(8) | N | FK | Key of the payer (PAY##). |
| `requested_date` | DATE | Y |  | Date authorization was requested; blank when not requested. |
| `decision_date` | DATE | Y |  | Authorization decision date. |
| `auth_status` | VARCHAR(20) | N |  | Approved or Not Requested. |
| `auth_number` | VARCHAR(20) | Y |  | Authorization number. |
| `expiry_date` | DATE | Y |  | Authorization expiry date. |

## fact_claims

- **Business purpose:** Claim header: lifecycle dates, flags and claim-level financial roll-up that reconciles to service lines and transactions.
- **Grain:** One row per claim (one claim per completed encounter)
- **Primary key:** `claim_id`
- **Foreign keys:** `encounter_id` -> `fact_encounters.encounter_id`; `patient_id` -> `dim_patient.patient_id`; `payer_id` -> `dim_payer.payer_id`; `plan_id` -> `dim_insurance_plan.plan_id`; `coverage_id` -> `dim_patient_coverage.coverage_id`; `provider_id` -> `dim_provider.provider_id`; `facility_id` -> `dim_facility.facility_id`; `specialty_id` -> `dim_specialty.specialty_id`; `primary_diagnosis_code` -> `dim_diagnosis.diagnosis_code`
- **Referenced by (relationships):** `fact_prior_authorizations.claim_id` (one-to-many); `fact_claim_service_lines.claim_id` (one-to-many); `fact_claim_status_history.claim_id` (one-to-many); `fact_clearinghouse_events.claim_id` (one-to-many); `fact_remittances.claim_id` (one-to-many); `fact_denials.claim_id` (one-to-many); `fact_appeals.claim_id` (one-to-many); `fact_patient_payments.claim_id` (one-to-many); `fact_unapplied_cash.claim_id` (one-to-many); `fact_payment_allocations.claim_id` (one-to-many); `fact_patient_responsibility.claim_id` (one-to-many); `fact_adjustments.claim_id` (one-to-many); `fact_ar_snapshots.claim_id` (one-to-many); `fact_work_queue.claim_id` (one-to-many)
- **Rows:** 128,316

| Column | SQL type | Null | Key | Definition |
|---|---|---|---|---|
| `claim_id` | VARCHAR(12) | N | PK | Key of the claim (CLM#######). |
| `encounter_id` | VARCHAR(12) | N | FK | Key of the encounter (ENC#######). |
| `patient_id` | VARCHAR(11) | N | FK | Key of the patient (PAT######). |
| `payer_id` | VARCHAR(8) | N | FK | Key of the payer (PAY##). |
| `plan_id` | VARCHAR(8) | N | FK | Key of the insurance plan (PLN###). |
| `coverage_id` | VARCHAR(11) | N | FK | Key of the coverage period (COV######). |
| `provider_id` | VARCHAR(9) | N | FK | Key of the provider (PRV####). |
| `facility_id` | VARCHAR(8) | N | FK | Key of the facility / organization (FAC###). |
| `specialty_id` | VARCHAR(8) | N | FK | Surrogate key of the specialty (SPC##). |
| `claim_type` | VARCHAR(40) | N |  | Professional (837P) or Institutional/Facility (837I). |
| `claim_frequency_code` | INT | N |  | 1 original claim, 7 replacement (corrected claim submitted). |
| `service_date` | DATE | N |  | Date of service. |
| `claim_created_date` | DATE | N |  | Date the claim was generated / charges posted to AR. |
| `first_submission_date` | DATE | Y |  | First submission to the clearinghouse. |
| `clearinghouse_accept_date` | DATE | Y |  | Date accepted by the clearinghouse. |
| `payer_submission_date` | DATE | Y |  | Date forwarded to the payer. |
| `first_adjudication_date` | DATE | Y |  | Date the payer adjudicated the claim. |
| `first_remittance_date` | DATE | Y |  | Date of the first remittance / payment (ERA) for the claim. |
| `first_insurance_payment_date` | DATE | Y |  | Posting date of the first positive insurance payment. |
| `claim_closed_date` | DATE | Y |  | Date the claim closed (total AR zero and no further activity); blank if open. |
| `claim_status` | VARCHAR(40) | N |  | Latest lifecycle status name at data cut-off. |
| `line_count` | INT | N |  | Number of service lines. |
| `primary_diagnosis_code` | VARCHAR(10) | N | FK | Primary ICD-10-CM diagnosis. |
| `diagnosis_code_2` | VARCHAR(10) | Y |  | Second diagnosis. |
| `diagnosis_code_3` | VARCHAR(10) | Y |  | Third diagnosis. |
| `diagnosis_code_4` | VARCHAR(10) | Y |  | Fourth diagnosis (may be an injected unrelated code on defective lines). |
| `prior_auth_required_flag` | TINYINT | N |  | 1 if a service requires prior authorization at this payer. |
| `prior_auth_number` | VARCHAR(20) | Y |  | Authorization number when obtained. |
| `billed_amount` | DECIMAL(14,2) | N |  | Billed charges (USD, gross). |
| `allowed_amount` | DECIMAL(14,2) | N |  | Allowed amount (USD) established by adjudication; 0 for lines not (yet) paid. |
| `contractual_adjustment` | DECIMAL(14,2) | N |  | Contractual adjustment (billed minus allowed) posted; positive reduces AR. |
| `other_adjustment` | DECIMAL(14,2) | N |  | Other adjustments (sequestration) posted. |
| `denial_writeoff_amount` | DECIMAL(14,2) | N |  | Denied billed amount written off after unsuccessful resolution. |
| `patient_writeoff_amount` | DECIMAL(14,2) | N |  | Patient balance written off (bad debt / small balance). |
| `insurance_paid_amount` | DECIMAL(14,2) | N |  | Gross insurance payments posted. |
| `insurance_reversal_amount` | DECIMAL(14,2) | N |  | Insurance payments reversed / recouped (positive magnitude). |
| `patient_responsibility_amount` | DECIMAL(14,2) | N |  | Patient responsibility on the remittance. |
| `patient_paid_amount` | DECIMAL(14,2) | N |  | Gross patient payments applied (copays and statement payments). |
| `refund_amount` | DECIMAL(14,2) | N |  | Refunds issued to patient (positive magnitude). |
| `denied_amount` | DECIMAL(14,2) | N |  | Billed amount of lines denied at initial adjudication (informational; not additive to billed). |
| `outstanding_insurance_ar` | DECIMAL(14,2) | N |  | Outstanding insurance AR at cut-off. |
| `outstanding_patient_ar` | DECIMAL(14,2) | N |  | Outstanding patient AR at cut-off (negative = credit balance awaiting refund). |
| `outstanding_ar` | DECIMAL(14,2) | N |  | Total outstanding AR = insurance AR + patient AR. |
| `is_self_pay_flag` | TINYINT | N |  | 1 if claim is self-pay (no payer submission). |
| `scrub_failed_flag` | TINYINT | N |  | 1 if the claim failed the internal scrubber at first pass. |
| `clearinghouse_rejected_flag` | TINYINT | N |  | 1 if rejected by the clearinghouse on first submission. |
| `first_pass_accepted_flag` | TINYINT | N |  | 1 if accepted by the clearinghouse on first submission. |
| `payer_adjudicated_flag` | TINYINT | N |  | 1 if the payer adjudicated and remitted on the claim by cut-off. |
| `clean_claim_flag` | TINYINT | N |  | 1 if adjudicated with no scrub failure, no rejection and no initial denial. |
| `initial_denial_flag` | TINYINT | N |  | 1 if any line was denied at initial adjudication. |
| `final_denial_flag` | TINYINT | N |  | 1 if any line ended as a denial write-off. |
| `appeal_filed_flag` | TINYINT | N |  | 1 if any appeal was filed on the claim. |
| `corrected_claim_flag` | TINYINT | N |  | 1 if a corrected (replacement) claim was submitted. |
| `days_to_submit` | INT | Y |  | Days from service date to first clearinghouse submission. |
| `days_to_adjudicate` | INT | Y |  | Days from payer submission to adjudication. |
| `days_to_pay` | INT | Y |  | Days from first submission to first insurance payment posting. |

## fact_claim_service_lines

- **Business purpose:** Service lines (CPT) on a claim with line-level financials; grain at which payments, adjustments and denials are posted.
- **Grain:** One row per claim service line
- **Primary key:** `service_line_id`
- **Foreign keys:** `claim_id` -> `fact_claims.claim_id`; `procedure_code` -> `dim_procedure.procedure_code`; `diagnosis_code` -> `dim_diagnosis.diagnosis_code`
- **Referenced by (relationships):** `fact_denials.service_line_id` (one-to-many); `fact_appeals.service_line_id` (one-to-many); `fact_payment_allocations.service_line_id` (one-to-many); `fact_patient_responsibility.service_line_id` (one-to-many); `fact_adjustments.service_line_id` (one-to-many); `fact_work_queue.service_line_id` (one-to-many)
- **Rows:** 242,986

| Column | SQL type | Null | Key | Definition |
|---|---|---|---|---|
| `service_line_id` | VARCHAR(12) | N | PK | Key of the service line (SL########). |
| `claim_id` | VARCHAR(12) | N | FK | Key of the claim (CLM#######). |
| `line_number` | INT | N |  | Line number within the claim. |
| `service_date` | DATE | N |  | Date of service. |
| `procedure_code` | INT | N | FK | CPT procedure code (paraphrased descriptor; CPT is a trademark of the AMA). |
| `modifier_1` | VARCHAR(10) | Y |  | Modifier billed on the line (blank when none or omitted in error). |
| `units` | INT | N |  | Billed units. |
| `diagnosis_pointer` | INT | N |  | Pointer (1-4) to the claim diagnosis supporting the line. |
| `diagnosis_code` | VARCHAR(10) | N | FK | ICD-10-CM diagnosis code. |
| `service_type` | VARCHAR(30) | N |  | Office Visit, Specialist Consultation, Diagnostic Test, Imaging, Laboratory Test, Emergency Service, Surgical Procedure or Physical Therapy. |
| `billed_amount` | DECIMAL(14,2) | N |  | Billed charges (USD, gross). |
| `allowed_amount` | DECIMAL(14,2) | N |  | Allowed amount (USD) established by adjudication; 0 for lines not (yet) paid. |
| `contractual_adjustment` | DECIMAL(14,2) | N |  | Contractual adjustment (billed minus allowed) posted; positive reduces AR. |
| `other_adjustment` | DECIMAL(14,2) | N |  | Other adjustments (sequestration) posted. |
| `denial_writeoff_amount` | DECIMAL(14,2) | N |  | Denied billed amount written off after unsuccessful resolution. |
| `patient_writeoff_amount` | DECIMAL(14,2) | N |  | Patient balance written off (bad debt / small balance). |
| `insurance_paid_amount` | DECIMAL(14,2) | N |  | Gross insurance payments posted. |
| `insurance_reversal_amount` | DECIMAL(14,2) | N |  | Insurance payments reversed / recouped (positive magnitude). |
| `patient_responsibility_amount` | DECIMAL(14,2) | N |  | Patient responsibility on the remittance. |
| `patient_paid_amount` | DECIMAL(14,2) | N |  | Gross patient payments applied (copays and statement payments). |
| `refund_amount` | DECIMAL(14,2) | N |  | Refunds issued to patient (positive magnitude). |
| `denied_amount` | DECIMAL(14,2) | N |  | Billed amount of lines denied at initial adjudication (informational; not additive to billed). |
| `outstanding_insurance_ar` | DECIMAL(14,2) | N |  | Outstanding insurance AR at cut-off. |
| `outstanding_patient_ar` | DECIMAL(14,2) | N |  | Outstanding patient AR at cut-off (negative = credit balance awaiting refund). |
| `outstanding_ar` | DECIMAL(14,2) | N |  | Total outstanding AR = insurance AR + patient AR. |
| `prior_auth_required_flag` | TINYINT | N |  | 1 if a service requires prior authorization at this payer. |
| `initial_denial_flag` | TINYINT | N |  | 1 if any line was denied at initial adjudication. |
| `line_status` | VARCHAR(40) | N |  | Latest line financial status. |
| `synthetic_defect_label` | VARCHAR(50) | Y |  | SYNTHETIC GROUND TRUTH: injected coding defect (Missing Modifier, Dx-Procedure Mismatch). Not available in real data. |

## fact_claim_status_history

- **Business purpose:** Ordered claim status transitions (created, scrubbed, submitted, rejected, adjudicated, posted, denied, appealed, billed, closed).
- **Grain:** One row per claim status event
- **Primary key:** `status_history_id`
- **Foreign keys:** `claim_id` -> `fact_claims.claim_id`; `claim_status_code` -> `dim_claim_status.claim_status_code`; `previous_status_code` -> `dim_claim_status.claim_status_code`
- **Rows:** 1,354,645

| Column | SQL type | Null | Key | Definition |
|---|---|---|---|---|
| `status_history_id` | VARCHAR(13) | N | PK | Key of the status event. |
| `claim_id` | VARCHAR(12) | N | FK | Key of the claim (CLM#######). |
| `status_sequence` | INT | N |  | Order of the event within the claim. |
| `status_date` | DATE | N |  | Date of the status event. |
| `claim_status_code` | INT | N | FK | Status code on the remittance (Processed as Primary, with Denials, Denied, Reversal). |
| `previous_status_code` | INT | Y | FK | Status code of the previous event for the claim. |

## fact_clearinghouse_events

- **Business purpose:** Clearinghouse submission, rejection, resubmission, acceptance and forwarding events (277CA-style).
- **Grain:** One row per clearinghouse event
- **Primary key:** `clearinghouse_event_id`
- **Foreign keys:** `claim_id` -> `fact_claims.claim_id`; `payer_id` -> `dim_payer.payer_id`
- **Rows:** 411,278

| Column | SQL type | Null | Key | Definition |
|---|---|---|---|---|
| `clearinghouse_event_id` | VARCHAR(13) | N | PK | Key of the clearinghouse event. |
| `claim_id` | VARCHAR(12) | N | FK | Key of the claim (CLM#######). |
| `payer_id` | VARCHAR(8) | N | FK | Key of the payer (PAY##). |
| `event_date` | DATE | N |  | Event date. |
| `event_type` | VARCHAR(40) | N |  | Clearinghouse event type. |
| `status_code` | VARCHAR(40) | N |  | Clearinghouse acknowledgement code (A1 received, A2 accepted, A3 returned unprocessable, FWD forwarded). |
| `submission_number` | INT | N |  | Submission attempt number for the claim. |
| `rejection_reason` | VARCHAR(50) | Y |  | Reason for clearinghouse rejection. |
| `is_corrected_claim_flag` | TINYINT | N |  | 1 if the event relates to a corrected claim submission. |

## fact_remittance_batches

- **Business purpose:** Payment / EFT header (BPR/TRN-style): one batch per payer per payment date, containing many claim-level remittances.
- **Grain:** One row per payer payment batch
- **Primary key:** `batch_id`
- **Foreign keys:** `payer_id` -> `dim_payer.payer_id`
- **Referenced by (relationships):** `fact_remittances.batch_id` (one-to-many)
- **Rows:** 8,722

| Column | SQL type | Null | Key | Definition |
|---|---|---|---|---|
| `batch_id` | VARCHAR(11) | N | PK | Key of the payment batch (RBT######). |
| `payer_id` | VARCHAR(8) | N | FK | Key of the payer (PAY##). |
| `payment_date` | DATE | N |  | Payment / EFT date (batch) or patient payment date. |
| `payment_method` | VARCHAR(10) | N |  | EFT, Check, card, cash or portal. |
| `trace_number` | VARCHAR(20) | N |  | Synthetic EFT trace number. |
| `total_payment_amount` | DECIMAL(14,2) | N |  | Net payment amount of the batch (sum of remittance payments). |
| `remittance_count` | INT | N |  | Number of remittances in the batch. |
| `claim_count` | INT | N |  | Number of claims in the batch. |
| `is_simulated` | TINYINT | N |  | 1 = synthetic record. All records in the dataset are simulated. |

## fact_remittances

- **Business purpose:** Claim-level ERA / EOB remittance advice (CLP-style). One batch contains many remittances (one remittance = one claim adjudication / payment event).
- **Grain:** One row per claim per remittance event
- **Primary key:** `remittance_id`
- **Foreign keys:** `batch_id` -> `fact_remittance_batches.batch_id`; `claim_id` -> `fact_claims.claim_id`; `payer_id` -> `dim_payer.payer_id`
- **Referenced by (relationships):** `fact_denials.remittance_id` (one-to-many); `fact_payment_allocations.remittance_id` (one-to-many); `fact_patient_responsibility.remittance_id` (one-to-many); `fact_adjustments.remittance_id` (one-to-many)
- **Rows:** 138,726

| Column | SQL type | Null | Key | Definition |
|---|---|---|---|---|
| `remittance_id` | VARCHAR(12) | N | PK | Key of the remittance (RMT#######). |
| `batch_id` | VARCHAR(11) | N | FK | Key of the payment batch (RBT######). |
| `claim_id` | VARCHAR(12) | N | FK | Key of the claim (CLM#######). |
| `payer_id` | VARCHAR(8) | N | FK | Key of the payer (PAY##). |
| `remittance_type` | VARCHAR(50) | N |  | Initial Adjudication, Corrected Claim Adjudication, Appeal Payment, Payment Reversal, Corrected Payment, PR Correction. |
| `claim_status_code` | VARCHAR(50) | N |  | Claim status on the remittance (Processed as Primary, with Denials, Denied, Reversal, Reprocessed). |
| `remit_date` | DATE | N |  | ERA / payment date. |
| `posting_date` | DATE | N |  | Date the transaction was posted to the ledger. |
| `total_billed_amount` | DECIMAL(14,2) | N |  | Billed amount of lines adjudicated in the remittance. |
| `total_allowed_amount` | DECIMAL(14,2) | N |  | Allowed amount of paid lines. |
| `contractual_adjustment_amount` | DECIMAL(14,2) | N |  | Contractual adjustments on the remittance. |
| `other_adjustment_amount` | DECIMAL(14,2) | N |  | Other adjustments on the remittance. |
| `patient_responsibility_amount` | DECIMAL(14,2) | N |  | Patient responsibility on the remittance. |
| `denied_amount` | DECIMAL(14,2) | N |  | Billed amount of lines denied at initial adjudication (informational; not additive to billed). |
| `payment_amount` | DECIMAL(14,2) | N |  | Signed payment amount on the remittance (reversals negative) or patient cash amount (refunds negative). |
| `line_count` | INT | N |  | Number of service lines. |
| `paid_line_count` | INT | N |  | Lines paid on the remittance. |
| `denied_line_count` | INT | N |  | Lines denied on the remittance. |

## fact_denials

- **Business purpose:** Denial events at service-line level with CARC/RARC-style codes, root cause, responsibility and resolution. A line can be denied again after a corrected claim (denial_sequence 2).
- **Grain:** One row per denied service line per denial event
- **Primary key:** `denial_id`
- **Foreign keys:** `claim_id` -> `fact_claims.claim_id`; `service_line_id` -> `fact_claim_service_lines.service_line_id`; `remittance_id` -> `fact_remittances.remittance_id`; `payer_id` -> `dim_payer.payer_id`; `specialty_id` -> `dim_specialty.specialty_id`; `procedure_code` -> `dim_procedure.procedure_code`; `parent_denial_id` -> `fact_denials.denial_id`; `denial_code` -> `dim_denial_code.denial_code`
- **Referenced by (relationships):** `fact_denials.parent_denial_id` (one-to-many); `fact_appeals.denial_id` (one-to-many); `fact_adjustments.denial_id` (one-to-many); `fact_work_queue.denial_id` (one-to-many)
- **Rows:** 24,797

| Column | SQL type | Null | Key | Definition |
|---|---|---|---|---|
| `denial_id` | VARCHAR(12) | N | PK | Key of the denial (DEN#######). |
| `claim_id` | VARCHAR(12) | N | FK | Key of the claim (CLM#######). |
| `service_line_id` | VARCHAR(12) | N | FK | Key of the service line (SL########). |
| `remittance_id` | VARCHAR(12) | N | FK | Key of the remittance (RMT#######). |
| `payer_id` | VARCHAR(8) | N | FK | Key of the payer (PAY##). |
| `specialty_id` | VARCHAR(8) | N | FK | Surrogate key of the specialty (SPC##). |
| `procedure_code` | INT | N | FK | CPT procedure code (paraphrased descriptor; CPT is a trademark of the AMA). |
| `denial_sequence` | INT | N |  | 1 = initial denial, 2 = denial of the corrected claim. |
| `parent_denial_id` | VARCHAR(12) | Y | FK | Denial that this re-denial supersedes. |
| `denial_date` | DATE | N |  | Date the denial was received on the remittance. |
| `denial_posting_date` | DATE | N |  | Date the denial was posted. |
| `denial_category` | VARCHAR(30) | N |  | Business category of the denial. |
| `denial_code` | VARCHAR(8) | N | FK | Denial code such as CO-50 (group code + CARC). |
| `carc_code` | INT | N |  | Claim adjustment reason code number. |
| `group_code` | VARCHAR(10) | N |  | Adjustment group code (CO = contractual obligation). |
| `rarc_code` | VARCHAR(10) | Y |  | Illustrative RARC supplemental code; NONE where not applicable. |
| `denial_description` | VARCHAR(100) | N |  | Paraphrased CARC description. |
| `root_cause` | VARCHAR(60) | N |  | Root cause of the denial. |
| `responsible_party` | VARCHAR(30) | N |  | Department / party responsible for prevention. |
| `denied_amount` | DECIMAL(14,2) | N |  | Billed amount of lines denied at initial adjudication (informational; not additive to billed). |
| `expected_allowed_amount` | DECIMAL(14,2) | N |  | Allowed amount expected had the line been paid. |
| `expected_insurance_payment` | DECIMAL(14,2) | N |  | Insurance payment expected had the line been paid. |
| `correctable_flag` | TINYINT | N |  | 1 if correctable via corrected claim. |
| `appeal_eligible_flag` | TINYINT | N |  | 1 if appealable. |
| `preventable_flag` | TINYINT | N |  | 1 if the denial is preventable by the provider organization. |
| `appeal_filed_flag` | TINYINT | N |  | 1 if any appeal was filed on the claim. |
| `resolution_status` | VARCHAR(40) | N |  | Latest resolution status of the denial. |
| `resolution_date` | DATE | Y |  | Date the denial reached its current terminal resolution (blank while open). |
| `is_resolved_flag` | TINYINT | N |  | 1 if resolution is terminal. |
| `recovery_amount` | DECIMAL(14,2) | N |  | Insurance payment recovered after the denial. |
| `written_off_amount` | DECIMAL(14,2) | N |  | Billed amount written off for the denial. |
| `days_to_resolution` | INT | Y |  | Days from denial to resolution. |

## fact_appeals

- **Business purpose:** Appeals filed against denials (level 1 and level 2) with decision and recovery.
- **Grain:** One row per appeal level per denial
- **Primary key:** `appeal_id`
- **Foreign keys:** `denial_id` -> `fact_denials.denial_id`; `claim_id` -> `fact_claims.claim_id`; `service_line_id` -> `fact_claim_service_lines.service_line_id`; `payer_id` -> `dim_payer.payer_id`; `assigned_staff_id` -> `dim_staff.staff_id`
- **Rows:** 13,086

| Column | SQL type | Null | Key | Definition |
|---|---|---|---|---|
| `appeal_id` | VARCHAR(11) | N | PK | Key of the appeal (APL######). |
| `denial_id` | VARCHAR(12) | N | FK | Key of the denial (DEN#######). |
| `claim_id` | VARCHAR(12) | N | FK | Key of the claim (CLM#######). |
| `service_line_id` | VARCHAR(12) | N | FK | Key of the service line (SL########). |
| `payer_id` | VARCHAR(8) | N | FK | Key of the payer (PAY##). |
| `appeal_level` | INT | N |  | 1 or 2. |
| `appeal_type` | VARCHAR(30) | N |  | Written Appeal, Reconsideration, Peer-to-Peer Review or Second-Level Appeal. |
| `appeal_reason` | VARCHAR(80) | N |  | Reason / supporting documentation category. |
| `appeal_submitted_date` | DATE | N |  | Appeal submission date. |
| `appeal_due_date` | DATE | N |  | Last date to file under the payer appeal window. |
| `filed_within_window_flag` | TINYINT | N |  | 1 if filed inside the window. |
| `appeal_decision_date` | DATE | Y |  | Decision date; blank while pending. |
| `appeal_status` | VARCHAR(20) | N |  | Overturned, Upheld or Pending Review. |
| `appeal_amount` | DECIMAL(14,2) | N |  | Billed amount under appeal. |
| `recovered_amount` | DECIMAL(14,2) | N |  | Insurance payment recovered because of this appeal. |
| `days_to_decision` | INT | Y |  | Days from submission to decision. |
| `assigned_staff_id` | VARCHAR(8) | N | FK | Staff member assigned. |

## fact_patient_payments

- **Business purpose:** Patient cash transactions: point-of-service copays, statement payments (including installments) and refunds (negative amounts).
- **Grain:** One row per patient payment or refund transaction
- **Primary key:** `patient_payment_id`
- **Foreign keys:** `claim_id` -> `fact_claims.claim_id`; `patient_id` -> `dim_patient.patient_id`
- **Referenced by (relationships):** `fact_unapplied_cash.patient_payment_id` (one-to-many); `fact_payment_allocations.patient_payment_id` (one-to-many)
- **Rows:** 123,386

| Column | SQL type | Null | Key | Definition |
|---|---|---|---|---|
| `patient_payment_id` | VARCHAR(13) | N | PK | Key of the patient payment / refund transaction (PPY########). |
| `claim_id` | VARCHAR(12) | N | FK | Key of the claim (CLM#######). |
| `patient_id` | VARCHAR(11) | N | FK | Key of the patient (PAT######). |
| `payment_date` | DATE | N |  | Payment / EFT date (batch) or patient payment date. |
| `posting_date` | DATE | N |  | Date the transaction was posted to the ledger. |
| `payment_type` | VARCHAR(20) | N |  | POS Copay, Patient Payment or Patient Refund. |
| `payment_method` | VARCHAR(30) | N |  | EFT, Check, card, cash or portal. |
| `payment_amount` | DECIMAL(14,2) | N |  | Signed patient cash amount (refunds negative). |
| `is_pos_collection_flag` | TINYINT | N |  | 1 for point-of-service copay (documented exception: cash received before claim exists). |
| `application_status` | VARCHAR(20) | N |  | Applied or Unapplied (POS cash awaiting adjudication). |

## fact_unapplied_cash

- **Business purpose:** Point-of-service cash held as unapplied until the claim is adjudicated and patient responsibility is known.
- **Grain:** One row per unapplied POS payment
- **Primary key:** `unapplied_cash_id`
- **Foreign keys:** `patient_payment_id` -> `fact_patient_payments.patient_payment_id`; `claim_id` -> `fact_claims.claim_id`; `encounter_id` -> `fact_encounters.encounter_id`
- **Rows:** 31,646

| Column | SQL type | Null | Key | Definition |
|---|---|---|---|---|
| `unapplied_cash_id` | VARCHAR(12) | N | PK | Key of the unapplied cash record. |
| `patient_payment_id` | VARCHAR(13) | N | FK | Key of the patient payment / refund transaction (PPY########). |
| `claim_id` | VARCHAR(12) | N | FK | Key of the claim (CLM#######). |
| `encounter_id` | VARCHAR(12) | N | FK | Key of the encounter (ENC#######). |
| `received_date` | DATE | N |  | Date cash received. |
| `applied_date` | DATE | Y |  | Date applied to patient responsibility. |
| `unapplied_amount` | DECIMAL(14,2) | N |  | Amount held as unapplied cash. |
| `status` | VARCHAR(20) | N |  | Applied or Unapplied at data cut-off. |
| `days_held` | INT | N |  | Days the cash was unapplied (to cut-off if still unapplied). |

## fact_payment_allocations

- **Business purpose:** Allocation of insurance remittances and patient payments to service lines (signed: reversals and refunds negative).
- **Grain:** One row per payment source per service line allocation
- **Primary key:** `allocation_id`
- **Foreign keys:** `remittance_id` -> `fact_remittances.remittance_id`; `patient_payment_id` -> `fact_patient_payments.patient_payment_id`; `claim_id` -> `fact_claims.claim_id`; `service_line_id` -> `fact_claim_service_lines.service_line_id`
- **Rows:** 456,332

| Column | SQL type | Null | Key | Definition |
|---|---|---|---|---|
| `allocation_id` | VARCHAR(13) | N | PK | Key of the allocation (ALC########). |
| `payment_source` | VARCHAR(20) | N |  | Insurance ERA or Patient. |
| `remittance_id` | VARCHAR(12) | Y | FK | Key of the remittance (RMT#######). |
| `patient_payment_id` | VARCHAR(13) | Y | FK | Key of the patient payment / refund transaction (PPY########). |
| `claim_id` | VARCHAR(12) | N | FK | Key of the claim (CLM#######). |
| `service_line_id` | VARCHAR(12) | N | FK | Key of the service line (SL########). |
| `allocation_type` | VARCHAR(40) | N |  | Insurance Payment, Insurance Reversal, Patient Payment, Patient Payment - POS Copay or Patient Refund. |
| `allocated_amount` | DECIMAL(14,2) | N |  | Signed amount allocated to the service line (reversals / refunds negative). |
| `posting_date` | DATE | N |  | Date the transaction was posted to the ledger. |
| `is_reversal_flag` | TINYINT | N |  | 1 for negative (reversal / refund) transactions. |

## fact_patient_responsibility

- **Business purpose:** Explicit transfers of balance from insurance AR to patient AR (not payments). Negative rows reverse a transfer when payer reprocesses.
- **Grain:** One row per service line per transfer event
- **Primary key:** `pr_id`
- **Foreign keys:** `claim_id` -> `fact_claims.claim_id`; `service_line_id` -> `fact_claim_service_lines.service_line_id`; `remittance_id` -> `fact_remittances.remittance_id`
- **Rows:** 189,370

| Column | SQL type | Null | Key | Definition |
|---|---|---|---|---|
| `pr_id` | VARCHAR(13) | N | PK | Key of the patient responsibility transfer. |
| `claim_id` | VARCHAR(12) | N | FK | Key of the claim (CLM#######). |
| `service_line_id` | VARCHAR(12) | N | FK | Key of the service line (SL########). |
| `remittance_id` | VARCHAR(12) | N | FK | Key of the remittance (RMT#######). |
| `transfer_date` | DATE | N |  | Date of transfer to patient AR. |
| `pr_type` | VARCHAR(20) | N |  | Copay, Coinsurance or PR Recalculation. |
| `pr_amount` | DECIMAL(14,2) | N |  | Signed amount transferred insurance AR to patient AR (negative = reversal). |
| `transfer_direction` | VARCHAR(50) | N |  | Direction of the transfer. |

## fact_adjustments

- **Business purpose:** Contractual, other (sequestration) and write-off adjustments posted to service lines; amounts are positive and reduce AR.
- **Grain:** One row per service line adjustment
- **Primary key:** `adjustment_id`
- **Foreign keys:** `claim_id` -> `fact_claims.claim_id`; `service_line_id` -> `fact_claim_service_lines.service_line_id`; `remittance_id` -> `fact_remittances.remittance_id`; `denial_id` -> `fact_denials.denial_id`
- **Rows:** 360,245

| Column | SQL type | Null | Key | Definition |
|---|---|---|---|---|
| `adjustment_id` | VARCHAR(13) | N | PK | Key of the adjustment (ADJ########). |
| `claim_id` | VARCHAR(12) | N | FK | Key of the claim (CLM#######). |
| `service_line_id` | VARCHAR(12) | N | FK | Key of the service line (SL########). |
| `remittance_id` | VARCHAR(12) | Y | FK | Key of the remittance (RMT#######). |
| `denial_id` | VARCHAR(12) | Y | FK | Key of the denial (DEN#######). |
| `adjustment_date` | DATE | N |  | Posting date of the adjustment. |
| `adjustment_category` | VARCHAR(20) | N |  | Contractual, Other or Write-off. |
| `adjustment_type` | VARCHAR(30) | N |  | Contractual Adjustment, Sequestration, Self-Pay Discount, Denial Write-off, Bad Debt Write-off or Small Balance Write-off. |
| `adjustment_code` | VARCHAR(10) | N |  | Group-CARC code (CO-45, CO-253, SP-DISC, WO-BD, WO-SB or the denial code for denial write-offs). |
| `group_code` | VARCHAR(10) | N |  | Adjustment group code (CO, PR, OA, SP, WO). |
| `carc_code` | VARCHAR(10) | N |  | Claim adjustment reason code number. |
| `adjustment_amount` | DECIMAL(14,2) | N |  | Adjustment amount (positive reduces AR). |
| `is_reversal_flag` | TINYINT | N |  | 1 for negative (reversal / refund) transactions. |

## fact_ar_snapshots

- **Business purpose:** Month-end AR snapshots built from the transaction ledger: one row per claim with a positive outstanding balance on the snapshot date.
- **Grain:** One row per claim per snapshot date (claims with total AR > 0)
- **Primary key:** `snapshot_id`
- **Foreign keys:** `claim_id` -> `fact_claims.claim_id`; `payer_id` -> `dim_payer.payer_id`; `specialty_id` -> `dim_specialty.specialty_id`
- **Rows:** 321,238

| Column | SQL type | Null | Key | Definition |
|---|---|---|---|---|
| `snapshot_id` | VARCHAR(13) | N | PK | Key of the AR snapshot row. |
| `snapshot_date` | DATE | N |  | Month-end snapshot date. |
| `claim_id` | VARCHAR(12) | N | FK | Key of the claim (CLM#######). |
| `payer_id` | VARCHAR(8) | N | FK | Key of the payer (PAY##). |
| `specialty_id` | VARCHAR(8) | N | FK | Surrogate key of the specialty (SPC##). |
| `outstanding_insurance_ar` | DECIMAL(14,2) | N |  | Outstanding insurance AR at cut-off. |
| `patient_ar` | DECIMAL(14,2) | N |  | Patient AR on the snapshot date. |
| `total_ar` | DECIMAL(14,2) | N |  | Insurance AR + patient AR on the snapshot date (always > 0 in snapshots). |
| `ar_age_days` | INT | N |  | Days from claim creation (charge posting) to the snapshot date. |
| `ar_aging_bucket` | VARCHAR(20) | N |  | 0-30, 31-60, 61-90, 91-120 or 120+ Days. |
| `claim_status` | VARCHAR(40) | N |  | Claim lifecycle status as of the snapshot date. |
| `denial_status` | VARCHAR(20) | N |  | No Denial, Open Denial, In Appeal or Denial Resolved as of snapshot. |
| `follow_up_status` | VARCHAR(40) | N |  | Follow-up bucket as of snapshot. |

## fact_work_queue

- **Business purpose:** Revenue-cycle work items: scrubber edits, clearinghouse rejection fixes, payer follow-up, denial work, appeals, patient collections.
- **Grain:** One row per work item
- **Primary key:** `work_item_id`
- **Foreign keys:** `claim_id` -> `fact_claims.claim_id`; `service_line_id` -> `fact_claim_service_lines.service_line_id`; `denial_id` -> `fact_denials.denial_id`; `payer_id` -> `dim_payer.payer_id`; `assigned_staff_id` -> `dim_staff.staff_id`
- **Rows:** 95,694

| Column | SQL type | Null | Key | Definition |
|---|---|---|---|---|
| `work_item_id` | VARCHAR(12) | N | PK | Key of the work item (WRK#######). |
| `queue_name` | VARCHAR(30) | N |  | Work queue. |
| `activity_type` | VARCHAR(50) | N |  | Activity performed. |
| `claim_id` | VARCHAR(12) | N | FK | Key of the claim (CLM#######). |
| `service_line_id` | VARCHAR(12) | Y | FK | Key of the service line (SL########). |
| `denial_id` | VARCHAR(12) | Y | FK | Key of the denial (DEN#######). |
| `payer_id` | VARCHAR(8) | N | FK | Key of the payer (PAY##). |
| `priority` | VARCHAR(10) | N |  | High, Medium or Low (by claim billed amount). |
| `created_date` | DATE | N |  | Work item creation date. |
| `due_date` | DATE | N |  | SLA due date. |
| `completed_date` | DATE | Y |  | Completion date; blank if open. |
| `work_status` | VARCHAR(20) | N |  | Completed, Open or Escalated (open more than 45 days). |
| `outcome` | VARCHAR(40) | N |  | Outcome of the activity. |
| `age_days` | INT | N |  | Days open (to cut-off) or days to complete. |
| `sla_met_flag` | TINYINT | N |  | 1 if completed on or before due date. |
| `backlog_flag` | TINYINT | N |  | 1 if still open at cut-off. |
| `assigned_staff_id` | VARCHAR(8) | N | FK | Staff member assigned. |
| `claim_billed_amount` | DECIMAL(14,2) | N |  | Billed amount of the related claim. |
