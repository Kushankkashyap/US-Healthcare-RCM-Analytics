"""
validate_rcm_dataset.py - independent validation of the generated RCM dataset.
Reads ONLY the CSV files (no generator state) and writes:
  05_Validation/data_quality_report.csv, reconciliation_report.csv, validation_summary.md
Usage: python validate_rcm_dataset.py [source_dir] [validation_dir]
Exit code 1 if any CRITICAL check fails.
"""
import os
import sys
import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import schema_metadata as SM

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, '..', '01_Source_Data')
OUT = sys.argv[2] if len(sys.argv) > 2 else os.path.join(HERE, '..', '05_Validation')
os.makedirs(OUT, exist_ok=True)
CUTOFF = '2026-03-31'
MIN_ROWS = {'dim_patient': 25000, 'fact_encounters': 120000, 'fact_claims': 100000, 'fact_claim_service_lines': 200000, 'dim_provider': 500, 'dim_facility': 100,
            'dim_payer': 10, 'fact_eligibility_checks': 120000, 'fact_claim_status_history': 250000, 'fact_clearinghouse_events': 100000, 'fact_denials': 20000,
            'fact_remittances': 75000, 'fact_payment_allocations': 150000, 'fact_adjustments': 50000, 'fact_appeals': 10000, 'fact_ar_snapshots': 300000,
            'fact_work_queue': 50000}
checks, recon = [], []
cache = {}


def rd(name):
    if name not in cache:
        cache[name] = pd.read_csv(os.path.join(SRC, name + '.csv'), low_memory=False, keep_default_na=False, na_values=[''])
    return cache[name]


def drop(name):
    cache.pop(name, None)


def chk(cat, name, table, failed, total, sev='Critical', details=''):
    checks.append(dict(check_id=f'DQ{len(checks) + 1:03d}', category=cat, check_name=name, table_name=table, rows_checked=int(total), rows_failed=int(failed),
                       severity=sev, status='PASS' if failed == 0 else ('FAIL' if sev == 'Critical' else 'WARN'), details=details))


def rec(name, grain, tested, mismatches, expected=None, actual=None, expl=''):
    diff = None if expected is None else round(float(actual) - float(expected), 2)
    recon.append(dict(test_id=f'FR{len(recon) + 1:03d}', test_name=name, grain=grain, rows_tested=int(tested), mismatch_count=int(mismatches),
                      expected_total=None if expected is None else round(float(expected), 2), actual_total=None if actual is None else round(float(actual), 2),
                      difference=diff, status='PASS' if mismatches == 0 else 'FAIL', explanation=expl))


C = lambda s: np.round(s.astype('float64') * 100).astype('int64')


def viol(df, a, b):
    """count rows where a > b (ISO date strings), both non-null"""
    m = df[a].notna() & df[b].notna()
    return int((df.loc[m, a] > df.loc[m, b]).sum())


# ---------------------------------------------------------------------------------------------------- 1. volumes
counts = {}
for name in SM.T:
    counts[name] = len(rd(name))
for name, mn in MIN_ROWS.items():
    chk('Volume', f'Row count >= {mn:,}', name, 0 if counts[name] >= mn else 1, 1, details=f'actual={counts[name]:,}')
claims = rd('fact_claims')
chk('Volume', 'fact_claims has >= 100,000 UNIQUE claim_id', 'fact_claims', 0 if claims.claim_id.nunique() >= 100000 else 1, 1, details=f'unique claims={claims.claim_id.nunique():,}')

# ---------------------------------------------------------------------------------------------------- 2. PK / FK / required
for name, m in SM.T.items():
    df = rd(name)
    chk('Primary key', 'Primary key uniqueness', name, int(df.duplicated(m['pk']).sum()), len(df), details='pk=' + '+'.join(m['pk']))
    chk('Primary key', 'Primary key not null', name, int(df[m['pk']].isna().any(axis=1).sum()), len(df))
    req = [c for c in df.columns if c not in m['nullable']]
    miss = int(df[req].isna().sum().sum())
    worst = df[req].isna().sum()
    chk('Missing values', 'Required columns populated', name, miss, len(df) * len(req), details=('worst=' + str(worst[worst > 0].to_dict())) if miss else '')
for name, m in SM.T.items():
    df = rd(name)
    for col, parent, pcol in m['fks']:
        pk = set(rd(parent)[pcol].dropna().unique())
        v = df[col].dropna()
        bad = int((~v.isin(pk)).sum())
        chk('Foreign key', f'{col} -> {parent}.{pcol}', name, bad, len(v))

# ---------------------------------------------------------------------------------------------------- 3. codes / domains
lines = rd('fact_claim_service_lines')
br = rd('bridge_procedure_diagnosis')
pairs = set(zip(br.procedure_code, br.diagnosis_code))
bad_pair = ~pd.Series([(p, d) in pairs for p, d in zip(lines.procedure_code, lines.diagnosis_code)])
lab = lines.synthetic_defect_label.fillna('')
chk('Invalid codes', 'Procedure-diagnosis pair is medically reasonable (excluding labelled synthetic Dx-Procedure Mismatch defects)', 'fact_claim_service_lines',
    int((bad_pair.values & (~lab.str.contains('Dx-Procedure Mismatch').values)).sum()), len(lines), details=f'labelled mismatch defects (intentional, drive CO-11) = {int(lab.str.contains("Dx-Procedure Mismatch").sum())}')
chk('Invalid codes', 'Mismatch-labelled lines really carry an invalid pair', 'fact_claim_service_lines', int((lab.str.contains('Dx-Procedure Mismatch').values & ~bad_pair.values).sum()), int(lab.str.contains('Dx-Procedure Mismatch').sum()))
chk('Invalid codes', 'Modifier in allowed set', 'fact_claim_service_lines', int((~lines.modifier_1.fillna('').isin(['', '25', '26', 'GP', 'RT', 'LT'])).sum()), len(lines))
dom = {'fact_encounters': ('encounter_status', ['Completed', 'Cancelled', 'No-Show']), 'dim_payer': ('payer_type', ['Medicare', 'Medicaid', 'Commercial', 'Self-Pay']),
       'fact_denials': ('resolution_status', ['Recovered - Corrected Claim', 'Recovered - Appeal Overturned', 'Written Off', 'Appeal Pending', 'Overturned - Payment Pending',
                                              'Corrected Claim Pending', 'Open - In Follow-up', 'Re-Denied on Corrected Claim', 'Upheld - Write-off Pending']),
       'fact_appeals': ('appeal_status', ['Overturned', 'Upheld', 'Pending Review']), 'fact_ar_snapshots': ('ar_aging_bucket', ['0-30 Days', '31-60 Days', '61-90 Days', '91-120 Days', '120+ Days']),
       'fact_adjustments': ('adjustment_type', ['Contractual Adjustment', 'Sequestration', 'Self-Pay Discount', 'Denial Write-off', 'Bad Debt Write-off', 'Small Balance Write-off']),
       'fact_payment_allocations': ('allocation_type', ['Insurance Payment', 'Insurance Reversal', 'Patient Payment', 'Patient Payment - POS Copay', 'Patient Refund'])}
for tname, (col, ok) in dom.items():
    d = rd(tname)
    chk('Invalid codes', f'{col} in controlled list', tname, int((~d[col].isin(ok)).sum()), len(d))
den = rd('fact_denials')
chk('Invalid codes', 'Denial code in generated dictionary subset', 'fact_denials', int((~den.denial_code.isin(rd('dim_denial_code').query('generated_in_dataset_flag==1').denial_code)).sum()), len(den))

# ---------------------------------------------------------------------------------------------------- 4. dates
enc = rd('fact_encounters'); pat = rd('dim_patient'); elig = rd('fact_eligibility_checks')
date_cols = {n: [c for c in rd(n).columns if c.endswith('_date') or c in ('check_date', 'status_date', 'full_date', 'date_of_birth')] for n in SM.T}
bad_fmt, over_cut, tot = 0, 0, 0
for n, cols in date_cols.items():
    df = rd(n)
    for c in cols:
        s = df[c].dropna().astype(str)
        parsed = pd.to_datetime(s, format='%Y-%m-%d', errors='coerce')
        b = int(parsed.isna().sum())
        chk('Invalid dates', f'{c} parses as ISO date', n, b, len(s))
        if n not in ('dim_date',) and c not in ('date_of_birth', 'month_end_date', 'month_start_date', 'full_date', 'expiry_date', 'appeal_due_date', 'due_date', 'effective_date', 'termination_date'):
            oc = int((s > CUTOFF).sum())
            if oc:
                chk('Invalid dates', f'{c} not after data cut-off {CUTOFF}', n, oc, len(s))
            else:
                chk('Invalid dates', f'{c} not after data cut-off {CUTOFF}', n, 0, len(s))
for n in ('fact_encounters', 'fact_claims', 'fact_claim_service_lines'):
    d = rd(n)
    col = 'encounter_date' if n == 'fact_encounters' else 'service_date'
    chk('Invalid dates', 'Service date within 2024-01-01..2025-12-31', n, int(((d[col] < '2024-01-01') | (d[col] > '2025-12-31')).sum()), len(d))
# chronology
chron = [('service_date', 'claim_created_date'), ('claim_created_date', 'first_submission_date'), ('first_submission_date', 'clearinghouse_accept_date'),
         ('clearinghouse_accept_date', 'payer_submission_date'), ('payer_submission_date', 'first_adjudication_date'), ('first_adjudication_date', 'first_remittance_date'),
         ('first_remittance_date', 'first_insurance_payment_date'), ('first_insurance_payment_date', 'claim_closed_date')]
for a, b in chron:
    chk('Chronology', f'{a} <= {b}', 'fact_claims', viol(claims, a, b), int((claims[a].notna() & claims[b].notna()).sum()))
chk('Chronology', 'claim_created_date <= claim_closed_date (self-pay path)', 'fact_claims', viol(claims, 'claim_created_date', 'claim_closed_date'), int(claims.claim_closed_date.notna().sum()))
e2 = elig.merge(enc[['encounter_id', 'encounter_date']], on='encounter_id').merge(pat[['patient_id', 'registration_date']], on='patient_id')
chk('Chronology', 'registration_date <= eligibility check_date', 'fact_eligibility_checks', viol(e2, 'registration_date', 'check_date'), len(e2))
chk('Chronology', 'eligibility check_date <= encounter_date', 'fact_eligibility_checks', viol(e2, 'check_date', 'encounter_date'), len(e2))
firstenc = enc.groupby('patient_id').encounter_date.min().rename('first_enc')
p2 = pat.merge(firstenc, on='patient_id')
chk('Chronology', 'registration_date <= first encounter_date', 'dim_patient', viol(p2, 'registration_date', 'first_enc'), len(p2))
cl = claims[['claim_id', 'service_date', 'payer_submission_date', 'first_remittance_date', 'claim_created_date']]
rem = rd('fact_remittances'); r2 = rem.merge(cl, on='claim_id')
chk('Chronology', 'payer_submission_date <= remittance remit_date', 'fact_remittances', viol(r2, 'payer_submission_date', 'remit_date'), len(r2))
chk('Chronology', 'remit_date <= posting_date', 'fact_remittances', viol(rem, 'remit_date', 'posting_date'), len(rem))
d2 = den.merge(cl, on='claim_id')
chk('Chronology', 'first remittance <= denial_date', 'fact_denials', viol(d2, 'first_remittance_date', 'denial_date'), len(d2))
chk('Chronology', 'denial_date <= denial_posting_date', 'fact_denials', viol(den, 'denial_date', 'denial_posting_date'), len(den))
chk('Chronology', 'denial_date <= resolution_date', 'fact_denials', viol(den, 'denial_date', 'resolution_date'), int(den.resolution_date.notna().sum()))
ap = rd('fact_appeals'); a2 = ap.merge(den[['denial_id', 'denial_date']], on='denial_id')
chk('Chronology', 'denial_date <= appeal_submitted_date', 'fact_appeals', viol(a2, 'denial_date', 'appeal_submitted_date'), len(a2))
chk('Chronology', 'appeal_submitted_date <= appeal_decision_date', 'fact_appeals', viol(ap, 'appeal_submitted_date', 'appeal_decision_date'), int(ap.appeal_decision_date.notna().sum()))
chk('Chronology', 'appeal_submitted_date <= appeal_due_date', 'fact_appeals', viol(ap, 'appeal_submitted_date', 'appeal_due_date'), len(ap))
al = rd('fact_payment_allocations')
ins_al = al[al.payment_source == 'Insurance ERA'].merge(rem[['remittance_id', 'posting_date']].rename(columns={'posting_date': 'rem_post'}), on='remittance_id')
chk('Chronology', 'insurance allocation posting_date == remittance posting_date', 'fact_payment_allocations', int((ins_al.posting_date != ins_al.rem_post).sum()), len(ins_al))
adj = rd('fact_adjustments')
a3 = adj[adj.remittance_id.notna()].merge(rem[['remittance_id', 'posting_date']].rename(columns={'posting_date': 'rem_post'}), on='remittance_id')
chk('Chronology', 'adjustment_date == remittance posting_date (remittance-based adjustments)', 'fact_adjustments', int((a3.adjustment_date != a3.rem_post).sum()), len(a3))
sp_ids0 = set(claims[claims.is_self_pay_flag == 1].claim_id)
pp = rd('fact_patient_payments'); p3 = pp.merge(cl[['claim_id', 'service_date', 'first_remittance_date']], on='claim_id')
nonpos = p3[(p3.is_pos_collection_flag == 0) & (p3.payment_type == 'Patient Payment') & ~p3.claim_id.isin(sp_ids0)]
sp_pay = p3[(p3.payment_type == 'Patient Payment') & p3.claim_id.isin(sp_ids0)].merge(claims[['claim_id', 'claim_created_date']], on='claim_id')
chk('Chronology', 'self-pay patient payment_date after claim_created_date', 'fact_patient_payments', viol(sp_pay, 'claim_created_date', 'payment_date') + int((sp_pay.claim_created_date == sp_pay.payment_date).sum()), len(sp_pay))
chk('Chronology', 'statement patient payment_date after first remittance (adjudication)', 'fact_patient_payments', viol(nonpos.assign(x=nonpos.first_remittance_date), 'x', 'payment_date') + int((nonpos.first_remittance_date.isna()).sum()) + int((nonpos.first_remittance_date == nonpos.payment_date).sum()), len(nonpos))
pos = p3[p3.is_pos_collection_flag == 1]
chk('Chronology', 'POS copay payment_date == service_date (documented exception: cash received before claim)', 'fact_patient_payments', int((pos.payment_date != pos.service_date).sum()), len(pos), sev='Critical')
pa_ = al[al.payment_source == 'Patient'].merge(pp[['patient_payment_id', 'payment_date']], on='patient_payment_id')
chk('Chronology', 'patient allocation posting_date >= payment_date', 'fact_payment_allocations', viol(pa_, 'payment_date', 'posting_date'), len(pa_))
pa_c = pa_.merge(cl[['claim_id', 'first_remittance_date']], on='claim_id')
chk('Chronology', 'patient allocation posted on/after first remittance (applied only after adjudication)', 'fact_payment_allocations', viol(pa_c, 'first_remittance_date', 'posting_date') + int((pa_c.first_remittance_date.isna() & ~pa_c.claim_id.isin(sp_ids0)).sum()), len(pa_c))
ua = rd('fact_unapplied_cash')
chk('Chronology', 'unapplied cash received_date <= applied_date', 'fact_unapplied_cash', viol(ua, 'received_date', 'applied_date'), int(ua.applied_date.notna().sum()))
wq = rd('fact_work_queue')
chk('Chronology', 'work item created_date <= completed_date', 'fact_work_queue', viol(wq, 'created_date', 'completed_date'), int(wq.completed_date.notna().sum()))
che = rd('fact_clearinghouse_events'); ch2 = che.merge(cl[['claim_id', 'claim_created_date']], on='claim_id')
chk('Chronology', 'claim_created_date <= clearinghouse event_date', 'fact_clearinghouse_events', viol(ch2, 'claim_created_date', 'event_date'), len(ch2))

# ---------------------------------------------------------------------------------------------------- 5. status transitions
sh = rd('fact_claim_status_history'); dimst = rd('dim_claim_status')
nm = dict(zip(dimst.claim_status_code, dimst.claim_status_name))
sh = sh.sort_values(['claim_id', 'status_sequence']).reset_index(drop=True)
sh['cur'] = sh.claim_status_code.map(nm)
sh['prev_name'] = sh.groupby('claim_id').cur.shift(1)
chk('Status transitions', 'status_sequence contiguous from 1 per claim', 'fact_claim_status_history', int((sh.status_sequence != sh.groupby('claim_id').cumcount() + 1).sum()), len(sh))
chk('Status transitions', 'previous_status_code equals prior event status', 'fact_claim_status_history', int((sh.prev_name.fillna('') != sh.previous_status_code.map(nm).fillna('')).sum()), len(sh))
chk('Status transitions', 'status_date non-decreasing within claim', 'fact_claim_status_history', int((sh.groupby('claim_id').status_date.shift(1) > sh.status_date).sum()), len(sh))
first = sh[sh.status_sequence == 1]
chk('Status transitions', 'first status is Created', 'fact_claims', int((first.cur != 'Created').sum()), len(first))
PRE = {('Created', 'Scrub Failed'), ('Created', 'Scrub Passed'), ('Scrub Failed', 'Scrub Passed'), ('Scrub Passed', 'Submitted to Clearinghouse'), ('Submitted to Clearinghouse', 'Clearinghouse Rejected'),
       ('Submitted to Clearinghouse', 'Clearinghouse Accepted'), ('Clearinghouse Rejected', 'Resubmitted to Clearinghouse'), ('Resubmitted to Clearinghouse', 'Clearinghouse Rejected'),
       ('Resubmitted to Clearinghouse', 'Clearinghouse Accepted'), ('Clearinghouse Accepted', 'Submitted to Payer'), ('Submitted to Payer', 'Adjudicated - Paid'),
       ('Submitted to Payer', 'Adjudicated - Partially Paid'), ('Submitted to Payer', 'Adjudicated - Denied'), ('Created', 'Patient Billed')}
ranks = dict(zip(dimst.claim_status_name, dimst.stage_order))
post = {s for s, r in ranks.items() if 10 <= r < 99}
t = sh.dropna(subset=['prev_name'])
ok = [((p, c) in PRE) or (p.startswith('Adjudicated') and c == 'ERA Posted') or (p in post and (c in post or c == 'Closed')) for p, c in zip(t.prev_name, t.cur)]
chk('Status transitions', 'every transition is in the allowed lifecycle graph', 'fact_claim_status_history', int((~np.array(ok)).sum()), len(t),
    details='pre-adjudication chain is strict; post-ERA states may interleave (denial work, appeals, patient billing) but never revert to pre-adjudication states; Closed is terminal')
cnt_closed = sh[sh.cur == 'Closed'].groupby('claim_id').size()
chk('Status transitions', 'Closed occurs at most once and is the last event', 'fact_claim_status_history', int((cnt_closed > 1).sum() + (sh[sh.cur == 'Closed'].status_sequence.values != sh.groupby('claim_id').status_sequence.max().reindex(cnt_closed.index).values).sum()), len(cnt_closed))
last = sh.groupby('claim_id').tail(1).set_index('claim_id')
cm = claims.set_index('claim_id')
chk('Status transitions', 'fact_claims.claim_status equals last status event', 'fact_claims', int((last.cur.reindex(cm.index) != cm.claim_status).sum()), len(cm))
cd = sh[sh.cur == 'Closed'].set_index('claim_id').status_date
closed_ids = cm.index[cm.claim_closed_date.notna()]
chk('Status transitions', 'claim_closed_date equals Closed event date (and only closed claims have a Closed event)', 'fact_claims',
    int((cd.reindex(closed_ids) != cm.claim_closed_date.reindex(closed_ids)).sum() + (~cd.index.isin(closed_ids)).sum()), len(closed_ids))
sp_ids = set(claims[claims.is_self_pay_flag == 1].claim_id)
chk('Status transitions', 'self-pay claims never enter clearinghouse / payer statuses', 'fact_claim_status_history',
    int((sh.claim_id.isin(sp_ids) & sh.cur.isin(['Submitted to Clearinghouse', 'Submitted to Payer', 'ERA Posted', 'Scrub Passed'])).sum()), int(sh.claim_id.isin(sp_ids).sum()))
era_claims = set(sh[sh.cur == 'ERA Posted'].claim_id)
chk('Status transitions', 'every remittance has a claim with an ERA Posted / adjudication status', 'fact_remittances', int((~rem.claim_id.isin(era_claims)).sum()), len(rem))
drop_cols = None

# ---------------------------------------------------------------------------------------------------- 6. duplicates / negatives
chk('Duplicates', 'Duplicate claims (same encounter)', 'fact_claims', int(claims.duplicated('encounter_id').sum()), len(claims))
chk('Duplicates', 'Duplicate service lines (claim, line_number)', 'fact_claim_service_lines', int(lines.duplicated(['claim_id', 'line_number']).sum()), len(lines))
chk('Duplicates', 'Duplicate procedure on same claim (claim, procedure, modifier)', 'fact_claim_service_lines', int(lines.duplicated(['claim_id', 'procedure_code', 'modifier_1']).sum()), len(lines))
first_proc = lines[lines.line_number == 1][['claim_id', 'procedure_code']]
cc = claims.merge(first_proc, on='claim_id')
dup_visit = int(cc.duplicated(['patient_id', 'service_date', 'provider_id', 'procedure_code']).sum())
chk('Duplicates', 'Potential duplicate claims (patient, date, provider, first procedure)', 'fact_claims', dup_visit, len(cc), sev='Critical')
chk('Duplicates', 'Duplicate allocations (source, line, type, amount, date)', 'fact_payment_allocations', int(al.duplicated(['remittance_id', 'patient_payment_id', 'service_line_id', 'allocation_type', 'allocated_amount', 'posting_date']).sum()), len(al))
chk('Duplicates', 'Duplicate adjustments (line, type, date, amount, remittance)', 'fact_adjustments', int(adj.duplicated(['service_line_id', 'adjustment_type', 'adjustment_date', 'adjustment_amount', 'remittance_id']).sum()), len(adj))
chk('Duplicates', 'Duplicate remittance per claim/type/date', 'fact_remittances', int(rem.duplicated(['claim_id', 'remittance_type', 'remit_date']).sum()), len(rem))
chk('Duplicates', 'Duplicate denial per line/sequence', 'fact_denials', int(den.duplicated(['service_line_id', 'denial_sequence']).sum()), len(den))
chk('Duplicates', 'Duplicate patient payments (claim, date, type, amount)', 'fact_patient_payments', int(pp.duplicated(['claim_id', 'payment_date', 'payment_type', 'payment_amount']).sum()), len(pp))
neg_cols = {'fact_claim_service_lines': ['billed_amount', 'allowed_amount', 'contractual_adjustment', 'other_adjustment', 'denial_writeoff_amount', 'patient_writeoff_amount', 'insurance_paid_amount',
                                         'insurance_reversal_amount', 'patient_responsibility_amount', 'patient_paid_amount', 'refund_amount', 'denied_amount'],
            'fact_claims': ['billed_amount', 'allowed_amount', 'contractual_adjustment', 'other_adjustment', 'denial_writeoff_amount', 'patient_writeoff_amount', 'insurance_paid_amount',
                            'insurance_reversal_amount', 'patient_responsibility_amount', 'patient_paid_amount', 'refund_amount', 'denied_amount'],
            'fact_adjustments': ['adjustment_amount'], 'fact_denials': ['denied_amount', 'expected_allowed_amount', 'expected_insurance_payment', 'recovery_amount', 'written_off_amount'],
            'fact_appeals': ['appeal_amount', 'recovered_amount'], 'fact_remittances': ['total_billed_amount', 'total_allowed_amount', 'contractual_adjustment_amount', 'other_adjustment_amount', 'denied_amount'],
            'fact_ar_snapshots': ['total_ar'], 'fact_unapplied_cash': ['unapplied_amount'], 'fact_remittance_batches': []}
for tname, cols in neg_cols.items():
    d = rd(tname)
    n = int(sum((d[c] < 0).sum() for c in cols))
    chk('Negative values', 'Unsigned financial columns are not negative', tname, n, len(d) * max(len(cols), 1), details=','.join(cols))
chk('Negative values', 'Signed columns: refunds/reversals negative only by type', 'fact_payment_allocations', int(((al.allocated_amount < 0) != al.allocation_type.isin(['Insurance Reversal', 'Patient Refund'])).sum()), len(al))
chk('Negative values', 'Credit balances (negative outstanding AR) are only refund-pending lines', 'fact_claim_service_lines', int(((lines.outstanding_ar < 0) & (lines.line_status != 'Credit Balance - Refund Pending')).sum()), len(lines),
    details=f'credit-balance lines (explained, refund pending at cut-off) = {int((lines.outstanding_ar < 0).sum())}')

# ---------------------------------------------------------------------------------------------------- 7. financial reconciliation
mon = ['billed_amount', 'allowed_amount', 'contractual_adjustment', 'other_adjustment', 'denial_writeoff_amount', 'patient_writeoff_amount', 'insurance_paid_amount', 'insurance_reversal_amount',
       'patient_responsibility_amount', 'patient_paid_amount', 'refund_amount', 'denied_amount', 'outstanding_insurance_ar', 'outstanding_patient_ar', 'outstanding_ar']
ls = lines.groupby('claim_id')[mon].sum()
cm2 = claims.set_index('claim_id')
for c in mon:
    diff = (C(ls[c].reindex(cm2.index)) - C(cm2[c])).abs()
    rec(f'Claim {c} equals sum of service lines', 'claim', len(cm2), int((diff > 0).sum()), cm2[c].sum(), ls[c].sum())
lc = {c: C(lines[c]) for c in mon}
ident = lc['billed_amount'] - lc['contractual_adjustment'] - lc['other_adjustment'] - lc['denial_writeoff_amount'] - lc['patient_writeoff_amount'] - (lc['insurance_paid_amount'] - lc['insurance_reversal_amount']) - (lc['patient_paid_amount'] - lc['refund_amount']) - lc['outstanding_ar']
rec('Line identity: billed = adjustments + write-offs + net insurance + net patient + outstanding AR', 'service line', len(lines), int((ident != 0).sum()), 0, ident.sum())
cc_ = {c: C(cm2[c]) for c in mon}
identc = cc_['billed_amount'] - cc_['contractual_adjustment'] - cc_['other_adjustment'] - cc_['denial_writeoff_amount'] - cc_['patient_writeoff_amount'] - (cc_['insurance_paid_amount'] - cc_['insurance_reversal_amount']) - (cc_['patient_paid_amount'] - cc_['refund_amount']) - cc_['outstanding_ar']
rec('Claim identity: billed = adjustments + write-offs + net insurance + net patient + outstanding AR', 'claim', len(cm2), int((identc != 0).sum()), 0, identc.sum())
rec('outstanding_ar = insurance AR + patient AR', 'service line', len(lines), int((lc['outstanding_ar'] - lc['outstanding_insurance_ar'] - lc['outstanding_patient_ar'] != 0).sum()), 0, 0)
# recompute each measure from transactions (independent of generator aggregation)
lid = lines.set_index('service_line_id')
adjg = adj.groupby(['service_line_id', 'adjustment_type']).adjustment_amount.sum().unstack(fill_value=0)
alg = al.groupby(['service_line_id', 'allocation_type']).allocated_amount.sum().unstack(fill_value=0)
prg = rd('fact_patient_responsibility').groupby('service_line_id').pr_amount.sum()
recomp = pd.DataFrame(index=lid.index)
recomp['contractual_adjustment'] = adjg.reindex(lid.index, fill_value=0).get('Contractual Adjustment', 0) + adjg.reindex(lid.index, fill_value=0).get('Self-Pay Discount', 0)
recomp['other_adjustment'] = adjg.reindex(lid.index, fill_value=0).get('Sequestration', 0)
recomp['denial_writeoff_amount'] = adjg.reindex(lid.index, fill_value=0).get('Denial Write-off', 0)
recomp['patient_writeoff_amount'] = adjg.reindex(lid.index, fill_value=0).get('Bad Debt Write-off', 0) + adjg.reindex(lid.index, fill_value=0).get('Small Balance Write-off', 0)
a_ = alg.reindex(lid.index, fill_value=0)
recomp['insurance_paid_amount'] = a_.get('Insurance Payment', 0)
recomp['insurance_reversal_amount'] = -a_.get('Insurance Reversal', 0)
recomp['patient_paid_amount'] = a_.get('Patient Payment', 0) + a_.get('Patient Payment - POS Copay', 0)
recomp['refund_amount'] = -a_.get('Patient Refund', 0)
recomp['patient_responsibility_amount'] = prg.reindex(lid.index, fill_value=0)
sp_line = lid.index.isin(lines[lines.claim_id.isin(sp_ids)].service_line_id)
for c in recomp.columns:
    exp = C(recomp[c])
    act = C(lid[c])
    m = np.ones(len(exp), bool) if c != 'patient_responsibility_amount' else ~sp_line
    rec(f'Line {c} equals sum of transaction records', 'service line', int(m.sum()), int(((exp - act) != 0)[m].sum()), exp[m].sum() / 100, act[m].sum() / 100)
# remittance-level
rec_al = al[al.payment_source == 'Insurance ERA'].groupby('remittance_id').allocated_amount.sum()
rm = rem.set_index('remittance_id')
d = (C(rec_al.reindex(rm.index, fill_value=0)) - C(rm.payment_amount))
rec('Remittance payment_amount equals sum of insurance allocations', 'remittance', len(rm), int((d != 0).sum()), rm.payment_amount.sum(), rec_al.sum())
paid_kinds = rm.remittance_type.isin(['Initial Adjudication', 'Corrected Claim Adjudication', 'Appeal Level 1 Payment', 'Appeal Level 2 Payment'])
x = rm[paid_kinds]
r1 = C(x.total_allowed_amount) - C(x.payment_amount) - C(x.patient_responsibility_amount) - C(x.other_adjustment_amount)
rec('Remittance allowed = payment + patient responsibility + other adjustment', 'remittance', len(x), int((r1 != 0).sum()), 0, r1.sum() / 100)
r2_ = C(x.total_billed_amount) - C(x.total_allowed_amount) - C(x.contractual_adjustment_amount) - C(x.denied_amount)
rec('Remittance billed = allowed + contractual adjustment + denied (denied not added on top)', 'remittance', len(x), int((r2_ != 0).sum()), 0, r2_.sum() / 100)
adj_rm = adj[adj.remittance_id.notna()].groupby(['remittance_id', 'adjustment_type']).adjustment_amount.sum().unstack(fill_value=0).reindex(rm.index, fill_value=0)
d = C(adj_rm.get('Contractual Adjustment', 0)) - C(rm.contractual_adjustment_amount)
rec('Remittance contractual adjustment equals fact_adjustments (contractual)', 'remittance', len(rm), int((d != 0).sum()), rm.contractual_adjustment_amount.sum(), adj_rm.get('Contractual Adjustment', 0).sum())
prt = rd('fact_patient_responsibility').groupby('remittance_id').pr_amount.sum().reindex(rm.index, fill_value=0)
d = C(prt) - C(rm.patient_responsibility_amount)
rec('Remittance patient responsibility equals fact_patient_responsibility', 'remittance', len(rm), int((d != 0).sum()), rm.patient_responsibility_amount.sum(), prt.sum())
bt = rd('fact_remittance_batches').set_index('batch_id')
bs = rem.groupby('batch_id').agg(p=('payment_amount', 'sum'), n=('remittance_id', 'count'), c=('claim_id', 'nunique'))
d = C(bs.p.reindex(bt.index, fill_value=0)) - C(bt.total_payment_amount)
rec('Batch total_payment_amount equals sum of its remittances', 'batch', len(bt), int((d != 0).sum() + (bs.n.reindex(bt.index) != bt.remittance_count).sum() + (bs.c.reindex(bt.index) != bt.claim_count).sum()), bt.total_payment_amount.sum(), bs.p.sum())
chk('Financial', 'One remittance batch contains multiple claims (modelled)', 'fact_remittance_batches', 0 if (bt.claim_count > 1).mean() > .5 else 1, len(bt), details=f'batches with >1 claim = {(bt.claim_count > 1).mean():.1%}')
# patient payments
pal = al[al.payment_source == 'Patient'].groupby('patient_payment_id').allocated_amount.sum()
ppi = pp.set_index('patient_payment_id')
applied = ppi.application_status == 'Applied'
d = C(pal.reindex(ppi.index[applied], fill_value=0)) - C(ppi.payment_amount[applied])
rec('Patient payment amount equals sum of its line allocations (applied payments)', 'patient payment', int(applied.sum()), int((d != 0).sum()), ppi.payment_amount[applied].sum(), pal.sum())
chk('Financial', 'Unapplied POS cash has no allocations', 'fact_patient_payments', int(ppi.index[~applied].isin(pal.index).sum()), int((~applied).sum()))
rec('Unapplied cash table equals unapplied POS payments', 'unapplied cash', len(ua), int(abs(len(ua) - int(ppi.is_pos_collection_flag.sum()))), None, None)
# payments never exceed patient responsibility; PR <= allowed
x = lines
net_pat = C(x.patient_paid_amount) - C(x.refund_amount)
over = (net_pat > C(x.patient_responsibility_amount)) & (x.line_status != 'Credit Balance - Refund Pending')
rec('Patient net payments do not exceed patient responsibility', 'service line', len(x), int(over.sum()), None, None)
rec('Patient responsibility does not exceed allowed amount', 'service line', len(x), int((C(x.patient_responsibility_amount) > C(x.allowed_amount)).sum()), None, None)
rec('Allowed + contractual = billed where line paid (denied amount not additive)', 'service line', int((x.allowed_amount > 0).sum()),
    int((((C(x.allowed_amount) + C(x.contractual_adjustment)) != C(x.billed_amount)) & (x.allowed_amount > 0)).sum()), None, None)
rec('Initial denied amount never exceeds billed amount', 'service line', len(x), int((C(x.denied_amount) > C(x.billed_amount)).sum()), None, None)
net_ins = C(x.insurance_paid_amount) - C(x.insurance_reversal_amount)
un = (C(x.allowed_amount) - net_ins - C(x.patient_responsibility_amount) - C(x.other_adjustment)) != 0
payer_line = ~x.claim_id.isin(sp_ids) & (x.allowed_amount > 0)
pend_rev = (C(x.insurance_reversal_amount) > 0) & (net_ins == 0)
rec('Allowed = net insurance payment + patient responsibility + other adjustment (explained exceptions: payment reversed, re-payment pending)', 'service line', int(payer_line.sum()),
    int((un & payer_line & ~pend_rev).sum()), None, None, f'explained exceptions (reversal awaiting corrected payment at cut-off) = {int((un & payer_line & pend_rev).sum())}')
den_l = den.groupby('service_line_id').denied_amount.max()
rec('Denial write-off equals billed amount of the denied line', 'service line', int((x.denial_writeoff_amount > 0).sum()),
    int(((C(x.denial_writeoff_amount) != C(x.billed_amount)) & (x.denial_writeoff_amount > 0)).sum()), None, None)
rec('Recovered denial payments equal insurance payment expected', 'denial', int((den.recovery_amount > 0).sum()), int((C(den.recovery_amount) != C(den.expected_insurance_payment))[den.recovery_amount > 0].sum()), None, None)
rec('Appeal recovered_amount only when overturned', 'appeal', len(ap), int(((ap.recovered_amount > 0) & (ap.appeal_status != 'Overturned')).sum()), None, None)
# ---- AR ledger recomputation (independent) and snapshot comparison
cts = claims[['claim_id', 'claim_created_date', 'is_self_pay_flag', 'claim_closed_date']].copy()
lcl = lines[['service_line_id', 'claim_id', 'billed_amount']].merge(cts, on='claim_id')
ev = []
ev.append(pd.DataFrame(dict(claim_id=lcl.claim_id, date=lcl.claim_created_date, ins=np.where(lcl.is_self_pay_flag == 1, 0, C(lcl.billed_amount)), pat=np.where(lcl.is_self_pay_flag == 1, C(lcl.billed_amount), 0))))
pt_types = ['Self-Pay Discount', 'Bad Debt Write-off', 'Small Balance Write-off']
ap_ = adj.adjustment_type.isin(pt_types).values
av = C(adj.adjustment_amount)
ev.append(pd.DataFrame(dict(claim_id=adj.claim_id, date=adj.adjustment_date, ins=np.where(ap_, 0, -av), pat=np.where(ap_, -av, 0))))
ai = (al.payment_source == 'Insurance ERA').values
lv = C(al.allocated_amount)
ev.append(pd.DataFrame(dict(claim_id=al.claim_id, date=al.posting_date, ins=np.where(ai, -lv, 0), pat=np.where(ai, 0, -lv))))
prd = rd('fact_patient_responsibility'); pv = C(prd.pr_amount)
ev.append(pd.DataFrame(dict(claim_id=prd.claim_id, date=prd.transfer_date, ins=-pv, pat=pv)))
led = pd.concat(ev, ignore_index=True)
led = led.groupby(['claim_id', 'date'], as_index=False)[['ins', 'pat']].sum()
fin = led.groupby('claim_id')[['ins', 'pat']].sum().reindex(cm2.index, fill_value=0)
d1 = fin.ins - C(cm2.outstanding_insurance_ar)
d2 = fin.pat - C(cm2.outstanding_patient_ar)
rec('Claim outstanding insurance AR equals independent ledger rebuild', 'claim', len(cm2), int((d1 != 0).sum()), cm2.outstanding_insurance_ar.sum(), fin.ins.sum() / 100)
rec('Claim outstanding patient AR equals independent ledger rebuild', 'claim', len(cm2), int((d2 != 0).sum()), cm2.outstanding_patient_ar.sum(), fin.pat.sum() / 100)
ars = rd('fact_ar_snapshots')
snaps = sorted(ars.snapshot_date.unique())
led['dt'] = led.date
mism_rows = 0; missing = 0; extra = 0; tot_rows = 0
created = claims.set_index('claim_id').claim_created_date
for s in snaps:
    cum = led[led.dt <= s].groupby('claim_id')[['ins', 'pat']].sum()
    cum['tot'] = cum.ins + cum.pat
    exp = cum[(cum.tot > 0)]
    exp = exp[created.reindex(exp.index) <= s]
    got = ars[ars.snapshot_date == s].set_index('claim_id')
    tot_rows += len(got)
    missing += int((~exp.index.isin(got.index)).sum())
    extra += int((~got.index.isin(exp.index)).sum())
    j = got.join(exp, how='inner')
    mism_rows += int(((C(j.outstanding_insurance_ar) != j.ins) | (C(j.patient_ar) != j.pat)).sum())
rec('AR snapshots: every claim with positive balance appears (no missing rows)', 'claim x snapshot', tot_rows, missing, None, None)
rec('AR snapshots: no claim without a positive balance appears (no extra rows)', 'claim x snapshot', tot_rows, extra, None, None)
rec('AR snapshots: insurance & patient AR equal independent ledger balance as of snapshot date', 'claim x snapshot', tot_rows, mism_rows, None, None)
rec('AR snapshots: total_ar = insurance AR + patient AR', 'claim x snapshot', len(ars), int((C(ars.total_ar) != C(ars.outstanding_insurance_ar) + C(ars.patient_ar)).sum()), None, None)
last_snap = ars[ars.snapshot_date == snaps[-1]]
pos_claims = cm2[cm2.outstanding_ar > 0]
rec('Final snapshot total AR equals claim-level positive outstanding AR at cut-off', 'claim', len(pos_claims), int(abs(len(pos_claims) - len(last_snap))), pos_claims.outstanding_ar.sum(), last_snap.total_ar.sum(),
    f'credit-balance claims excluded from snapshots = {int((cm2.outstanding_ar < 0).sum())}')
closed = claims[claims.claim_closed_date.notna()].set_index('claim_id')
rec('Closed claims carry zero outstanding AR', 'claim', len(closed), int((closed.outstanding_ar != 0).sum()), None, None)
sn = ars.merge(claims[['claim_id', 'claim_closed_date']], on='claim_id')
rec('No AR snapshot row on/after a claim closed date (fully paid and closed claims drop out of AR)', 'claim x snapshot', len(sn), int((sn.claim_closed_date.notna() & (sn.snapshot_date >= sn.claim_closed_date)).sum()), None, None)
age = ars.ar_age_days
bk = np.where(age <= 30, '0-30 Days', np.where(age <= 60, '31-60 Days', np.where(age <= 90, '61-90 Days', np.where(age <= 120, '91-120 Days', '120+ Days'))))
rec('AR aging bucket consistent with ar_age_days', 'claim x snapshot', len(ars), int((bk != ars.ar_aging_bucket.values).sum()), None, None)

# ---------------------------------------------------------------------------------------------------- 8. relationship validity
cov = rd('dim_patient_coverage'); plan = rd('dim_insurance_plan')
x = claims.merge(cov[['coverage_id', 'payer_id', 'plan_id', 'patient_id', 'effective_date', 'termination_date']].rename(columns={'payer_id': 'cov_payer', 'plan_id': 'cov_plan', 'patient_id': 'cov_pat'}), on='coverage_id')
chk('Payer relationships', 'claim payer_id equals payer of the coverage in force', 'fact_claims', int((x.payer_id != x.cov_payer).sum()), len(x))
chk('Payer relationships', 'claim plan_id equals coverage plan_id and plan belongs to claim payer', 'fact_claims', int(((x.plan_id != x.cov_plan) | (x.merge(plan[['plan_id', 'payer_id']].rename(columns={'payer_id': 'plan_payer'}), on='plan_id').eval('plan_payer != payer_id'))).sum()), len(x))
chk('Payer relationships', 'coverage belongs to the claim patient', 'fact_claims', int((x.patient_id != x.cov_pat).sum()), len(x))
chk('Payer relationships', 'coverage effective on service date', 'fact_claims', int(((x.service_date < x.effective_date) | (x.termination_date.notna() & (x.service_date > x.termination_date))).sum()), len(x))
pm = claims.set_index('claim_id').payer_id
for tname, df in (('fact_remittances', rem), ('fact_denials', den), ('fact_appeals', ap), ('fact_clearinghouse_events', che), ('fact_ar_snapshots', ars), ('fact_work_queue', wq)):
    chk('Payer relationships', 'payer_id equals the claim payer_id', tname, int((df.payer_id != df.claim_id.map(pm)).sum()), len(df))
chk('Payer relationships', 'self-pay claims have no remittances, denials or clearinghouse events', 'fact_claims', int(rem.claim_id.isin(sp_ids).sum() + den.claim_id.isin(sp_ids).sum() + che.claim_id.isin(sp_ids).sum()), len(sp_ids))
payer = rd('dim_payer').set_index('payer_id')
oa = claims[(claims.other_adjustment > 0)]
chk('Payer relationships', 'sequestration only on Medicare payers', 'fact_claims', int((oa.payer_id.map(payer.sequestration_flag) != 1).sum()), len(oa))
encx = enc.merge(rd('dim_provider')[['provider_id', 'specialty_id', 'facility_id']].rename(columns={'specialty_id': 'p_spec', 'facility_id': 'p_fac'}), on='provider_id')
chk('Payer relationships', 'provider specialty / facility match the encounter', 'fact_encounters', int(((encx.specialty_id != encx.p_spec) | (encx.facility_id != encx.p_fac)).sum()), len(encx))
chk('Payer relationships', 'encounter coverage belongs to the encounter patient', 'fact_encounters', int((enc.merge(cov[['coverage_id', 'patient_id']].rename(columns={'patient_id': 'cp'}), on='coverage_id').eval('patient_id != cp')).sum()), len(enc))
chk('Business rules', 'Completed encounters have exactly one claim; others none', 'fact_encounters', int((enc.encounter_id.isin(claims.encounter_id) != (enc.encounter_status == 'Completed')).sum()), len(enc))
chk('Business rules', 'Denied lines originate from remittances (every denial has a remittance_id)', 'fact_denials', int(den.remittance_id.isna().sum()), len(den))
chk('Business rules', 'Appeals filed only against appeal-eligible denials', 'fact_appeals', int((ap.merge(den[['denial_id', 'appeal_eligible_flag']], on='denial_id').appeal_eligible_flag != 1).sum()), len(ap))
tf = den[den.denial_code == 'CO-29'].merge(claims[['claim_id', 'service_date', 'payer_submission_date']], on='claim_id')
tf['days'] = (pd.to_datetime(tf.payer_submission_date) - pd.to_datetime(tf.service_date)).dt.days
tf['limit'] = tf.payer_id.map(payer.timely_filing_limit_days)
chk('Business rules', 'Timely-filing denials (CO-29) only when payer filing limit exceeded', 'fact_denials', int((tf.days <= tf.limit).sum()), len(tf))
pa = rd('fact_prior_authorizations')
c197 = den[den.denial_code == 'CO-197'].merge(pa[['claim_id', 'auth_status']], on='claim_id', how='left')
chk('Business rules', 'Prior-auth denials (CO-197) only on claims requiring authorization that was not obtained', 'fact_denials', int((c197.auth_status != 'Not Requested').sum()), len(c197))
pt = den[den.denial_code == 'CO-119'].merge(rd('dim_procedure')[['procedure_code', 'service_type']], on='procedure_code')
chk('Business rules', 'Benefit-limit denials (CO-119) only for physical therapy', 'fact_denials', int((pt.service_type != 'Physical Therapy').sum()), len(pt))

# ---------------------------------------------------------------------------------------------------- 9. summary metrics
dq = pd.DataFrame(checks); rc = pd.DataFrame(recon)
dq.to_csv(os.path.join(OUT, 'data_quality_report.csv'), index=False)
rc.to_csv(os.path.join(OUT, 'reconciliation_report.csv'), index=False)

pay_adj = claims[claims.payer_adjudicated_flag == 1]
ini = pay_adj.initial_denial_flag.mean(); fin_d = pay_adj.final_denial_flag.mean()
den_pay = den.merge(payer[['payer_name']], left_on='payer_id', right_index=True)
by_payer = pay_adj.groupby('payer_id').agg(adjudicated=('claim_id', 'count'), initial_denials=('initial_denial_flag', 'sum'), final_denials=('final_denial_flag', 'sum'))
by_payer['initial_denial_rate'] = by_payer.initial_denials / by_payer.adjudicated
by_payer = by_payer.join(payer[['payer_name', 'payer_type']])
n_app = len(ap); decided = ap[ap.appeal_status.isin(['Overturned', 'Upheld'])]
den_app = den[den.appeal_eligible_flag == 1]
pay_claims = claims[claims.is_self_pay_flag == 0]
lastsnap = ars[ars.snapshot_date == snaps[-1]]
aging = lastsnap.groupby('ar_aging_bucket').agg(claims=('claim_id', 'count'), total_ar=('total_ar', 'sum')).reindex(['0-30 Days', '31-60 Days', '61-90 Days', '91-120 Days', '120+ Days'])
crit = dq[(dq.severity == 'Critical') & (dq.status == 'FAIL')]
rfail = rc[rc.status == 'FAIL']
mix = claims.groupby('payer_id').size().rename('claims').to_frame().join(payer[['payer_name', 'payer_type']])
mix['share'] = mix.claims / mix.claims.sum()
topden = den.groupby('denial_code').agg(n=('denial_id', 'count'), amt=('denied_amount', 'sum')).sort_values('n', ascending=False)
inv_dates = int(dq[(dq.category == 'Invalid dates') & (dq.rows_failed > 0)].rows_failed.sum())
miss_vals = int(dq[dq.category == 'Missing values'].rows_failed.sum())
dup_pk = int(dq[(dq.category == 'Primary key') & (dq.rows_failed > 0)].rows_failed.sum())
fk_bad = int(dq[dq.category == 'Foreign key'].rows_failed.sum())

def md_table(df, fmt=None):
    cols = list(df.columns)
    out = ['| ' + ' | '.join(cols) + ' |', '|' + '|'.join(['---'] * len(cols)) + '|']
    for _, r in df.iterrows():
        out.append('| ' + ' | '.join(str(r[c]) if not isinstance(r[c], float) else f'{r[c]:,.2f}' for c in cols) + ' |')
    return '\n'.join(out)

L = []
L.append('# Validation Summary\n')
L.append(f'Generated by `validate_rcm_dataset.py` from the CSV files in `01_Source_Data` (independent of the generator). Data cut-off: {CUTOFF}.\n')
L.append(f'**Overall result:** {len(dq)} data-quality checks ({int((dq.status == "PASS").sum())} pass, {len(crit)} critical fail, {int((dq.status == "WARN").sum())} warn) and {len(rc)} financial reconciliation tests ({int((rc.status == "PASS").sum())} pass, {len(rfail)} fail).\n')
L.append('## 1. Actual row counts\n')
L.append(md_table(pd.DataFrame(dict(table=list(counts), rows=[f'{v:,}' for v in counts.values()], minimum=[f'{MIN_ROWS[k]:,}' if k in MIN_ROWS else '-' for k in counts]))))
L.append(f'\n`fact_claims` unique claim_id count: **{claims.claim_id.nunique():,}** (minimum 100,000).\n')
L.append('## 2. Integrity summary\n')
L.append(f'- Duplicate primary keys (total failed rows): **{dup_pk}**\n- Missing required values: **{miss_vals}**\n- Foreign key mismatches: **{fk_bad}**\n- Invalid dates (format or after cut-off): **{inv_dates}**\n- Financial reconciliation failures: **{int(rc.mismatch_count.sum())}** mismatching rows across {len(rc)} tests\n')
L.append('## 3. Rates (synthetic assumptions, not industry statistics)\n')
L.append(f'- Payer-adjudicated claims: {len(pay_adj):,}; initial denial rate (claims with >=1 denied line / adjudicated payer claims): **{ini:.1%}**; final denial rate (claims with a denial write-off): **{fin_d:.1%}**\n')
L.append(f'- Denial records: {len(den):,} (denial-line level), of which appeal-eligible: {len(den_app):,}\n')
L.append(f'- Appeals filed: {n_app:,} (level 1: {int((ap.appeal_level == 1).sum()):,}, level 2: {int((ap.appeal_level == 2).sum()):,}); appeal rate (distinct appealed denials / appeal-eligible denials): **{ap.denial_id.nunique() / max(len(den_app), 1):.1%}**\n')
L.append(f'- Appeal success rate (overturned / decided appeals): **{(decided.appeal_status == "Overturned").mean():.1%}** ({len(decided):,} decided, {int((ap.appeal_status == "Pending Review").sum()):,} pending)\n')
L.append(f'- Payment rate (payer claims with at least one insurance payment / payer-adjudicated claims): **{pay_claims.first_insurance_payment_date.notna().sum() / max(len(pay_adj), 1):.1%}**\n')
L.append(f'- Total billed ${claims.billed_amount.sum():,.0f}; allowed ${claims.allowed_amount.sum():,.0f}; insurance paid (gross) ${claims.insurance_paid_amount.sum():,.0f}; patient paid ${claims.patient_paid_amount.sum():,.0f}; outstanding AR ${claims.outstanding_ar.sum():,.0f}\n')
L.append('\n### Denial rate by payer\n')
L.append(md_table(by_payer.reset_index()[['payer_id', 'payer_name', 'payer_type', 'adjudicated', 'initial_denials', 'initial_denial_rate', 'final_denials']]))
L.append('\n### Top denial codes\n')
L.append(md_table(topden.reset_index().assign(amt=lambda d: d.amt.round(0))))
L.append(f'\n## 4. AR aging distribution (snapshot {snaps[-1]})\n')
L.append(md_table(aging.reset_index()))
L.append('\n## 5. Payer-wise claim distribution\n')
L.append(md_table(mix.reset_index()[['payer_id', 'payer_name', 'payer_type', 'claims', 'share']].assign(share=lambda d: (d.share * 100).round(1).astype(str) + '%')))
L.append('\n## 6. Failed checks\n')
if len(crit) + len(rfail) == 0:
    L.append('None. All critical data-quality checks and all financial reconciliation tests pass.\n')
else:
    L.append(md_table(crit[['check_id', 'category', 'check_name', 'table_name', 'rows_failed']]))
    L.append(md_table(rfail[['test_id', 'test_name', 'mismatch_count']]))
warn = dq[dq.status == 'WARN']
if len(warn):
    L.append('\n### Warnings\n'); L.append(md_table(warn[['check_id', 'check_name', 'table_name', 'rows_failed', 'details']]))
L.append('\n## 7. Documented exceptions / explained items\n')
L.append('- POS copay payments are dated on the service date (cash received before the claim exists). They are held in `fact_unapplied_cash` and allocated only after adjudication.\n')
L.append('- Lines labelled `synthetic_defect_label = Dx-Procedure Mismatch` intentionally carry an unrelated diagnosis (drives CO-11 denials); they are excluded from the reasonable-pair test and verified separately.\n')
L.append('- Credit balances (negative outstanding AR) represent patient refunds still pending at the cut-off; they are excluded from AR snapshots (positive balances only).\n')
L.append('- Payer reversals (recoupments) awaiting a corrected payment at cut-off leave the line with allowed > net insurance payment; they are reported as explained exceptions, not failures.\n')
open(os.path.join(OUT, 'validation_summary.md'), 'w').write('\n'.join(L))
print(f'checks={len(dq)} critical_fail={len(crit)} recon_tests={len(rc)} recon_fail={len(rfail)}')
if len(crit) or len(rfail):
    print(crit[['check_id', 'check_name', 'table_name', 'rows_failed']].to_string())
    print(rfail[['test_id', 'test_name', 'mismatch_count']].to_string())
sys.exit(1 if (len(crit) or len(rfail)) else 0)
