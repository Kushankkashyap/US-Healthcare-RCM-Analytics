"""schema_metadata.py - single source of truth for table purpose / grain / keys / column definitions.
Used by build_sql_and_docs.py (DDL + data dictionary + ERD) and validate_rcm_dataset.py."""

# name: (layer, business purpose, grain, primary key, [(fk_col, parent_table, parent_col)], [nullable columns])
T = {}


def t(name, layer, purpose, grain, pk, fks=(), nullable=()):
    T[name] = dict(layer=layer, purpose=purpose, grain=grain, pk=list(pk), fks=list(fks), nullable=list(nullable))


t('dim_specialty', 'Dimension', 'Medical specialties delivered (10).', 'One row per specialty', ['specialty_id'])
t('dim_facility', 'Dimension', 'Organizations / facilities where services are rendered (100).', 'One row per facility', ['facility_id'])
t('dim_provider', 'Dimension', 'Rendering / billing providers (520) with specialty and primary facility.', 'One row per provider', ['provider_id'],
  [('specialty_id', 'dim_specialty', 'specialty_id'), ('facility_id', 'dim_facility', 'facility_id')])
t('dim_payer', 'Dimension', 'Simulated payer organizations plus Self-Pay, with documented behaviour assumptions (reimbursement ratio, denial factor, adjudication time, timely filing, prior auth, appeal success).',
  'One row per payer', ['payer_id'], nullable=[])
t('dim_insurance_plan', 'Dimension', 'Insurance plan products per payer with cost-sharing terms used to compute patient responsibility.', 'One row per plan', ['plan_id'],
  [('payer_id', 'dim_payer', 'payer_id')])
t('dim_procedure', 'Dimension', 'CPT procedure catalogue (chargemaster base charge, service type, modifier / prior-auth / risk attributes).', 'One row per procedure code', ['procedure_code'],
  [('primary_specialty_id', 'dim_specialty', 'specialty_id')])
t('dim_diagnosis', 'Dimension', 'ICD-10-CM diagnosis catalogue with clinical category.', 'One row per diagnosis code', ['diagnosis_code'])
t('bridge_procedure_diagnosis', 'Bridge', 'Medically reasonable procedure-diagnosis pairs; used to validate that service lines do not carry unrelated codes.',
  'One row per (procedure, diagnosis) pair', ['procedure_code', 'diagnosis_code'],
  [('procedure_code', 'dim_procedure', 'procedure_code'), ('diagnosis_code', 'dim_diagnosis', 'diagnosis_code')])
t('dim_patient', 'Dimension', 'Patient registration master (synthetic, adult-only population).', 'One row per patient', ['patient_id'])
t('dim_patient_coverage', 'Dimension', 'Insurance information captured at registration: coverage periods per patient (about 8% of patients change coverage once).',
  'One row per patient coverage period', ['coverage_id'],
  [('patient_id', 'dim_patient', 'patient_id'), ('plan_id', 'dim_insurance_plan', 'plan_id'), ('payer_id', 'dim_payer', 'payer_id')],
  ['member_id', 'group_number', 'termination_date'])
t('dim_denial_code', 'Dimension', 'Controlled CARC / RARC-style denial code dictionary with root cause, responsible party and default business rules.', 'One row per denial code', ['denial_code'], nullable=[])
t('dim_adjustment_code', 'Dimension', 'Adjustment / write-off code dictionary (contractual, other, write-off, patient responsibility).', 'One row per adjustment code', ['adjustment_code'])
t('dim_staff', 'Dimension', 'Revenue-cycle staff who own work items and appeals (synthetic).', 'One row per staff member', ['staff_id'])
t('dim_date', 'Dimension', 'Calendar dimension 2023-2026 for Power BI time intelligence.', 'One row per calendar date', ['date_key'])
t('dim_claim_status', 'Dimension', 'Claim lifecycle status dictionary with stage order.', 'One row per claim status', ['claim_status_code'])
t('fact_encounters', 'Fact', 'Patient encounters (completed, cancelled, no-show). Stage 4 of the RCM lifecycle.', 'One row per encounter', ['encounter_id'],
  [('patient_id', 'dim_patient', 'patient_id'), ('coverage_id', 'dim_patient_coverage', 'coverage_id'), ('provider_id', 'dim_provider', 'provider_id'),
   ('facility_id', 'dim_facility', 'facility_id'), ('specialty_id', 'dim_specialty', 'specialty_id')])
t('fact_eligibility_checks', 'Fact', 'Eligibility verification attempts (270/271-style) before the encounter; failed checks are re-run after registration correction.',
  'One row per eligibility check attempt', ['eligibility_check_id'],
  [('encounter_id', 'fact_encounters', 'encounter_id'), ('patient_id', 'dim_patient', 'patient_id'), ('coverage_id', 'dim_patient_coverage', 'coverage_id'),
   ('payer_id', 'dim_payer', 'payer_id')])
t('fact_prior_authorizations', 'Fact', 'Prior authorization requests for claims that contain prior-auth-required services at payers with a PA policy.',
  'One row per claim requiring prior authorization', ['prior_auth_id'],
  [('encounter_id', 'fact_encounters', 'encounter_id'), ('claim_id', 'fact_claims', 'claim_id'), ('patient_id', 'dim_patient', 'patient_id'), ('payer_id', 'dim_payer', 'payer_id')],
  ['requested_date', 'decision_date', 'auth_number', 'expiry_date'])
t('fact_claims', 'Fact', 'Claim header: lifecycle dates, flags and claim-level financial roll-up that reconciles to service lines and transactions.', 'One row per claim (one claim per completed encounter)', ['claim_id'],
  [('encounter_id', 'fact_encounters', 'encounter_id'), ('patient_id', 'dim_patient', 'patient_id'), ('payer_id', 'dim_payer', 'payer_id'), ('plan_id', 'dim_insurance_plan', 'plan_id'),
   ('coverage_id', 'dim_patient_coverage', 'coverage_id'), ('provider_id', 'dim_provider', 'provider_id'), ('facility_id', 'dim_facility', 'facility_id'),
   ('specialty_id', 'dim_specialty', 'specialty_id'), ('primary_diagnosis_code', 'dim_diagnosis', 'diagnosis_code')],
  ['first_submission_date', 'clearinghouse_accept_date', 'payer_submission_date', 'first_adjudication_date', 'first_remittance_date', 'first_insurance_payment_date', 'claim_closed_date',
   'diagnosis_code_2', 'diagnosis_code_3', 'diagnosis_code_4', 'prior_auth_number', 'days_to_submit', 'days_to_adjudicate', 'days_to_pay'])
t('fact_claim_service_lines', 'Fact', 'Service lines (CPT) on a claim with line-level financials; grain at which payments, adjustments and denials are posted.', 'One row per claim service line', ['service_line_id'],
  [('claim_id', 'fact_claims', 'claim_id'), ('procedure_code', 'dim_procedure', 'procedure_code'), ('diagnosis_code', 'dim_diagnosis', 'diagnosis_code')],
  ['modifier_1', 'synthetic_defect_label'])
t('fact_claim_status_history', 'Fact', 'Ordered claim status transitions (created, scrubbed, submitted, rejected, adjudicated, posted, denied, appealed, billed, closed).',
  'One row per claim status event', ['status_history_id'],
  [('claim_id', 'fact_claims', 'claim_id'), ('claim_status_code', 'dim_claim_status', 'claim_status_code'), ('previous_status_code', 'dim_claim_status', 'claim_status_code')],
  ['previous_status_code'])
t('fact_clearinghouse_events', 'Fact', 'Clearinghouse submission, rejection, resubmission, acceptance and forwarding events (277CA-style).', 'One row per clearinghouse event', ['clearinghouse_event_id'],
  [('claim_id', 'fact_claims', 'claim_id'), ('payer_id', 'dim_payer', 'payer_id')], ['rejection_reason'])
t('fact_remittance_batches', 'Fact', 'Payment / EFT header (BPR/TRN-style): one batch per payer per payment date, containing many claim-level remittances.', 'One row per payer payment batch', ['batch_id'],
  [('payer_id', 'dim_payer', 'payer_id')])
t('fact_remittances', 'Fact', 'Claim-level ERA / EOB remittance advice (CLP-style). One batch contains many remittances (one remittance = one claim adjudication / payment event).',
  'One row per claim per remittance event', ['remittance_id'],
  [('batch_id', 'fact_remittance_batches', 'batch_id'), ('claim_id', 'fact_claims', 'claim_id'), ('payer_id', 'dim_payer', 'payer_id')])
t('fact_denials', 'Fact', 'Denial events at service-line level with CARC/RARC-style codes, root cause, responsibility and resolution. A line can be denied again after a corrected claim (denial_sequence 2).',
  'One row per denied service line per denial event', ['denial_id'],
  [('claim_id', 'fact_claims', 'claim_id'), ('service_line_id', 'fact_claim_service_lines', 'service_line_id'), ('remittance_id', 'fact_remittances', 'remittance_id'),
   ('payer_id', 'dim_payer', 'payer_id'), ('specialty_id', 'dim_specialty', 'specialty_id'), ('procedure_code', 'dim_procedure', 'procedure_code'),
   ('parent_denial_id', 'fact_denials', 'denial_id'), ('denial_code', 'dim_denial_code', 'denial_code')],
  ['parent_denial_id', 'rarc_code', 'resolution_date', 'days_to_resolution'])
t('fact_appeals', 'Fact', 'Appeals filed against denials (level 1 and level 2) with decision and recovery.', 'One row per appeal level per denial', ['appeal_id'],
  [('denial_id', 'fact_denials', 'denial_id'), ('claim_id', 'fact_claims', 'claim_id'), ('service_line_id', 'fact_claim_service_lines', 'service_line_id'),
   ('payer_id', 'dim_payer', 'payer_id'), ('assigned_staff_id', 'dim_staff', 'staff_id')], ['appeal_decision_date', 'days_to_decision'])
t('fact_patient_payments', 'Fact', 'Patient cash transactions: point-of-service copays, statement payments (including installments) and refunds (negative amounts).',
  'One row per patient payment or refund transaction', ['patient_payment_id'], [('claim_id', 'fact_claims', 'claim_id'), ('patient_id', 'dim_patient', 'patient_id')])
t('fact_unapplied_cash', 'Fact', 'Point-of-service cash held as unapplied until the claim is adjudicated and patient responsibility is known.', 'One row per unapplied POS payment',
  ['unapplied_cash_id'], [('patient_payment_id', 'fact_patient_payments', 'patient_payment_id'), ('claim_id', 'fact_claims', 'claim_id'), ('encounter_id', 'fact_encounters', 'encounter_id')],
  ['applied_date'])
t('fact_payment_allocations', 'Fact', 'Allocation of insurance remittances and patient payments to service lines (signed: reversals and refunds negative).',
  'One row per payment source per service line allocation', ['allocation_id'],
  [('remittance_id', 'fact_remittances', 'remittance_id'), ('patient_payment_id', 'fact_patient_payments', 'patient_payment_id'), ('claim_id', 'fact_claims', 'claim_id'),
   ('service_line_id', 'fact_claim_service_lines', 'service_line_id')], ['remittance_id', 'patient_payment_id'])
t('fact_patient_responsibility', 'Fact', 'Explicit transfers of balance from insurance AR to patient AR (not payments). Negative rows reverse a transfer when payer reprocesses.',
  'One row per service line per transfer event', ['pr_id'],
  [('claim_id', 'fact_claims', 'claim_id'), ('service_line_id', 'fact_claim_service_lines', 'service_line_id'), ('remittance_id', 'fact_remittances', 'remittance_id')])
t('fact_adjustments', 'Fact', 'Contractual, other (sequestration) and write-off adjustments posted to service lines; amounts are positive and reduce AR.',
  'One row per service line adjustment', ['adjustment_id'],
  [('claim_id', 'fact_claims', 'claim_id'), ('service_line_id', 'fact_claim_service_lines', 'service_line_id'), ('remittance_id', 'fact_remittances', 'remittance_id'),
   ('denial_id', 'fact_denials', 'denial_id')], ['remittance_id', 'denial_id'])
t('fact_ar_snapshots', 'Fact', 'Month-end AR snapshots built from the transaction ledger: one row per claim with a positive outstanding balance on the snapshot date.',
  'One row per claim per snapshot date (claims with total AR > 0)', ['snapshot_id'],
  [('claim_id', 'fact_claims', 'claim_id'), ('payer_id', 'dim_payer', 'payer_id'), ('specialty_id', 'dim_specialty', 'specialty_id')])
t('fact_work_queue', 'Fact', 'Revenue-cycle work items: scrubber edits, clearinghouse rejection fixes, payer follow-up, denial work, appeals, patient collections.',
  'One row per work item', ['work_item_id'],
  [('claim_id', 'fact_claims', 'claim_id'), ('service_line_id', 'fact_claim_service_lines', 'service_line_id'), ('denial_id', 'fact_denials', 'denial_id'),
   ('payer_id', 'dim_payer', 'payer_id'), ('assigned_staff_id', 'dim_staff', 'staff_id')], ['service_line_id', 'denial_id', 'completed_date'])

# --------------------------------------------------------------------------------------------------
# column definitions (generic by name; TABLE_OVERRIDE for names whose meaning differs by table)
# --------------------------------------------------------------------------------------------------
_COL = """
specialty_id|Surrogate key of the specialty (SPC##).
specialty_code|Short code (PC, CARD, ORTH, RAD, LAB, ED, PT, DERM, GI, BH).
specialty_name|Specialty name.
taxonomy_code|NUCC provider taxonomy code representing the specialty.
default_encounter_type|Default encounter type used for the specialty when no service line exists (cancelled / no-show).
facility_id|Key of the facility / organization (FAC###).
facility_name|Synthetic facility name.
facility_type|Hospital Outpatient, Clinic, Imaging Center, Reference Laboratory or PT Center.
place_of_service_code|CMS place-of-service code.
claim_form_type|Claim form family used by the facility.
city|City (synthetic).
state|US state (two-letter).
zip_code|Five-digit ZIP (synthetic).
facility_npi|Synthetic organization NPI (Luhn-valid, not a real NPI).
charge_multiplier|Facility chargemaster multiplier applied to procedure base charge.
is_simulated|1 = synthetic record. All records in the dataset are simulated.
provider_id|Key of the provider (PRV####).
provider_name|Synthetic provider name with credential.
provider_npi|Synthetic provider NPI (Luhn-valid, not a real NPI).
credential|Provider credential (MD, DO, NP, PA, DPT, PT, PsyD, LCSW, PhD, MLS).
years_experience|Years of experience.
employment_type|Employed, Contracted or Locum.
payer_id|Key of the payer (PAY##).
payer_name|Simulated payer name (suffix '(Simulated)').
payer_type|Medicare, Medicaid, Commercial or Self-Pay.
payer_group|Government, Commercial or Self-Pay grouping.
allowed_to_billed_ratio|ASSUMPTION: average allowed amount as a share of billed charges for this payer.
denial_risk_factor|ASSUMPTION: multiplier applied to rule-based denial probabilities (1.0 = baseline).
avg_adjudication_days|ASSUMPTION: mean days from payer submission to adjudication.
avg_payment_lag_days|ASSUMPTION: mean days from adjudication to remittance / payment date.
timely_filing_limit_days|ASSUMPTION: days from service date within which the claim must reach the payer.
prior_auth_policy_rate|ASSUMPTION: probability that a prior-auth-flagged service requires authorization at this payer.
requires_prior_auth_flag|1 if the payer has a prior authorization policy.
appeal_success_probability|ASSUMPTION: baseline probability that a level-1 appeal is overturned (scaled by denial code factor).
appeal_filing_window_days|ASSUMPTION: days from denial within which an appeal must be filed.
avg_appeal_decision_days|ASSUMPTION: mean days for the payer to decide an appeal.
clearinghouse_rejection_rate|ASSUMPTION: probability that the first clearinghouse submission is rejected.
payment_behavior|ASSUMPTION: Prompt, Standard or Slow payer.
pt_visit_limit_per_year|ASSUMPTION: physical therapy visits per calendar year before benefit-limit denials (CO-119).
sequestration_flag|1 if a 2% sequestration reduction applies to the insurance payment (Medicare).
patient_full_pay_probability|ASSUMPTION: probability that the patient pays the full balance after statement.
assumption_note|Reminder that payer parameters are synthetic assumptions, not industry statistics.
plan_id|Key of the insurance plan (PLN###).
plan_name|Plan name.
plan_type|HMO, PPO, EPO, HDHP, Original Medicare, Medicaid or Self-Pay.
copay_primary_care|Copay (USD) for a primary care visit line.
copay_specialist|Copay (USD) for a specialist / other visit line.
copay_emergency|Copay (USD) for an emergency department visit line.
coinsurance_rate|Coinsurance share of the allowed amount owed by the patient on non-copay lines (deductible effects are folded into this rate).
annual_deductible|Informational annual deductible; not separately modelled in line-level cost sharing.
out_of_pocket_max|Informational out-of-pocket maximum; not separately modelled.
procedure_code|CPT procedure code (paraphrased descriptor; CPT is a trademark of the AMA).
procedure_description|Abbreviated procedure descriptor.
code_type|Code system (CPT).
primary_specialty_id|Specialty that primarily performs the procedure.
service_type|Office Visit, Specialist Consultation, Diagnostic Test, Imaging, Laboratory Test, Emergency Service, Surgical Procedure or Physical Therapy.
base_charge|Chargemaster base charge (USD) per unit before facility multiplier.
typical_units_min|Minimum billed units.
typical_units_max|Maximum billed units.
prior_auth_commonly_required_flag|1 if the procedure is commonly subject to prior authorization.
modifier_rule|Modifier rule applied (GP, 26 at hospital, 25 with same-day procedure, RT/LT).
medical_necessity_risk_tier|Low / Medium / High risk of CO-50 medical necessity denial.
bundling_risk_tier|Low / Medium risk of CO-97 bundling denial.
is_em_code|1 if evaluation and management visit code.
diagnosis_code|ICD-10-CM diagnosis code.
diagnosis_description|ICD-10-CM descriptor.
icd_version|ICD version (ICD-10-CM).
clinical_category|Clinical grouping used to keep procedure-diagnosis combinations reasonable.
chronic_condition_flag|1 if the diagnosis represents a chronic condition.
relationship|Relationship type of the pair (Medically Reasonable).
patient_id|Key of the patient (PAT######).
date_of_birth|Synthetic date of birth.
sex|Sex (F / M).
preferred_language|Preferred language.
primary_payer_type|Payer type of the patient's primary coverage at registration.
registration_date|Date the patient was registered (on or before first eligibility check and encounter).
registration_channel|How the patient was registered.
coverage_id|Key of the coverage period (COV######).
member_id|Synthetic member ID (blank for self-pay).
group_number|Synthetic group number (commercial only).
subscriber_relationship|Relationship of patient to subscriber.
coverage_rank|1 = primary coverage (secondary coverage is not modelled).
effective_date|Coverage start date.
termination_date|Coverage end date; blank if still active.
coverage_status|Active or Terminated.
insurance_info_captured_flag|1 = insurance information captured at registration.
denial_code|Denial code such as CO-50 (group code + CARC).
denial_category|Business category of the denial.
denial_description|Paraphrased CARC description.
rarc_code|Illustrative RARC supplemental code; NONE where not applicable.
root_cause|Root cause of the denial.
responsible_party|Department / party responsible for prevention.
default_correctable_flag|1 if the denial is normally fixed with a corrected claim.
default_appeal_eligible_flag|1 if the denial can be appealed.
preventable_flag|1 if the denial is preventable by the provider organization.
appeal_success_factor|ASSUMPTION: multiplier on payer appeal success probability for this code.
generated_in_dataset_flag|1 if the code is generated in this dataset (0 = dictionary only).
carc_code|Claim adjustment reason code number.
group_code|Adjustment group code (CO, PR, OA, SP, WO).
adjustment_code|Adjustment code (group-CARC).
adjustment_category|Contractual, Other, Write-off or Patient Responsibility.
adjustment_description|Adjustment descriptor.
staff_id|Key of staff member (STF###).
staff_name|Synthetic staff name.
team|Revenue cycle team.
role|Staff role.
hire_year|Year of hire.
date_key|Integer date key YYYYMMDD.
full_date|Calendar date.
year|Calendar year.
quarter|Calendar quarter.
month|Calendar month number.
month_name|Month name.
year_month|YYYY-MM.
day_of_month|Day of month.
day_of_week|ISO weekday (1 = Monday).
day_name|Weekday name.
is_weekend|1 if Saturday or Sunday.
month_start_date|First day of the month.
month_end_date|Last day of the month.
claim_status_code|Key of claim status.
claim_status_name|Claim status name.
lifecycle_stage|Lifecycle stage grouping of the status.
stage_order|Sort order of the status in the lifecycle.
is_terminal_flag|1 for the terminal status (Closed).
encounter_id|Key of the encounter (ENC#######).
encounter_date|Date of service of the encounter.
encounter_type|Type of encounter derived from first service line.
encounter_status|Completed, Cancelled or No-Show (only Completed encounters generate claims).
visit_reason_category|Clinical category of the visit.
new_to_specialty_flag|1 if first encounter of the patient in this specialty within the dataset.
patient_age_at_encounter|Age in years at encounter.
eligibility_verified_flag|1 if coverage was verified active (or self-pay) after the final check.
claim_generated_flag|1 if the encounter produced a claim.
eligibility_check_id|Key of the eligibility check (ELG#######).
check_sequence|1 = initial check, 2 = re-check after registration correction.
check_date|Date the check was performed.
check_method|270/271 EDI, Payer Portal or Phone.
result_status|Active, Inactive, Member Not Found, Plan Mismatch or Self-Pay - No Coverage.
deductible_remaining|Informational remaining deductible returned by the check (USD).
response_seconds|Response time in seconds.
prior_auth_id|Key of the prior authorization (PA#######).
requested_date|Date authorization was requested; blank when not requested.
decision_date|Authorization decision date.
auth_status|Approved or Not Requested.
auth_number|Authorization number.
expiry_date|Authorization expiry date.
claim_id|Key of the claim (CLM#######).
claim_type|Professional (837P) or Institutional/Facility (837I).
claim_frequency_code|1 original claim, 7 replacement (corrected claim submitted).
claim_created_date|Date the claim was generated / charges posted to AR.
first_submission_date|First submission to the clearinghouse.
clearinghouse_accept_date|Date accepted by the clearinghouse.
payer_submission_date|Date forwarded to the payer.
first_adjudication_date|Date the payer adjudicated the claim.
first_remittance_date|Date of the first remittance / payment (ERA) for the claim.
first_insurance_payment_date|Posting date of the first positive insurance payment.
claim_closed_date|Date the claim closed (total AR zero and no further activity); blank if open.
claim_status|Latest lifecycle status name at data cut-off.
line_count|Number of service lines.
primary_diagnosis_code|Primary ICD-10-CM diagnosis.
diagnosis_code_2|Second diagnosis.
diagnosis_code_3|Third diagnosis.
diagnosis_code_4|Fourth diagnosis (may be an injected unrelated code on defective lines).
prior_auth_required_flag|1 if a service requires prior authorization at this payer.
prior_auth_number|Authorization number when obtained.
billed_amount|Billed charges (USD, gross).
allowed_amount|Allowed amount (USD) established by adjudication; 0 for lines not (yet) paid.
contractual_adjustment|Contractual adjustment (billed minus allowed) posted; positive reduces AR.
other_adjustment|Other adjustments (sequestration) posted.
denial_writeoff_amount|Denied billed amount written off after unsuccessful resolution.
patient_writeoff_amount|Patient balance written off (bad debt / small balance).
insurance_paid_amount|Gross insurance payments posted.
insurance_reversal_amount|Insurance payments reversed / recouped (positive magnitude).
patient_responsibility_amount|Net patient responsibility transferred from insurance AR (self-pay: allowed amount).
patient_paid_amount|Gross patient payments applied (copays and statement payments).
refund_amount|Refunds issued to patient (positive magnitude).
denied_amount|Billed amount of lines denied at initial adjudication (informational; not additive to billed).
outstanding_insurance_ar|Outstanding insurance AR at cut-off.
outstanding_patient_ar|Outstanding patient AR at cut-off (negative = credit balance awaiting refund).
outstanding_ar|Total outstanding AR = insurance AR + patient AR.
is_self_pay_flag|1 if claim is self-pay (no payer submission).
scrub_failed_flag|1 if the claim failed the internal scrubber at first pass.
clearinghouse_rejected_flag|1 if rejected by the clearinghouse on first submission.
first_pass_accepted_flag|1 if accepted by the clearinghouse on first submission.
payer_adjudicated_flag|1 if the payer adjudicated and remitted on the claim by cut-off.
clean_claim_flag|1 if adjudicated with no scrub failure, no rejection and no initial denial.
initial_denial_flag|1 if any line was denied at initial adjudication.
final_denial_flag|1 if any line ended as a denial write-off.
appeal_filed_flag|1 if any appeal was filed on the claim.
corrected_claim_flag|1 if a corrected (replacement) claim was submitted.
days_to_submit|Days from service date to first clearinghouse submission.
days_to_adjudicate|Days from payer submission to adjudication.
days_to_pay|Days from first submission to first insurance payment posting.
service_line_id|Key of the service line (SL########).
line_number|Line number within the claim.
service_date|Date of service.
modifier_1|Modifier billed on the line (blank when none or omitted in error).
units|Billed units.
diagnosis_pointer|Pointer (1-4) to the claim diagnosis supporting the line.
line_status|Latest line financial status.
synthetic_defect_label|SYNTHETIC GROUND TRUTH: injected coding defect (Missing Modifier, Dx-Procedure Mismatch). Not available in real data.
status_history_id|Key of the status event.
status_sequence|Order of the event within the claim.
status_date|Date of the status event.
previous_status_code|Status code of the previous event for the claim.
clearinghouse_event_id|Key of the clearinghouse event.
event_date|Event date.
event_type|Clearinghouse event type.
submission_number|Submission attempt number for the claim.
rejection_reason|Reason for clearinghouse rejection.
is_corrected_claim_flag|1 if the event relates to a corrected claim submission.
batch_id|Key of the payment batch (RBT######).
payment_date|Payment / EFT date (batch) or patient payment date.
payment_method|EFT, Check, card, cash or portal.
trace_number|Synthetic EFT trace number.
total_payment_amount|Net payment amount of the batch (sum of remittance payments).
remittance_count|Number of remittances in the batch.
claim_count|Number of claims in the batch.
remittance_id|Key of the remittance (RMT#######).
remittance_type|Initial Adjudication, Corrected Claim Adjudication, Appeal Payment, Payment Reversal, Corrected Payment, PR Correction.
claim_status_code|Status code on the remittance (Processed as Primary, with Denials, Denied, Reversal).
remit_date|ERA / payment date.
posting_date|Date the transaction was posted to the ledger.
total_billed_amount|Billed amount of lines adjudicated in the remittance.
total_allowed_amount|Allowed amount of paid lines.
contractual_adjustment_amount|Contractual adjustments on the remittance.
other_adjustment_amount|Other adjustments on the remittance.
patient_responsibility_amount|Patient responsibility on the remittance.
payment_amount|Signed payment amount on the remittance (reversals negative).
paid_line_count|Lines paid on the remittance.
denied_line_count|Lines denied on the remittance.
denial_id|Key of the denial (DEN#######).
denial_sequence|1 = initial denial, 2 = denial of the corrected claim.
parent_denial_id|Denial that this re-denial supersedes.
denial_date|Date the denial was received on the remittance.
denial_posting_date|Date the denial was posted.
expected_allowed_amount|Allowed amount expected had the line been paid.
expected_insurance_payment|Insurance payment expected had the line been paid.
correctable_flag|1 if correctable via corrected claim.
appeal_eligible_flag|1 if appealable.
resolution_status|Latest resolution status of the denial.
resolution_date|Date the denial reached its current terminal resolution (blank while open).
is_resolved_flag|1 if resolution is terminal.
recovery_amount|Insurance payment recovered after the denial.
written_off_amount|Billed amount written off for the denial.
days_to_resolution|Days from denial to resolution.
appeal_id|Key of the appeal (APL######).
appeal_level|1 or 2.
appeal_type|Written Appeal, Reconsideration, Peer-to-Peer Review or Second-Level Appeal.
appeal_reason|Reason / supporting documentation category.
appeal_submitted_date|Appeal submission date.
appeal_due_date|Last date to file under the payer appeal window.
filed_within_window_flag|1 if filed inside the window.
appeal_decision_date|Decision date; blank while pending.
appeal_status|Overturned, Upheld or Pending Review.
appeal_amount|Billed amount under appeal.
recovered_amount|Insurance payment recovered because of this appeal.
days_to_decision|Days from submission to decision.
assigned_staff_id|Staff member assigned.
patient_payment_id|Key of the patient payment / refund transaction (PPY########).
payment_type|POS Copay, Patient Payment or Patient Refund.
payment_amount_patient|Signed patient payment amount.
is_pos_collection_flag|1 for point-of-service copay (documented exception: cash received before claim exists).
application_status|Applied or Unapplied (POS cash awaiting adjudication).
unapplied_cash_id|Key of the unapplied cash record.
received_date|Date cash received.
applied_date|Date applied to patient responsibility.
unapplied_amount|Amount held as unapplied cash.
days_held|Days the cash was unapplied (to cut-off if still unapplied).
allocation_id|Key of the allocation (ALC########).
payment_source|Insurance ERA or Patient.
allocation_type|Insurance Payment, Insurance Reversal, Patient Payment, Patient Payment - POS Copay or Patient Refund.
allocated_amount|Signed amount allocated to the service line (reversals / refunds negative).
is_reversal_flag|1 for negative (reversal / refund) transactions.
pr_id|Key of the patient responsibility transfer.
transfer_date|Date of transfer to patient AR.
pr_type|Copay, Coinsurance or PR Recalculation.
pr_amount|Signed amount transferred insurance AR to patient AR (negative = reversal).
transfer_direction|Direction of the transfer.
adjustment_id|Key of the adjustment (ADJ########).
adjustment_date|Posting date of the adjustment.
adjustment_type|Contractual Adjustment, Sequestration, Self-Pay Discount, Denial Write-off, Bad Debt Write-off or Small Balance Write-off.
adjustment_amount|Adjustment amount (positive reduces AR).
snapshot_id|Key of the AR snapshot row.
snapshot_date|Month-end snapshot date.
patient_ar|Patient AR on the snapshot date.
total_ar|Insurance AR + patient AR on the snapshot date (always > 0 in snapshots).
ar_age_days|Days from claim creation (charge posting) to the snapshot date.
ar_aging_bucket|0-30, 31-60, 61-90, 91-120 or 120+ Days.
denial_status|No Denial, Open Denial, In Appeal or Denial Resolved as of snapshot.
follow_up_status|Follow-up bucket as of snapshot.
work_item_id|Key of the work item (WRK#######).
queue_name|Work queue.
activity_type|Activity performed.
priority|High, Medium or Low (by claim billed amount).
created_date|Work item creation date.
due_date|SLA due date.
completed_date|Completion date; blank if open.
work_status|Completed, Open or Escalated (open more than 45 days).
outcome|Outcome of the activity.
age_days|Days open (to cut-off) or days to complete.
sla_met_flag|1 if completed on or before due date.
backlog_flag|1 if still open at cut-off.
claim_billed_amount|Billed amount of the related claim.
"""
COLDEF = {}
for _l in _COL.strip().splitlines():
    k, v = _l.split('|', 1)
    COLDEF[k.strip()] = v.strip()

TABLE_OVERRIDE = {
    ('fact_clearinghouse_events', 'status_code'): 'Clearinghouse acknowledgement code (A1 received, A2 accepted, A3 returned unprocessable, FWD forwarded).',
    ('fact_patient_payments', 'payment_amount'): 'Signed patient cash amount (refunds negative).',
    ('fact_remittances', 'claim_status_code'): 'Claim status on the remittance (Processed as Primary, with Denials, Denied, Reversal, Reprocessed).',
    ('fact_unapplied_cash', 'status'): 'Applied or Unapplied at data cut-off.',
    ('fact_claims', 'claim_status'): 'Latest lifecycle status name at data cut-off.',
    ('fact_ar_snapshots', 'claim_status'): 'Claim lifecycle status as of the snapshot date.',
    ('fact_adjustments', 'adjustment_category'): 'Contractual, Other or Write-off.',
    ('fact_adjustments', 'adjustment_code'): 'Group-CARC code (CO-45, CO-253, SP-DISC, WO-BD, WO-SB or the denial code for denial write-offs).',
    ('dim_payer', 'payer_type'): 'Medicare, Medicaid, Commercial or Self-Pay.',
    ('fact_denials', 'group_code'): 'Adjustment group code (CO = contractual obligation).',
    ('fact_denials', 'payment_date'): '',
}
COLDEF['payment_amount_patient'] = COLDEF['payment_amount_patient']
COLDEF['payment_amount'] = 'Signed payment amount on the remittance (reversals negative) or patient cash amount (refunds negative).'


def coldef(table, col):
    return TABLE_OVERRIDE.get((table, col)) or COLDEF.get(col)
