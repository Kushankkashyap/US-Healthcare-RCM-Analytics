/* ============================================================================================
   US Healthcare RCM Analytics - sample analytical queries (T-SQL, SQL Server 2017+)
   Run after create_tables.sql + load_data.sql. All data are synthetic.
   Conventions: money columns are USD; unsigned columns hold magnitudes; fact_payment_allocations,
   fact_patient_responsibility and fact_remittances.payment_amount are signed.
   Each query is labelled with the KPI it implements (see 04_Documentation/KPI_definitions.md).
   ============================================================================================ */
USE RCM_Analytics;
GO

-- Q01 REVENUE: billed, allowed, payments, net collections, collection rate, outstanding AR, patient responsibility
SELECT
    SUM(billed_amount)                                                                   AS total_billed_charges,
    SUM(allowed_amount)                                                                  AS total_allowed_amount,
    SUM(insurance_paid_amount + patient_paid_amount)                                     AS gross_payments,
    SUM(insurance_paid_amount - insurance_reversal_amount + patient_paid_amount - refund_amount) AS net_collections,
    CAST(SUM(insurance_paid_amount - insurance_reversal_amount + patient_paid_amount - refund_amount) AS DECIMAL(18,2))
        / NULLIF(SUM(billed_amount - contractual_adjustment - other_adjustment), 0)       AS net_collection_rate,
    SUM(outstanding_ar)                                                                  AS outstanding_ar,
    SUM(patient_responsibility_amount)                                                   AS patient_responsibility
FROM fact_claims;
GO

-- Q02 REVENUE LEAKAGE: denial write-offs (valued at expected allowed) + patient bad debt / small-balance write-offs
WITH denial_leak AS (
    SELECT SUM(expected_allowed_amount) AS amt FROM fact_denials WHERE resolution_status = 'Written Off'
), patient_leak AS (
    SELECT SUM(adjustment_amount) AS amt FROM fact_adjustments WHERE adjustment_type IN ('Bad Debt Write-off', 'Small Balance Write-off')
)
SELECT d.amt AS denial_leakage, p.amt AS patient_write_off_leakage, d.amt + p.amt AS revenue_leakage
FROM denial_leak d CROSS JOIN patient_leak p;
GO

-- Q03 NET COLLECTION RATE BY PAYER (service-month cohort can be added with a WHERE on service_date)
SELECT p.payer_name, p.payer_type,
       SUM(c.billed_amount)                                                            AS billed,
       SUM(c.insurance_paid_amount - c.insurance_reversal_amount + c.patient_paid_amount - c.refund_amount) AS net_collections,
       CAST(SUM(c.insurance_paid_amount - c.insurance_reversal_amount + c.patient_paid_amount - c.refund_amount) AS DECIMAL(18,2))
         / NULLIF(SUM(c.billed_amount - c.contractual_adjustment - c.other_adjustment), 0) AS net_collection_rate,
       SUM(c.outstanding_ar)                                                           AS outstanding_ar
FROM fact_claims c JOIN dim_payer p ON p.payer_id = c.payer_id
WHERE c.is_self_pay_flag = 0
GROUP BY p.payer_name, p.payer_type
ORDER BY net_collection_rate DESC;
GO

-- Q04 INITIAL & FINAL DENIAL RATE (claim grain, payer-adjudicated claims only)
SELECT COUNT(*) AS adjudicated_claims,
       SUM(initial_denial_flag) AS claims_initially_denied,
       CAST(SUM(initial_denial_flag) AS DECIMAL(18,4)) / COUNT(*) AS initial_denial_rate,
       SUM(final_denial_flag)   AS claims_finally_denied,
       CAST(SUM(final_denial_flag)   AS DECIMAL(18,4)) / COUNT(*) AS final_denial_rate
FROM fact_claims
WHERE payer_adjudicated_flag = 1;
GO

-- Q05 DENIAL RATE BY PAYER
SELECT p.payer_name, COUNT(*) AS adjudicated_claims, SUM(c.initial_denial_flag) AS denied_claims,
       CAST(SUM(c.initial_denial_flag) AS DECIMAL(18,4)) / COUNT(*) AS initial_denial_rate,
       CAST(SUM(c.final_denial_flag)   AS DECIMAL(18,4)) / COUNT(*) AS final_denial_rate
FROM fact_claims c JOIN dim_payer p ON p.payer_id = c.payer_id
WHERE c.payer_adjudicated_flag = 1
GROUP BY p.payer_name
ORDER BY initial_denial_rate DESC;
GO

-- Q06 DENIAL RATE BY SPECIALTY
SELECT s.specialty_name, COUNT(*) AS adjudicated_claims, SUM(c.initial_denial_flag) AS denied_claims,
       CAST(SUM(c.initial_denial_flag) AS DECIMAL(18,4)) / COUNT(*) AS initial_denial_rate
FROM fact_claims c JOIN dim_specialty s ON s.specialty_id = c.specialty_id
WHERE c.payer_adjudicated_flag = 1
GROUP BY s.specialty_name
ORDER BY initial_denial_rate DESC;
GO

-- Q07 TOP DENIAL REASONS with share of denied dollars (initial denials only, to avoid double counting re-denials)
SELECT TOP 10 d.denial_code, d.denial_description, d.root_cause, COUNT(*) AS denied_lines, SUM(d.denied_amount) AS denied_amount,
       CAST(SUM(d.denied_amount) * 100.0 / SUM(SUM(d.denied_amount)) OVER () AS DECIMAL(9,2)) AS pct_of_denied_amount
FROM fact_denials d
WHERE d.denial_sequence = 1
GROUP BY d.denial_code, d.denial_description, d.root_cause
ORDER BY denied_amount DESC;
GO

-- Q08 PREVENTABLE DENIAL RATE and DENIAL AMOUNT
SELECT SUM(denied_amount) AS initial_denied_amount,
       SUM(CASE WHEN preventable_flag = 1 THEN denied_amount ELSE 0 END) AS preventable_denied_amount,
       CAST(SUM(preventable_flag) AS DECIMAL(18,4)) / COUNT(*) AS preventable_denial_rate
FROM fact_denials
WHERE denial_sequence = 1;
GO

-- Q09 APPEAL SUCCESS RATE (overturned / decided) overall and by payer
SELECT p.payer_name, COUNT(*) AS appeals_filed,
       SUM(CASE WHEN a.appeal_status IN ('Overturned','Upheld') THEN 1 ELSE 0 END) AS decided,
       SUM(CASE WHEN a.appeal_status = 'Overturned' THEN 1 ELSE 0 END) AS overturned,
       CAST(SUM(CASE WHEN a.appeal_status = 'Overturned' THEN 1 ELSE 0 END) AS DECIMAL(18,4))
         / NULLIF(SUM(CASE WHEN a.appeal_status IN ('Overturned','Upheld') THEN 1 ELSE 0 END), 0) AS appeal_success_rate,
       SUM(a.recovered_amount) AS recovered_amount
FROM fact_appeals a JOIN dim_payer p ON p.payer_id = a.payer_id
GROUP BY p.payer_name
ORDER BY appeal_success_rate DESC;
GO

-- Q10 DENIAL RECOVERY RATE (insurance cash recovered / insurance payment expected on initially denied lines)
SELECT SUM(recovery_amount) AS recovered_insurance_payments,
       SUM(expected_insurance_payment) AS expected_insurance_payments,
       CAST(SUM(recovery_amount) AS DECIMAL(18,2)) / NULLIF(SUM(expected_insurance_payment), 0) AS denial_recovery_rate
FROM fact_denials
WHERE denial_sequence = 1;
GO

-- Q11 CLEAN CLAIM RATE, FIRST PASS ACCEPTANCE RATE, CLAIM REJECTION RATE
SELECT CAST(SUM(CASE WHEN payer_adjudicated_flag = 1 THEN clean_claim_flag ELSE 0 END) AS DECIMAL(18,4))
         / NULLIF(SUM(payer_adjudicated_flag), 0)                                             AS clean_claim_rate,
       CAST(SUM(first_pass_accepted_flag) AS DECIMAL(18,4)) / NULLIF(SUM(CASE WHEN first_submission_date IS NOT NULL THEN 1 ELSE 0 END), 0) AS first_pass_acceptance_rate,
       CAST(SUM(clearinghouse_rejected_flag) AS DECIMAL(18,4)) / NULLIF(SUM(CASE WHEN first_submission_date IS NOT NULL THEN 1 ELSE 0 END), 0) AS claim_rejection_rate
FROM fact_claims
WHERE is_self_pay_flag = 0;
GO

-- Q12 AVERAGE DAYS TO SUBMIT / ADJUDICATE / PAY (by payer)
SELECT p.payer_name, AVG(CAST(c.days_to_submit AS DECIMAL(9,2))) AS avg_days_to_submit,
       AVG(CAST(c.days_to_adjudicate AS DECIMAL(9,2))) AS avg_days_to_adjudicate,
       AVG(CAST(c.days_to_pay AS DECIMAL(9,2))) AS avg_days_to_pay
FROM fact_claims c JOIN dim_payer p ON p.payer_id = c.payer_id
WHERE c.is_self_pay_flag = 0
GROUP BY p.payer_name
ORDER BY avg_days_to_pay;
GO

-- Q13 DAYS IN AR by month-end snapshot = ending AR / average daily charges of the trailing 90 days
WITH snap AS (
    SELECT snapshot_date, SUM(total_ar) AS ending_ar
    FROM fact_ar_snapshots
    GROUP BY snapshot_date
)
SELECT s.snapshot_date, s.ending_ar, c.billed_trailing_90d,
       CAST(s.ending_ar / NULLIF(c.billed_trailing_90d / 90.0, 0) AS DECIMAL(9,1)) AS days_in_ar
FROM snap s
CROSS APPLY (
    SELECT SUM(c.billed_amount) AS billed_trailing_90d
    FROM fact_claims c
    WHERE c.claim_created_date > DATEADD(day, -90, s.snapshot_date)
      AND c.claim_created_date <= s.snapshot_date
) c
ORDER BY s.snapshot_date
OPTION (MAXDOP 1, LOOP JOIN, MAX_GRANT_PERCENT = 2.5);
GO

-- Q14 AR AGING DISTRIBUTION at the latest snapshot, by payer type
SELECT p.payer_type, s.ar_aging_bucket, COUNT(*) AS claims, SUM(s.total_ar) AS total_ar,
       SUM(s.outstanding_insurance_ar) AS insurance_ar, SUM(s.patient_ar) AS patient_ar
FROM fact_ar_snapshots s JOIN dim_payer p ON p.payer_id = s.payer_id
WHERE s.snapshot_date = (SELECT MAX(snapshot_date) FROM fact_ar_snapshots)
GROUP BY p.payer_type, s.ar_aging_bucket
ORDER BY p.payer_type, s.ar_aging_bucket
OPTION (MAXDOP 1, LOOP JOIN, MAX_GRANT_PERCENT = 2.5);
GO

-- Q15 CLAIMS PENDING (payer-bound claims without a remittance at cut-off) and WORK QUEUE BACKLOG
SELECT 'Claims pending adjudication' AS metric, COUNT(*) AS value
FROM fact_claims WHERE is_self_pay_flag = 0 AND payer_adjudicated_flag = 0
UNION ALL
SELECT CONCAT('Work queue backlog - ', queue_name), COUNT(*)
FROM fact_work_queue WHERE backlog_flag = 1
GROUP BY queue_name;
GO

-- Q16 PAYER SCORECARD with window functions (rank by denial rate and by days to pay)
WITH x AS (
    SELECT p.payer_name,
           COUNT(*) AS claims,
           CAST(SUM(c.initial_denial_flag) AS DECIMAL(18,4)) / NULLIF(SUM(c.payer_adjudicated_flag), 0) AS denial_rate,
           AVG(CAST(c.days_to_pay AS DECIMAL(9,2))) AS avg_days_to_pay,
           SUM(c.outstanding_ar) AS outstanding_ar
    FROM fact_claims c JOIN dim_payer p ON p.payer_id = c.payer_id
    WHERE c.is_self_pay_flag = 0
    GROUP BY p.payer_name
)
SELECT payer_name, claims, denial_rate, avg_days_to_pay, outstanding_ar,
       RANK() OVER (ORDER BY denial_rate DESC)   AS denial_rank,
       RANK() OVER (ORDER BY avg_days_to_pay DESC) AS slow_pay_rank
FROM x
ORDER BY denial_rank;
GO

-- Q17 MONTHLY TREND by service month with 3-month moving average of collection rate
WITH m AS (
    SELECT DATEFROMPARTS(YEAR(c.service_date), MONTH(c.service_date), 1) AS service_month,
           SUM(c.billed_amount) AS billed,
           SUM(c.insurance_paid_amount - c.insurance_reversal_amount + c.patient_paid_amount - c.refund_amount) AS net_collections,
           SUM(c.billed_amount - c.contractual_adjustment - c.other_adjustment) AS collectible
    FROM fact_claims c
    GROUP BY DATEFROMPARTS(YEAR(c.service_date), MONTH(c.service_date), 1)
)
SELECT CONVERT(CHAR(7), service_month, 126) AS service_month, billed, net_collections,
       CAST(net_collections / NULLIF(collectible, 0) AS DECIMAL(9,4)) AS net_collection_rate,
       CAST(AVG(net_collections / NULLIF(collectible, 0)) OVER (ORDER BY service_month ROWS BETWEEN 2 PRECEDING AND CURRENT ROW) AS DECIMAL(9,4)) AS rate_3m_avg
FROM m
ORDER BY service_month
OPTION (MAXDOP 1, MAX_GRANT_PERCENT = 2.5);
GO

-- Q18 DENIAL LIFECYCLE FUNNEL: denial -> corrected claim / appeal -> recovered / written off / open
SELECT resolution_status, COUNT(*) AS denials, SUM(denied_amount) AS denied_amount, SUM(recovery_amount) AS recovered, SUM(written_off_amount) AS written_off
FROM fact_denials
GROUP BY resolution_status
ORDER BY denials DESC;
GO

-- Q19 RECONCILIATION: claim-level financials equal service-line sums (expect zero rows)
SELECT c.claim_id, c.billed_amount, l.line_billed, c.outstanding_ar, l.line_outstanding
FROM fact_claims c
OUTER APPLY (
    SELECT SUM(s.billed_amount) AS line_billed, SUM(s.outstanding_ar) AS line_outstanding
    FROM fact_claim_service_lines s
    WHERE s.claim_id = c.claim_id
) l
WHERE ABS(c.billed_amount - COALESCE(l.line_billed, 0)) > 0.005
   OR ABS(c.outstanding_ar - COALESCE(l.line_outstanding, 0)) > 0.005
OPTION (MAXDOP 1, LOOP JOIN, MAX_GRANT_PERCENT = 2.5);
GO

-- Q20 RECONCILIATION: remittance payment equals the sum of its allocations (expect zero rows)
SELECT r.remittance_id, r.payment_amount, a.allocated
FROM fact_remittances r
LEFT JOIN (SELECT remittance_id, SUM(allocated_amount) AS allocated FROM fact_payment_allocations WHERE remittance_id IS NOT NULL GROUP BY remittance_id) a ON a.remittance_id = r.remittance_id
WHERE ABS(r.payment_amount - COALESCE(a.allocated, 0)) > 0.005
OPTION (MAXDOP 1, MAX_GRANT_PERCENT = 2.5);
GO

-- Q21 RECONCILIATION: AR roll-forward - ledger balance of every claim at cut-off equals fact_claims.outstanding_ar (expect zero rows)
WITH ledger AS (
    SELECT claim_id, SUM(amt) AS ar FROM (
        SELECT l.claim_id, l.billed_amount AS amt FROM fact_claim_service_lines l
        UNION ALL SELECT claim_id, -adjustment_amount FROM fact_adjustments
        UNION ALL SELECT claim_id, -allocated_amount FROM fact_payment_allocations
    ) t GROUP BY claim_id
)
SELECT c.claim_id, c.outstanding_ar, g.ar
FROM fact_claims c JOIN ledger g ON g.claim_id = c.claim_id
WHERE ABS(c.outstanding_ar - g.ar) > 0.005
OPTION (MAXDOP 1, MAX_GRANT_PERCENT = 2.5);
GO

-- Q22 ROOT-CAUSE ANALYSIS: denial rate by modifier / diagnosis defects (uses the synthetic ground-truth label for model training)
SELECT COALESCE(NULLIF(l.synthetic_defect_label, ''), 'No injected defect') AS defect_label, COUNT(*) AS lines,
       SUM(l.initial_denial_flag) AS denied_lines,
       CAST(SUM(l.initial_denial_flag) AS DECIMAL(18,4)) / COUNT(*) AS line_denial_rate
FROM fact_claim_service_lines l JOIN fact_claims c ON c.claim_id = l.claim_id
WHERE c.payer_adjudicated_flag = 1
GROUP BY COALESCE(NULLIF(l.synthetic_defect_label, ''), 'No injected defect')
ORDER BY line_denial_rate DESC;
GO
