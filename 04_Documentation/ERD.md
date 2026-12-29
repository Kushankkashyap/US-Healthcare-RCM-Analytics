# Entity Relationship Diagram and Relationship Documentation

The model is a **star / constellation schema**: conformed dimensions (patient, provider, payer, plan, facility, specialty, procedure, diagnosis, date, status, staff) surround fact tables that are linked through `claim_id` (claim grain) and `service_line_id` (service-line grain). Every relationship below is a physical foreign key in `03_SQL_Server/create_tables.sql` and is validated by `05_Validation`.

## 1. Core RCM lifecycle (Mermaid)

```mermaid
erDiagram
    dim_patient ||--o{ fact_encounters : "patient_id"
    dim_patient_coverage ||--o{ fact_encounters : "coverage_id"
    dim_provider ||--o{ fact_encounters : "provider_id"
    fact_encounters ||--o{ fact_eligibility_checks : "encounter_id"
    fact_encounters ||--o{ fact_claims : "encounter_id"
    dim_payer ||--o{ fact_claims : "payer_id"
    fact_claims ||--o{ fact_claim_service_lines : "claim_id"
    fact_claims ||--o{ fact_claim_status_history : "claim_id"
    fact_claims ||--o{ fact_clearinghouse_events : "claim_id"
    fact_remittance_batches ||--o{ fact_remittances : "batch_id"
    fact_claims ||--o{ fact_remittances : "claim_id"
    fact_claim_service_lines ||--o{ fact_denials : "service_line_id"
    fact_remittances ||--o{ fact_denials : "remittance_id"
    fact_denials ||--o{ fact_appeals : "denial_id"
    fact_remittances ||--o{ fact_payment_allocations : "remittance_id"
    fact_claim_service_lines ||--o{ fact_payment_allocations : "service_line_id"
    fact_patient_payments ||--o{ fact_payment_allocations : "patient_payment_id"
    fact_claim_service_lines ||--o{ fact_adjustments : "service_line_id"
    fact_denials ||--o{ fact_adjustments : "denial_id"
    fact_claim_service_lines ||--o{ fact_patient_responsibility : "service_line_id"
    fact_patient_payments ||--o{ fact_unapplied_cash : "patient_payment_id"
    fact_claims ||--o{ fact_ar_snapshots : "claim_id"
    fact_claims ||--o{ fact_work_queue : "claim_id"
    fact_claims ||--o{ fact_prior_authorizations : "claim_id"
    dim_procedure ||--o{ fact_claim_service_lines : "procedure_code"
    dim_denial_code ||--o{ fact_denials : "denial_code"
    dim_denial_code {
        string denial_code PK
    }
    dim_patient {
        string patient_id PK
    }
    dim_patient_coverage {
        string coverage_id PK
        string patient_id FK
        string payer_id FK
        string plan_id FK
    }
    dim_payer {
        string payer_id PK
    }
    dim_procedure {
        string procedure_code PK
        string primary_specialty_id FK
    }
    dim_provider {
        string provider_id PK
        string facility_id FK
        string specialty_id FK
    }
    fact_adjustments {
        string adjustment_id PK
        string claim_id FK
        string denial_id FK
        string remittance_id FK
        string service_line_id FK
    }
    fact_appeals {
        string appeal_id PK
        string assigned_staff_id FK
        string claim_id FK
        string denial_id FK
        string payer_id FK
    }
    fact_ar_snapshots {
        string snapshot_id PK
        string claim_id FK
        string payer_id FK
        string specialty_id FK
    }
    fact_claim_service_lines {
        string service_line_id PK
        string claim_id FK
        string diagnosis_code FK
        string procedure_code FK
    }
    fact_claim_status_history {
        string status_history_id PK
        string claim_id FK
        string claim_status_code FK
        string previous_status_code FK
    }
    fact_claims {
        string claim_id PK
        string coverage_id FK
        string encounter_id FK
        string facility_id FK
        string patient_id FK
    }
    fact_clearinghouse_events {
        string clearinghouse_event_id PK
        string claim_id FK
        string payer_id FK
    }
    fact_denials {
        string denial_id PK
        string claim_id FK
        string denial_code FK
        string parent_denial_id FK
        string payer_id FK
    }
    fact_eligibility_checks {
        string eligibility_check_id PK
        string coverage_id FK
        string encounter_id FK
        string patient_id FK
        string payer_id FK
    }
    fact_encounters {
        string encounter_id PK
        string coverage_id FK
        string facility_id FK
        string patient_id FK
        string provider_id FK
    }
    fact_patient_payments {
        string patient_payment_id PK
        string claim_id FK
        string patient_id FK
    }
    fact_patient_responsibility {
        string pr_id PK
        string claim_id FK
        string remittance_id FK
        string service_line_id FK
    }
    fact_payment_allocations {
        string allocation_id PK
        string claim_id FK
        string patient_payment_id FK
        string remittance_id FK
        string service_line_id FK
    }
    fact_prior_authorizations {
        string prior_auth_id PK
        string claim_id FK
        string encounter_id FK
        string patient_id FK
        string payer_id FK
    }
    fact_remittance_batches {
        string batch_id PK
        string payer_id FK
    }
    fact_remittances {
        string remittance_id PK
        string batch_id FK
        string claim_id FK
        string payer_id FK
    }
    fact_unapplied_cash {
        string unapplied_cash_id PK
        string claim_id FK
        string encounter_id FK
        string patient_payment_id FK
    }
    fact_work_queue {
        string work_item_id PK
        string assigned_staff_id FK
        string claim_id FK
        string denial_id FK
        string payer_id FK
    }
```

## 2. Dimension relationships (Mermaid)

```mermaid
erDiagram
    dim_specialty ||--o{ dim_provider : "specialty_id"
    dim_facility ||--o{ dim_provider : "facility_id"
    dim_payer ||--o{ dim_insurance_plan : "payer_id"
    dim_insurance_plan ||--o{ dim_patient_coverage : "plan_id"
    dim_patient ||--o{ dim_patient_coverage : "patient_id"
    dim_specialty ||--o{ dim_procedure : "primary_specialty_id"
    dim_procedure ||--o{ bridge_procedure_diagnosis : "procedure_code"
    dim_diagnosis ||--o{ bridge_procedure_diagnosis : "diagnosis_code"
    dim_claim_status ||--o{ fact_claim_status_history : "claim_status_code"
    dim_staff ||--o{ fact_work_queue : "assigned_staff_id"
    dim_staff ||--o{ fact_appeals : "assigned_staff_id"
```

## 3. Complete foreign-key list and cardinality

| Child table | Child column | Parent table | Parent column | Cardinality | Nullable FK |
|---|---|---|---|---|---|
| dim_provider | specialty_id | dim_specialty | specialty_id | many-to-one (parent 1 : child 0..n) | N |
| dim_provider | facility_id | dim_facility | facility_id | many-to-one (parent 1 : child 0..n) | N |
| dim_insurance_plan | payer_id | dim_payer | payer_id | many-to-one (parent 1 : child 0..n) | N |
| dim_procedure | primary_specialty_id | dim_specialty | specialty_id | many-to-one (parent 1 : child 0..n) | N |
| bridge_procedure_diagnosis | procedure_code | dim_procedure | procedure_code | many-to-one (parent 1 : child 0..n) | N |
| bridge_procedure_diagnosis | diagnosis_code | dim_diagnosis | diagnosis_code | many-to-one (parent 1 : child 0..n) | N |
| dim_patient_coverage | patient_id | dim_patient | patient_id | many-to-one (parent 1 : child 0..n) | N |
| dim_patient_coverage | plan_id | dim_insurance_plan | plan_id | many-to-one (parent 1 : child 0..n) | N |
| dim_patient_coverage | payer_id | dim_payer | payer_id | many-to-one (parent 1 : child 0..n) | N |
| fact_encounters | patient_id | dim_patient | patient_id | many-to-one (parent 1 : child 0..n) | N |
| fact_encounters | coverage_id | dim_patient_coverage | coverage_id | many-to-one (parent 1 : child 0..n) | N |
| fact_encounters | provider_id | dim_provider | provider_id | many-to-one (parent 1 : child 0..n) | N |
| fact_encounters | facility_id | dim_facility | facility_id | many-to-one (parent 1 : child 0..n) | N |
| fact_encounters | specialty_id | dim_specialty | specialty_id | many-to-one (parent 1 : child 0..n) | N |
| fact_eligibility_checks | encounter_id | fact_encounters | encounter_id | many-to-one (parent 1 : child 0..n) | N |
| fact_eligibility_checks | patient_id | dim_patient | patient_id | many-to-one (parent 1 : child 0..n) | N |
| fact_eligibility_checks | coverage_id | dim_patient_coverage | coverage_id | many-to-one (parent 1 : child 0..n) | N |
| fact_eligibility_checks | payer_id | dim_payer | payer_id | many-to-one (parent 1 : child 0..n) | N |
| fact_prior_authorizations | encounter_id | fact_encounters | encounter_id | many-to-one (parent 1 : child 0..n) | N |
| fact_prior_authorizations | claim_id | fact_claims | claim_id | many-to-one (parent 1 : child 0..n) | N |
| fact_prior_authorizations | patient_id | dim_patient | patient_id | many-to-one (parent 1 : child 0..n) | N |
| fact_prior_authorizations | payer_id | dim_payer | payer_id | many-to-one (parent 1 : child 0..n) | N |
| fact_claims | encounter_id | fact_encounters | encounter_id | many-to-one (parent 1 : child 0..n) | N |
| fact_claims | patient_id | dim_patient | patient_id | many-to-one (parent 1 : child 0..n) | N |
| fact_claims | payer_id | dim_payer | payer_id | many-to-one (parent 1 : child 0..n) | N |
| fact_claims | plan_id | dim_insurance_plan | plan_id | many-to-one (parent 1 : child 0..n) | N |
| fact_claims | coverage_id | dim_patient_coverage | coverage_id | many-to-one (parent 1 : child 0..n) | N |
| fact_claims | provider_id | dim_provider | provider_id | many-to-one (parent 1 : child 0..n) | N |
| fact_claims | facility_id | dim_facility | facility_id | many-to-one (parent 1 : child 0..n) | N |
| fact_claims | specialty_id | dim_specialty | specialty_id | many-to-one (parent 1 : child 0..n) | N |
| fact_claims | primary_diagnosis_code | dim_diagnosis | diagnosis_code | many-to-one (parent 1 : child 0..n) | N |
| fact_claim_service_lines | claim_id | fact_claims | claim_id | many-to-one (parent 1 : child 0..n) | N |
| fact_claim_service_lines | procedure_code | dim_procedure | procedure_code | many-to-one (parent 1 : child 0..n) | N |
| fact_claim_service_lines | diagnosis_code | dim_diagnosis | diagnosis_code | many-to-one (parent 1 : child 0..n) | N |
| fact_claim_status_history | claim_id | fact_claims | claim_id | many-to-one (parent 1 : child 0..n) | N |
| fact_claim_status_history | claim_status_code | dim_claim_status | claim_status_code | many-to-one (parent 1 : child 0..n) | N |
| fact_claim_status_history | previous_status_code | dim_claim_status | claim_status_code | many-to-one (parent 1 : child 0..n) | Y |
| fact_clearinghouse_events | claim_id | fact_claims | claim_id | many-to-one (parent 1 : child 0..n) | N |
| fact_clearinghouse_events | payer_id | dim_payer | payer_id | many-to-one (parent 1 : child 0..n) | N |
| fact_remittance_batches | payer_id | dim_payer | payer_id | many-to-one (parent 1 : child 0..n) | N |
| fact_remittances | batch_id | fact_remittance_batches | batch_id | many-to-one (parent 1 : child 0..n) | N |
| fact_remittances | claim_id | fact_claims | claim_id | many-to-one (parent 1 : child 0..n) | N |
| fact_remittances | payer_id | dim_payer | payer_id | many-to-one (parent 1 : child 0..n) | N |
| fact_denials | claim_id | fact_claims | claim_id | many-to-one (parent 1 : child 0..n) | N |
| fact_denials | service_line_id | fact_claim_service_lines | service_line_id | many-to-one (parent 1 : child 0..n) | N |
| fact_denials | remittance_id | fact_remittances | remittance_id | many-to-one (parent 1 : child 0..n) | N |
| fact_denials | payer_id | dim_payer | payer_id | many-to-one (parent 1 : child 0..n) | N |
| fact_denials | specialty_id | dim_specialty | specialty_id | many-to-one (parent 1 : child 0..n) | N |
| fact_denials | procedure_code | dim_procedure | procedure_code | many-to-one (parent 1 : child 0..n) | N |
| fact_denials | parent_denial_id | fact_denials | denial_id | many-to-one (parent 1 : child 0..n) | Y |
| fact_denials | denial_code | dim_denial_code | denial_code | many-to-one (parent 1 : child 0..n) | N |
| fact_appeals | denial_id | fact_denials | denial_id | many-to-one (parent 1 : child 0..n) | N |
| fact_appeals | claim_id | fact_claims | claim_id | many-to-one (parent 1 : child 0..n) | N |
| fact_appeals | service_line_id | fact_claim_service_lines | service_line_id | many-to-one (parent 1 : child 0..n) | N |
| fact_appeals | payer_id | dim_payer | payer_id | many-to-one (parent 1 : child 0..n) | N |
| fact_appeals | assigned_staff_id | dim_staff | staff_id | many-to-one (parent 1 : child 0..n) | N |
| fact_patient_payments | claim_id | fact_claims | claim_id | many-to-one (parent 1 : child 0..n) | N |
| fact_patient_payments | patient_id | dim_patient | patient_id | many-to-one (parent 1 : child 0..n) | N |
| fact_unapplied_cash | patient_payment_id | fact_patient_payments | patient_payment_id | many-to-one (parent 1 : child 0..n) | N |
| fact_unapplied_cash | claim_id | fact_claims | claim_id | many-to-one (parent 1 : child 0..n) | N |
| fact_unapplied_cash | encounter_id | fact_encounters | encounter_id | many-to-one (parent 1 : child 0..n) | N |
| fact_payment_allocations | remittance_id | fact_remittances | remittance_id | many-to-one (parent 1 : child 0..n) | Y |
| fact_payment_allocations | patient_payment_id | fact_patient_payments | patient_payment_id | many-to-one (parent 1 : child 0..n) | Y |
| fact_payment_allocations | claim_id | fact_claims | claim_id | many-to-one (parent 1 : child 0..n) | N |
| fact_payment_allocations | service_line_id | fact_claim_service_lines | service_line_id | many-to-one (parent 1 : child 0..n) | N |
| fact_patient_responsibility | claim_id | fact_claims | claim_id | many-to-one (parent 1 : child 0..n) | N |
| fact_patient_responsibility | service_line_id | fact_claim_service_lines | service_line_id | many-to-one (parent 1 : child 0..n) | N |
| fact_patient_responsibility | remittance_id | fact_remittances | remittance_id | many-to-one (parent 1 : child 0..n) | N |
| fact_adjustments | claim_id | fact_claims | claim_id | many-to-one (parent 1 : child 0..n) | N |
| fact_adjustments | service_line_id | fact_claim_service_lines | service_line_id | many-to-one (parent 1 : child 0..n) | N |
| fact_adjustments | remittance_id | fact_remittances | remittance_id | many-to-one (parent 1 : child 0..n) | Y |
| fact_adjustments | denial_id | fact_denials | denial_id | many-to-one (parent 1 : child 0..n) | Y |
| fact_ar_snapshots | claim_id | fact_claims | claim_id | many-to-one (parent 1 : child 0..n) | N |
| fact_ar_snapshots | payer_id | dim_payer | payer_id | many-to-one (parent 1 : child 0..n) | N |
| fact_ar_snapshots | specialty_id | dim_specialty | specialty_id | many-to-one (parent 1 : child 0..n) | N |
| fact_work_queue | claim_id | fact_claims | claim_id | many-to-one (parent 1 : child 0..n) | N |
| fact_work_queue | service_line_id | fact_claim_service_lines | service_line_id | many-to-one (parent 1 : child 0..n) | Y |
| fact_work_queue | denial_id | fact_denials | denial_id | many-to-one (parent 1 : child 0..n) | Y |
| fact_work_queue | payer_id | dim_payer | payer_id | many-to-one (parent 1 : child 0..n) | N |
| fact_work_queue | assigned_staff_id | dim_staff | staff_id | many-to-one (parent 1 : child 0..n) | N |

## 4. Key relationship rules

- **One claim -> many service lines, status events, clearinghouse events, remittances, denials (via lines), appeals (via denials), allocations, adjustments, work items.** Each is a separate fact table at its own grain; no many-to-many relationship is physically modelled.
- **One remittance batch -> many remittances (claims).** `fact_remittance_batches` is the payer payment / EFT header; `fact_remittances` is the claim-level ERA record. A remittance belongs to exactly one claim and one batch, so the many-to-many "remittance <-> claims" is resolved without a bridge.
- **One payment -> many service lines.** `fact_payment_allocations` is the bridge between remittances / patient payments and service lines (one row per source per line, signed).
- **Procedure <-> diagnosis** is the only many-to-many in the model and is resolved by `bridge_procedure_diagnosis` (used for validation of reasonable code pairs).
- **Patient responsibility** moves between insurance AR and patient AR only through `fact_patient_responsibility` (explicit transfers, never payments).
- **Denials re-denied after a corrected claim** link to the earlier denial through `parent_denial_id` (self-reference, `denial_sequence` = 2).
- A claim has exactly one coverage in force on the service date (`fact_claims.coverage_id` -> `dim_patient_coverage`), whose payer must equal `fact_claims.payer_id` (validated).

## 5. Power BI modelling guidance

- Relate every fact to its dimensions with single-direction, one-to-many relationships (dimension filters fact).
- Relate facts to each other through `fact_claims` (claim_id) or `fact_claim_service_lines` (service_line_id) as conformed hubs; avoid direct fact-to-fact relationships in the same filter path.
- For a full semantic model, treat service, denial, remittance, and snapshot dates as separate roles. Use role-playing date dimensions or inactive relationships with `USERELATIONSHIP` where a report requires those date perspectives.
- In the current four-page Power BI report, the active Year slicer represents `STG_CLAIMS[SERVICE_DATE]`. No active `DIM_DATE` relationship is applied to `STG_AR_SNAPSHOTS[SNAPSHOT_DATE]`, so the latest AR snapshot remains the 31 March 2026 point-in-time balance when the service year changes. This is intentional; add a separate snapshot-date dimension only if snapshot-year filtering is required.
- Snapshot measures (`fact_ar_snapshots`) must be evaluated on a single `snapshot_date` (semi-additive: use `LASTDATE` / the latest snapshot in context).
- Signed tables (`fact_payment_allocations.allocated_amount`, `fact_patient_responsibility.pr_amount`, `fact_remittances.payment_amount`) can be summed directly for net amounts.