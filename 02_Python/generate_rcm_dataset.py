"""
generate_rcm_dataset.py
Synthetic US Healthcare Revenue Cycle Management (RCM) dataset generator.

Usage:  python generate_rcm_dataset.py [output_dir]
Deterministic: seeded with rcm_ref.SEED. Pure Python + pandas + numpy (no paid services).
All data are SYNTHETIC. Payer names carry a '(Simulated)' suffix and are not real payer transactions.
"""
import os
import sys
import time
import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rcm_ref as R
import rcm_masters as M
import rcm_claims as C
import rcm_lifecycle as LC
import rcm_finance as F
import rcm_tables as TB
import rcm_ops as OPS
from rcm_masters import fmt_id

D = 'datetime64[D]'
CUT = R.CUTOFF.astype(D)
NAT = np.datetime64('NaT', 'D')
usd = TB.usd


def nint(a):
    s = pd.Series(np.asarray(a, dtype='float64'))
    return s.round().astype('Int64')


def write_csv(df, path):
    df = df.copy()
    for c in df.columns:
        if pd.api.types.is_datetime64_any_dtype(df[c]):
            df[c] = df[c].dt.strftime('%Y-%m-%d')
    df.to_csv(path, index=False, float_format='%.2f', na_rep='')


def lid(s):
    return s.str[2:].astype(int).values - 1


def cid(s):
    return s.str[3:].astype(int).values - 1


def main(out_dir=None):
    t0 = time.time()
    here = os.path.dirname(os.path.abspath(__file__))
    out_dir = out_dir or os.path.join(here, '..', '01_Source_Data')
    os.makedirs(out_dir, exist_ok=True)
    log = lambda m: print(f'[{time.time() - t0:6.1f}s] {m}', flush=True)
    rng = np.random.default_rng(R.SEED)

    # ------------------------------------------------------------------ masters
    spec = M.build_specialty(); fac = M.build_facility(rng); prv = M.build_provider(rng, spec, fac)
    payer = M.build_payer(); plan = M.build_plan(); proc = M.build_procedure(spec); dx = M.build_diagnosis()
    bridge = M.build_proc_dx_bridge(); R.BRIDGE_SET = set(zip(bridge.procedure_code, bridge.diagnosis_code))
    denial_dim = M.build_denial_code_dim(); adj_dim = M.build_adjustment_code_dim(); staff = M.build_staff(rng); datedim = M.build_date_dim()
    pat, cov, visit_w = M.build_patients_and_coverage(rng, plan, payer)
    log('masters built')

    # ------------------------------------------------------------------ encounters / claims / lines / eligibility
    enc = C.build_encounters(rng, pat, cov, visit_w, spec, prv, fac)
    enc_c, L, info = C.build_claims_and_lines(rng, enc, cov, plan, payer, fac, proc)
    elig, verified, reg_by_pat = C.build_eligibility(rng, enc, info, pat, payer, cov, plan)
    n = len(enc_c); NL = len(L)
    payer_idx_map = {p: i for i, p in enumerate(payer.payer_id)}
    first_svc = L[L.line_no == 1].set_index('claim_pos').service_type.reindex(range(n)).values
    claims = pd.DataFrame(dict(encounter_id=enc_c.encounter_id.values, patient_id=enc_c.patient_id.values, payer_id=info['payer_id'], plan_id=info['plan_id'],
                               service_date=enc_c.encounter_date.values, spec_code=enc_c.spec_code.values))
    claims['payer_idx'] = claims.payer_id.map(payer_idx_map).values
    claims['is_self_pay'] = payer.payer_type.values[claims.payer_idx.values] == 'Self-Pay'
    claims['first_service_type'] = first_svc
    claims['elig_verified'] = verified.reindex(claims.encounter_id).values.astype(bool)
    claim_ids = fmt_id('CLM', np.arange(1, n + 1), 7)
    line_ids = fmt_id('SL', np.arange(1, NL + 1), 8)
    payer_ids = payer.payer_id.values
    spec_ids = enc_c.specialty_id.values
    log(f'claims={n:,} lines={NL:,} eligibility={len(elig):,}')

    # ------------------------------------------------------------------ lifecycle simulation
    T = LC.claim_timelines(rng, claims, payer)
    T['d_post_eff'] = np.where(T['d_remit'] <= CUT, np.minimum(T['d_post'], CUT), T['d_post']).astype(D)
    L = LC.line_amounts(rng, claims, L, payer, plan)
    L = LC.initial_denials(rng, claims, L, T, payer)
    cp = L.claim_pos.values
    m = (T['d_remit'][cp] <= CUT) & L.init_denied.values
    di1 = pd.DataFrame(dict(line_idx=np.where(m)[0], claim_pos=cp[m], payer_idx=claims.payer_idx.values[cp[m]], code=L.den_code1.values[m], seq=1,
                            den_date=T['d_remit'][cp[m]], post_date=T['d_post_eff'][cp[m]]))
    di1, ap1, ev1, wo1, di2 = LC.resolve(rng, di1, payer, True)
    di2r, ap2, ev2, wo2, _ = LC.resolve(rng, di2, payer, False)
    off = len(di1)
    DI = pd.concat([di1, di2r], ignore_index=True)
    DI['parent_gpos'] = np.r_[np.full(off, -1), di2r.parent_pos.values]
    ap2['di_pos'] = ap2.di_pos + off if len(ap2) else ap2.get('di_pos', [])
    AP = pd.concat([ap1, ap2], ignore_index=True)
    wo2['di_pos'] = wo2.di_pos + off if len(wo2) else wo2.get('di_pos', [])
    WOdi = pd.concat([wo1, wo2], ignore_index=True)
    log(f'denial instances={len(DI):,} appeals={len(AP):,}')

    # ------------------------------------------------------------------ financial events
    EV = F.build_events(rng, claims, L, T, payer, di1, ev1, di2, ev2)
    EV['post_date'] = EV.groupby(['claim_pos', 'kind', 'remit_date']).post_date.transform('max')
    PS = F.patient_side(rng, claims, L, T, EV, payer)
    EVx, refunds = F.special_events(rng, claims, L, T, EV, PS)
    EV = pd.concat([EV, EVx], ignore_index=True)
    rem, batches, EV = TB.build_remittances(rng, EV, claims, claim_ids, payer_ids)
    den, appeals, DI = TB.build_denials_appeals(rng, claims, L, DI, AP, EV, claim_ids, line_ids, payer_ids, spec_ids, staff)
    WO = pd.DataFrame(dict(line_idx=WOdi.line_idx.values, date=WOdi.date.values, code=DI.code.values[WOdi.di_pos.values],
                           denial_id=DI.denial_id.values[WOdi.di_pos.values], claim_pos=DI.claim_pos.values[WOdi.di_pos.values]))
    adjustments, patient_payments, unapplied, allocations, pr_tbl = TB.build_txn(rng, claims, L, EV, PS, refunds, WO, claim_ids, line_ids, payer_ids, DI)
    log(f'remittances={len(rem):,} allocations={len(allocations):,} adjustments={len(adjustments):,}')

    # ------------------------------------------------------------------ ledger -> line / claim aggregates
    led = OPS.build_ledger(adjustments, allocations, pr_tbl, L, claims, T)
    ins_ar = np.bincount(led.line_idx.values, weights=led.ins.values, minlength=NL).astype('int64')
    pat_ar = np.bincount(led.line_idx.values, weights=led.pat.values, minlength=NL).astype('int64')
    cents = lambda s: np.round(s.values * 100).astype('int64')

    def agg(idx, amt, mask):
        return np.bincount(idx[mask], weights=amt[mask], minlength=NL).astype('int64')
    ai, av, at = lid(adjustments.service_line_id), cents(adjustments.adjustment_amount), adjustments.adjustment_type.to_numpy(dtype=object)
    contractual = agg(ai, av, np.isin(at, ['Contractual Adjustment', 'Self-Pay Discount']))
    other_adj = agg(ai, av, at == 'Sequestration')
    den_wo = agg(ai, av, at == 'Denial Write-off')
    pat_wo = agg(ai, av, np.isin(at, ['Bad Debt Write-off', 'Small Balance Write-off']))
    li_, lv, lt = lid(allocations.service_line_id), cents(allocations.allocated_amount), allocations.allocation_type.to_numpy(dtype=object)
    ins_paid = agg(li_, lv, lt == 'Insurance Payment')
    ins_rev = -agg(li_, lv, lt == 'Insurance Reversal')
    pat_paid = agg(li_, lv, allocations.allocation_type.str.startswith('Patient Payment').to_numpy(dtype=bool))
    refund_amt = -agg(li_, lv, lt == 'Patient Refund')
    pr_net = agg(lid(pr_tbl.service_line_id), cents(pr_tbl.pr_amount), np.ones(len(pr_tbl), bool))
    B = L.billed_cents.values
    out_total = ins_ar + pat_ar
    ident = B - contractual - other_adj - den_wo - pat_wo - (ins_paid - ins_rev) - (pat_paid - refund_amt) - out_total
    assert (ident == 0).all(), f'line identity failures: {(ident != 0).sum()}'
    is_self_l = claims.is_self_pay.values[cp]
    paidev = EV[(EV.outcome == 'PAID') & EV.kind.isin(['INITIAL', 'CORRECTED', 'APPEAL_L1', 'APPEAL_L2'])]
    allowed_l = np.zeros(NL, 'int64'); allowed_l[paidev.line_idx.values] = paidev.A.values
    sp_posted = is_self_l & (contractual > 0) | (is_self_l & (L.contractual_cents.values == 0) & ~pd.isna(T['stmt'][cp]))
    allowed_l = np.where(sp_posted, L.allowed_cents.values, allowed_l)
    pr_resp_l = np.where(is_self_l, np.where(sp_posted, L.allowed_cents.values, 0), pr_net)
    init_den_amt = np.where(L.init_denied.values & (T['d_remit'][cp] <= CUT), B, 0)
    log('line identity verified')

    # ------------------------------------------------------------------ status history & closure
    alloc_pat = allocations[allocations.payment_source == 'Patient'].copy()
    alloc_pat['claim_pos'] = cid(alloc_pat.claim_id)
    S = OPS.build_status_events(claims, L, T, EV, DI, AP, WO, PS, refunds, alloc_pat)
    tot_claim = np.bincount(cp, weights=out_total, minlength=n).astype('int64')
    last_evt = S.groupby('claim_pos').event_date.max().reindex(range(n)).values.astype(D)
    closed = (tot_claim == 0) & ~pd.isna(last_evt)
    cdate = np.minimum(last_evt + np.timedelta64(1, 'D') * rng.integers(0, 3, n), CUT).astype(D)
    cl = np.where(closed)[0]
    S = pd.concat([S, pd.DataFrame(dict(claim_pos=cl, event_date=cdate[cl], status='Closed', rank=99))], ignore_index=True)
    S = S.sort_values(['claim_pos', 'event_date', 'rank']).reset_index(drop=True)
    S['status_sequence'] = S.groupby('claim_pos').cumcount() + 1
    S['previous_status'] = S.groupby('claim_pos').status.shift(1)
    final_status = S.groupby('claim_pos').status.last().reindex(range(n)).values
    first_pay = allocations[allocations.allocation_type == 'Insurance Payment'].assign(claim_pos=lambda x: cid(x.claim_id)).groupby('claim_pos').posting_date.min()
    first_pay_dt = first_pay.reindex(range(n)).values.astype(D)
    scode = {s: i + 1 for i, s in enumerate(sorted(OPS.RANK, key=lambda k: (OPS.RANK[k], k)))}
    stage = lambda r: ('Pre-Submission' if r <= 3 else 'Clearinghouse' if r <= 7 else 'Payer Adjudication' if r <= 10 else
                       'Denial Management / Appeals / Adjustments' if r < 30 else 'Patient Billing' if r < 99 else 'Closed')
    status_dim = pd.DataFrame(dict(claim_status_code=[scode[s] for s in scode], claim_status_name=list(scode), lifecycle_stage=[stage(OPS.RANK[s]) for s in scode],
                                   stage_order=[OPS.RANK[s] for s in scode], is_terminal_flag=[int(s == 'Closed') for s in scode]))
    sh = pd.DataFrame(dict(status_history_id=fmt_id('CSH', np.arange(1, len(S) + 1), 8), claim_id=claim_ids[S.claim_pos.values], status_sequence=S.status_sequence.values,
                           status_date=S.event_date.values, claim_status_code=S.status.map(scode).values,
                           previous_status_code=S.previous_status.map(scode).astype('Int64').values))
    # a status-history row id is stable by (claim, sequence)
    log(f'status history rows={len(sh):,}')
    chev = OPS.build_ch_events(rng, claims, T, DI, claim_ids, payer_ids)
    wq = OPS.build_work_queue(rng, claims, L, T, DI, AP, PS, staff, claim_ids, line_ids, payer_ids)
    dates = OPS.snapshot_dates()
    ars = OPS.build_ar_snapshots(claims, led, T, S, DI, AP, claim_ids, payer_ids, spec_ids, dates)
    log(f'clearinghouse events={len(chev):,} work queue={len(wq):,} AR snapshot rows={len(ars):,}')

    # ------------------------------------------------------------------ service lines table
    dxm = np.stack([info['d1'], info['d2'], info['d3'], info['d4']], axis=1)
    line_dx = dxm[cp, L.dx_pointer.values - 1]
    defect = np.where(L.modifier_missing_flag.values & L.dx_mismatch_flag.values, 'Missing Modifier; Dx-Procedure Mismatch',
                      np.where(L.modifier_missing_flag.values, 'Missing Modifier', np.where(L.dx_mismatch_flag.values, 'Dx-Procedure Mismatch', '')))
    paid_any = (ins_paid > 0) | (pat_paid > 0)
    dens_open = ~pd.isna(L.init_denied.values & False)
    line_status = np.where(out_total == 0, np.where(den_wo > 0, 'Closed - Denial Write-off', np.where(pat_wo > 0, 'Closed - Patient Write-off', 'Closed - Paid')),
                  np.where(out_total < 0, 'Credit Balance - Refund Pending',
                  np.where(ins_ar > 0, np.where(L.init_denied.values & (init_den_amt > 0) & (ins_paid == 0), 'Open - Denied / In Follow-up',
                           np.where(ins_rev > ins_paid - 1, 'Open - Payment Reversed', np.where(ins_paid > 0, 'Open - Insurance Balance', 'Open - Pending Adjudication'))), 'Open - Patient Balance')))
    lines = pd.DataFrame(dict(
        service_line_id=line_ids, claim_id=claim_ids[cp], line_number=L.line_no.values, service_date=claims.service_date.values[cp], procedure_code=L.procedure_code.values,
        modifier_1=L.modifier_1.values, units=L.units.values, diagnosis_pointer=L.dx_pointer.values, diagnosis_code=line_dx, service_type=L.service_type.values,
        billed_amount=usd(B), allowed_amount=usd(allowed_l), contractual_adjustment=usd(contractual), other_adjustment=usd(other_adj),
        denial_writeoff_amount=usd(den_wo), patient_writeoff_amount=usd(pat_wo), insurance_paid_amount=usd(ins_paid), insurance_reversal_amount=usd(ins_rev),
        patient_responsibility_amount=usd(pr_resp_l), patient_paid_amount=usd(pat_paid), refund_amount=usd(refund_amt), denied_amount=usd(init_den_amt),
        outstanding_insurance_ar=usd(ins_ar), outstanding_patient_ar=usd(pat_ar), outstanding_ar=usd(out_total),
        prior_auth_required_flag=L.prior_auth_required_flag.values.astype(int), initial_denial_flag=(init_den_amt > 0).astype(int),
        line_status=line_status, synthetic_defect_label=defect))

    # ------------------------------------------------------------------ claims table
    g = lambda arr: np.bincount(cp, weights=arr, minlength=n).astype('int64')
    c_billed, c_allowed, c_contr, c_other = g(B), g(allowed_l), g(contractual), g(other_adj)
    c_dwo, c_pwo, c_ip, c_ir, c_pr = g(den_wo), g(pat_wo), g(ins_paid), g(ins_rev), g(pr_resp_l)
    c_pp, c_ref, c_den, c_ins_ar, c_pat_ar = g(pat_paid), g(refund_amt), g(init_den_amt), g(ins_ar), g(pat_ar)
    is_self = claims.is_self_pay.values
    adjudicated = (T['d_remit'] <= CUT) & ~is_self
    nlines = np.bincount(cp, minlength=n)
    nden_l = np.bincount(cp, weights=(init_den_amt > 0).astype(int), minlength=n)
    init_denial = (nden_l > 0) & adjudicated
    final_denial = c_dwo > 0
    appeal_any = np.zeros(n, bool)
    if len(AP):
        appeal_any[DI.claim_pos.values[AP.di_pos.values]] = True
    corr_any = np.zeros(n, bool); corr_any[DI.claim_pos.values[~pd.isna(DI.corr_submit.values)]] = True
    clean = adjudicated & ~T['scrub_failed'] & ~T['rej1'] & ~init_denial
    submitted = (T['submit1'] <= CUT) & ~is_self
    pa_no = np.where(info['claim_pa'] & info['pa_obtained'], ['AUTH' + f'{x:09d}' for x in rng.integers(0, 10 ** 9, n)], '')
    mk = lambda arr, cond: np.where(cond, arr, NAT).astype(D)
    claims_t = pd.DataFrame(dict(
        claim_id=claim_ids, encounter_id=claims.encounter_id.values, patient_id=claims.patient_id.values, payer_id=claims.payer_id.values, plan_id=claims.plan_id.values,
        coverage_id=enc_c.coverage_id.values, provider_id=enc_c.provider_id.values, facility_id=enc_c.facility_id.values, specialty_id=spec_ids,
        claim_type=np.where(info['ftype'] == 'Hospital Outpatient', 'Institutional/Facility (837I)', 'Professional (837P)'),
        claim_frequency_code=np.where(corr_any, '7', '1'), service_date=claims.service_date.values, claim_created_date=T['created'],
        first_submission_date=mk(T['submit1'], submitted), clearinghouse_accept_date=mk(T['ch_accept'], (T['ch_accept'] <= CUT) & ~is_self),
        payer_submission_date=mk(T['payer_sub'], (T['payer_sub'] <= CUT) & ~is_self), first_adjudication_date=mk(T['d_adj'], (T['d_adj'] <= CUT) & ~is_self),
        first_remittance_date=mk(T['d_remit'], adjudicated), first_insurance_payment_date=first_pay_dt,
        claim_closed_date=np.where(closed, cdate, NAT).astype(D), claim_status=final_status, line_count=nlines,
        primary_diagnosis_code=info['d1'], diagnosis_code_2=info['d2'], diagnosis_code_3=info['d3'], diagnosis_code_4=info['d4'],
        prior_auth_required_flag=info['claim_pa'].astype(int), prior_auth_number=pa_no,
        billed_amount=usd(c_billed), allowed_amount=usd(c_allowed), contractual_adjustment=usd(c_contr), other_adjustment=usd(c_other),
        denial_writeoff_amount=usd(c_dwo), patient_writeoff_amount=usd(c_pwo), insurance_paid_amount=usd(c_ip), insurance_reversal_amount=usd(c_ir),
        patient_responsibility_amount=usd(c_pr), patient_paid_amount=usd(c_pp), refund_amount=usd(c_ref), denied_amount=usd(c_den),
        outstanding_insurance_ar=usd(c_ins_ar), outstanding_patient_ar=usd(c_pat_ar), outstanding_ar=usd(c_ins_ar + c_pat_ar),
        is_self_pay_flag=is_self.astype(int), scrub_failed_flag=T['scrub_failed'].astype(int), clearinghouse_rejected_flag=(T['rej1'] & submitted).astype(int),
        first_pass_accepted_flag=(submitted & ~T['rej1']).astype(int), payer_adjudicated_flag=adjudicated.astype(int), clean_claim_flag=clean.astype(int),
        initial_denial_flag=init_denial.astype(int), final_denial_flag=final_denial.astype(int), appeal_filed_flag=appeal_any.astype(int),
        corrected_claim_flag=corr_any.astype(int),
        days_to_submit=nint(np.where(submitted, (T['submit1'] - claims.service_date.values.astype(D)).astype('timedelta64[D]').astype(float), np.nan)),
        days_to_adjudicate=nint(np.where((T['d_adj'] <= CUT) & ~is_self, (T['d_adj'] - T['payer_sub']).astype('timedelta64[D]').astype(float), np.nan)),
        days_to_pay=nint(np.where(~pd.isna(first_pay_dt), (first_pay_dt - np.where(submitted, T['submit1'], first_pay_dt)).astype('timedelta64[D]').astype(float), np.nan))))
    claims_t.loc[is_self, 'days_to_pay'] = pd.NA

    # ------------------------------------------------------------------ encounters / patients / prior auth
    ctype = enc.spec_code.map({s[0]: s[4] for s in R.SPECIALTIES}).values.astype(object)
    ctype[np.where(enc.encounter_status.values == 'Completed')[0]] = first_svc
    claim_flag = (enc.encounter_status.values == 'Completed').astype(int)
    enc_pa = np.zeros(len(enc), int)
    enc_pa[np.where(claim_flag == 1)[0]] = info['claim_pa'].astype(int)
    enc_t = pd.DataFrame(dict(encounter_id=enc.encounter_id, patient_id=enc.patient_id, coverage_id=enc.coverage_id, provider_id=enc.provider_id, facility_id=enc.facility_id,
                              specialty_id=enc.specialty_id, encounter_date=enc.encounter_date, encounter_type=ctype, encounter_status=enc.encounter_status,
                              visit_reason_category=enc.category, new_to_specialty_flag=enc.new_flag.astype(int), patient_age_at_encounter=enc.patient_age,
                              eligibility_verified_flag=verified.reindex(enc.encounter_id).values.astype(int), prior_auth_required_flag=enc_pa, claim_generated_flag=claim_flag))
    pat_t = pat.copy()
    pat_t['registration_date'] = reg_by_pat.reindex(pat_t.patient_id).values.astype(D)
    pat_t['registration_channel'] = rng.choice(['Front Desk', 'Online Portal', 'Phone', 'Referral Intake'], len(pat_t), p=[.55, .2, .15, .1])
    pat_t = pat_t[['patient_id', 'date_of_birth', 'sex', 'state', 'zip_code', 'preferred_language', 'primary_payer_type', 'registration_date', 'registration_channel']]
    elig_t = elig[['eligibility_check_id', 'encounter_id', 'patient_id', 'coverage_id', 'payer_id', 'check_sequence', 'check_date', 'check_method', 'result_status',
                   'eligibility_verified_flag', 'coinsurance_rate', 'deductible_remaining', 'response_seconds']]
    pa_rows = np.where(info['claim_pa'])[0]
    obt = info['pa_obtained'][pa_rows]
    req = claims.service_date.values.astype(D)[pa_rows] - np.timedelta64(1, 'D') * rng.integers(3, 22, len(pa_rows))
    dec = req + np.timedelta64(1, 'D') * rng.integers(1, 8, len(pa_rows))
    pa_t = pd.DataFrame(dict(prior_auth_id=fmt_id('PA', np.arange(1, len(pa_rows) + 1), 7), encounter_id=claims.encounter_id.values[pa_rows], claim_id=claim_ids[pa_rows],
                             patient_id=claims.patient_id.values[pa_rows], payer_id=claims.payer_id.values[pa_rows],
                             requested_date=np.where(obt, req, NAT).astype(D), decision_date=np.where(obt, dec, NAT).astype(D),
                             auth_status=np.where(obt, 'Approved', 'Not Requested'), auth_number=pa_no[pa_rows],
                             expiry_date=np.where(obt, dec + np.timedelta64(90, 'D'), NAT).astype(D)))
    unapplied_t = unapplied
    # ------------------------------------------------------------------ write
    tables = {
        'dim_patient': pat_t, 'dim_provider': prv, 'dim_payer': payer, 'dim_procedure': proc, 'dim_diagnosis': dx, 'dim_facility': fac, 'dim_specialty': spec,
        'dim_insurance_plan': plan, 'dim_patient_coverage': cov, 'dim_denial_code': denial_dim, 'dim_adjustment_code': adj_dim, 'dim_staff': staff, 'dim_date': datedim, 'dim_claim_status': status_dim,
        'bridge_procedure_diagnosis': bridge,
        'fact_encounters': enc_t, 'fact_claims': claims_t, 'fact_claim_service_lines': lines, 'fact_eligibility_checks': elig_t, 'fact_prior_authorizations': pa_t,
        'fact_claim_status_history': sh, 'fact_clearinghouse_events': chev, 'fact_denials': den, 'fact_remittance_batches': batches, 'fact_remittances': rem,
        'fact_payment_allocations': allocations, 'fact_patient_payments': patient_payments, 'fact_unapplied_cash': unapplied_t, 'fact_patient_responsibility': pr_tbl,
        'fact_adjustments': adjustments, 'fact_appeals': appeals, 'fact_ar_snapshots': ars, 'fact_work_queue': wq}
    counts = {}
    for name, df in tables.items():
        write_csv(df, os.path.join(out_dir, name + '.csv'))
        counts[name] = len(df)
    log('CSV files written')
    pd.Series(counts).rename('row_count').to_csv(os.path.join(out_dir, '_row_counts.csv'), header=True)
    return counts


if __name__ == '__main__':
    c = main(sys.argv[1] if len(sys.argv) > 1 else None)
    for k, v in c.items():
        print(f'{k:32s}{v:>12,}')
