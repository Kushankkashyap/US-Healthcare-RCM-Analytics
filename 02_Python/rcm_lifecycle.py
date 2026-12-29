"""rcm_lifecycle.py - claim timelines, line-level amounts, initial adjudication, denial resolution."""
import numpy as np
import pandas as pd
import rcm_ref as R

D = 'datetime64[D]'
CUT = R.CUTOFF.astype(D)
DEN = {c[0]: dict(corr=c[8], appeal=c[9], prev=c[10], factor=c[11], category=c[3], desc=c[4], rarc=c[5], root=c[6], resp=c[7])
       for c in R.DENIAL_CODES}
EM_FIRST_SVC = ('Office Visit', 'Specialist Consultation', 'Emergency Service')


def td(x):
    return np.asarray(x).astype('int64').astype('timedelta64[D]')


def gamma_days(rng, mean, shape, lo, hi, n=None):
    mean = np.maximum(np.asarray(mean, dtype=float), 1.0)
    v = rng.gamma(shape, mean / shape)
    return np.clip(np.round(v), lo, hi).astype('int64')


def claim_timelines(rng, claims, payer_df):
    n = len(claims)
    pidx = claims.payer_idx.values
    g = lambda c: payer_df[c].values.astype(float)[pidx]
    is_self = claims.is_self_pay.values
    svc = claims.service_date.values.astype(D)
    first = claims.first_service_type.values
    lag = 1 + rng.integers(0, 3, n) + np.isin(first, ['Surgical Procedure', 'Emergency Service']) * rng.integers(1, 5, n)
    delay = rng.random(n) < R.FILING_DELAY_RATE
    lag = lag + delay * rng.integers(55, 320, n)
    T = {}
    created = svc + td(lag)
    created = np.maximum(np.minimum(created, CUT - td(rng.integers(0, 15, n))), svc + td(1))   # claims cannot be created after the data cut-off
    T['created'] = created.astype(D)
    sf = (rng.random(n) < R.SCRUB_FAIL_RATE) & ~is_self
    T['scrub_failed'] = sf
    T['scrub_pass'] = T['created'] + td(sf * (1 + rng.integers(0, 3, n)))
    T['submit1'] = T['scrub_pass'] + td(rng.choice([0, 1, 2], n, p=[.7, .25, .05]))
    rej1 = (rng.random(n) < g('clearinghouse_rejection_rate')) & ~is_self
    rej2 = rej1 & (rng.random(n) < .22)
    T['rej1'], T['rej2'] = rej1, rej2
    T['reject1'] = T['submit1'] + td(1)
    T['resub1'] = T['reject1'] + td(rng.integers(1, 5, n))
    T['reject2'] = T['resub1'] + td(1)
    T['resub2'] = T['reject2'] + td(rng.integers(1, 4, n))
    last = np.where(rej2, T['resub2'], np.where(rej1, T['resub1'], T['submit1']))
    T['last_submit'] = last.astype(D)
    T['ch_accept'] = T['last_submit'] + td(1)
    T['payer_sub'] = T['ch_accept']
    adj_lag = gamma_days(rng, g('avg_adjudication_days'), 5, 3, 80)
    T['d_adj'] = T['payer_sub'] + td(adj_lag)
    T['d_remit'] = T['d_adj'] + td(g('avg_payment_lag_days').astype(int) + rng.integers(0, 3, n))
    T['d_post'] = T['d_remit'] + td(rng.integers(0, 3, n))
    T['days_to_submit'] = (T['submit1'] - svc).astype(int)
    T['tf_exceeded'] = ((T['payer_sub'] - svc).astype(int) > g('timely_filing_limit_days')) & ~is_self
    return T


def line_amounts(rng, claims, L, payer_df, plan_df):
    cp = L.claim_pos.values
    pidx = claims.payer_idx.values[cp]
    is_self = claims.is_self_pay.values[cp]
    B = L.billed_cents.values
    ratio = payer_df.allowed_to_billed_ratio.values.astype(float)[pidx]
    fac = np.array([R.SVC_FACTOR[s] for s in L.service_type.values])
    A = np.minimum(B, np.maximum(1, np.round(B * ratio * fac * rng.lognormal(0, .05, len(L))))).astype('int64')
    plan_i = plan_df.set_index('plan_id')
    plan_id = claims.plan_id.values[cp]
    coins = plan_i.coinsurance_rate.reindex(plan_id).values.astype(float)
    cpc = plan_i.copay_primary_care.reindex(plan_id).values.astype(float)
    csp = plan_i.copay_specialist.reindex(plan_id).values.astype(float)
    cer = plan_i.copay_emergency.reindex(plan_id).values.astype(float)
    spec = claims.spec_code.values[cp]
    copay = np.where(spec == 'ED', cer, np.where(spec == 'PC', cpc, csp)) * 100
    first_cp = (L.line_no.values == 1) & np.isin(L.service_type.values, EM_FIRST_SVC) & (copay > 0)
    P = np.where(first_cp, np.minimum(A, copay), np.round(coins * A)).astype('int64')
    P = np.where(is_self, 0, P)
    seq = payer_df.sequestration_flag.values[pidx] == 1
    O = np.where(seq, np.round(.02 * (A - P)), 0).astype('int64')
    I = A - P - O
    C = B - A
    L['allowed_cents'], L['pr_cents'], L['other_adj_cents'], L['ins_pay_cents'], L['contractual_cents'] = A, P, O, I, C
    L['copay_line_flag'] = first_cp
    L['copay_cents'] = np.where(first_cp, np.minimum(A, copay), 0).astype('int64')
    return L


def initial_denials(rng, claims, L, T, payer_df):
    n, m = len(claims), len(L)
    cp = L.claim_pos.values
    pidx = claims.payer_idx.values
    f = payer_df.denial_risk_factor.values.astype(float)[pidx]
    is_self = claims.is_self_pay.values
    D_ = R.DETECT
    c29 = T['tf_exceeded'] & (rng.random(n) < D_['CO29'])
    c27 = (~claims.elig_verified.values) & ~is_self & (rng.random(n) < D_['CO27'])
    c16 = (rng.random(n) < R.BASE_CO16 * f) & ~is_self
    claim_code = np.where(c16, 'CO-16', '')
    claim_code = np.where(c27, 'CO-27', claim_code)
    claim_code = np.where(c29, 'CO-29', claim_code)
    # PT visit limit rule (per patient per calendar year, counted on PT claims in date order)
    spec = claims.spec_code.values
    pt = np.where(spec == 'PT')[0]
    visit_no = np.zeros(n, int)
    sub = pd.DataFrame(dict(p=claims.patient_id.values[pt], y=claims.service_date.values.astype('datetime64[Y]')[pt].astype(int)))
    visit_no[pt] = sub.groupby(['p', 'y']).cumcount().values + 1
    limit = payer_df.pt_visit_limit_per_year.values.astype(float)[pidx]
    pt_exceed = (spec == 'PT') & (visit_no > limit)
    L['claim_visit_no'] = visit_no[cp]
    fl = f[cp]
    rnd = lambda: rng.random(m)
    line_code = np.full(m, '', dtype=object)
    line_code = np.where(rnd() < L.med_nec_risk.values * R.MNR_MULT * fl, 'CO-50', line_code)
    line_code = np.where(rnd() < L.bundle_risk.values * fl, 'CO-97', line_code)
    line_code = np.where(pt_exceed[cp] & (rnd() < D_['CO119']), 'CO-119', line_code)
    line_code = np.where(L.dx_mismatch_flag.values & (rnd() < D_['CO11']), 'CO-11', line_code)
    line_code = np.where(L.modifier_missing_flag.values & (rnd() < np.minimum(.95, D_['CO4'] * fl)), 'CO-4', line_code)
    pa_miss = L.prior_auth_required_flag.values & ~L._pa_obtained.values & (rnd() < D_['CO197'])
    line_code = np.where(pa_miss, 'CO-197', line_code)
    final = np.where(claim_code[cp] != '', claim_code[cp], line_code)
    final = np.where(is_self[cp], '', final)
    L['den_code1'] = final
    L['init_denied'] = final != ''
    T['claim_den_code'] = claim_code
    return L


def _appeal_sim(rng, m, den_date, aw, ad, aps_eff):
    A = {}
    gap = np.minimum(rng.integers(7, 46, m), np.maximum(aw - 1, 1).astype(int))
    A['a1s'] = den_date + td(gap)
    A['a1d'] = A['a1s'] + td(gamma_days(rng, ad, 4, 10, 150))
    A['o1'] = rng.random(m) < aps_eff
    A['r1'] = A['a1d'] + td(rng.integers(5, 26, m))
    A['p1'] = A['r1'] + td(rng.integers(0, 3, m))
    A['has2'] = (~A['o1']) & (rng.random(m) < R.LEVEL2_RATE)
    A['a2s'] = A['a1d'] + td(rng.integers(10, 31, m))
    A['a2d'] = A['a2s'] + td(gamma_days(rng, ad, 4, 10, 150))
    A['o2'] = rng.random(m) < aps_eff * .55
    A['r2'] = A['a2d'] + td(rng.integers(5, 26, m))
    A['p2'] = A['r2'] + td(rng.integers(0, 3, m))
    A['wo1'] = A['a1d'] + td(rng.integers(5, 21, m))
    A['wo2'] = A['a2d'] + td(rng.integers(5, 21, m))
    return A


def resolve(rng, di, payer_df, allow_corr):
    """di: DataFrame of denial instances. Returns (di_updated, appeals, ev_paid, wo, di2)."""
    m = len(di)
    NAT = np.datetime64('NaT', 'D')
    pidx = di.payer_idx.values
    code = di.code.values
    corr = np.array([DEN[c]['corr'] for c in code]).astype(bool) & allow_corr
    appl = np.array([DEN[c]['appeal'] for c in code]).astype(bool)
    fac = np.array([DEN[c]['factor'] for c in code])
    u = rng.random(m)
    action = np.where(corr, np.where(u < .78, 'CORR', np.where(u < .90, 'WO', 'OPEN')),
             np.where(appl, np.where(u < R.APPEAL_RATE, 'APPEAL', np.where(u < R.APPEAL_RATE + .12, 'WO', 'OPEN')),
                      np.where(u < .85, 'WO', 'OPEN')))
    di['action'] = action
    den, post = di.den_date.values.astype(D), di.post_date.values.astype(D)
    status = np.full(m, 'Open - In Follow-up', dtype=object)
    res_date = np.full(m, NAT, dtype=D)
    rec_remit = np.full(m, NAT, dtype=D); rec_post = np.full(m, NAT, dtype=D)
    rec_kind = np.full(m, '', dtype=object)
    wo_date = np.full(m, NAT, dtype=D)
    work_start = post + td(rng.integers(1, 4, m))
    # ---- write-off action
    is29 = code == 'CO-29'
    wo_sched = post + td(np.where(is29, rng.integers(7, 31, m), rng.integers(10, 61, m)))
    k = action == 'WO'
    ok = k & (wo_sched <= CUT)
    status[ok] = 'Written Off'; wo_date[ok] = wo_sched[ok]; res_date[ok] = wo_sched[ok]
    # ---- corrected claim action
    k = action == 'CORR'
    cs = post + td(rng.integers(3, 16, m))
    cadj = cs + td(1 + gamma_days(rng, payer_df.avg_adjudication_days.values.astype(float)[pidx] * .75, 5, 3, 60))
    cremit = cadj + td(payer_df.avg_payment_lag_days.values[pidx].astype(int) + rng.integers(0, 3, m))
    cpost = cremit + td(rng.integers(0, 3, m))
    redeny = rng.random(m) < R.REDENY_RATE
    di['corr_submit'] = np.where(k & (cs <= CUT), cs, NAT).astype(D)
    sub_ok = k & (cs <= CUT)
    pend = sub_ok & (cremit > CUT)
    status[pend] = 'Corrected Claim Pending'
    done = sub_ok & (cremit <= CUT)
    paid_c = done & ~redeny
    status[paid_c] = 'Recovered - Corrected Claim'
    rec_remit[paid_c] = cremit[paid_c]; rec_post[paid_c] = np.minimum(cpost, CUT)[paid_c]; rec_kind[paid_c] = 'CORRECTED'
    res_date[paid_c] = rec_post[paid_c]
    reden = done & redeny
    status[reden] = 'Re-Denied on Corrected Claim'; res_date[reden] = cremit[reden]
    # ---- appeal action
    k = action == 'APPEAL'
    aps = payer_df.appeal_success_probability.values.astype(float)[pidx]
    aw = payer_df.appeal_filing_window_days.values.astype(float)[pidx]
    ad = payer_df.avg_appeal_decision_days.values.astype(float)[pidx]
    A = _appeal_sim(rng, m, den, aw, ad, np.minimum(.95, aps * fac))
    a1_exists = k & (A['a1s'] <= CUT)
    a1_dec = a1_exists & (A['a1d'] <= CUT)
    status[a1_exists & ~a1_dec] = 'Appeal Pending'
    # level 1 overturned
    o1 = a1_dec & A['o1']
    paid1 = o1 & (A['r1'] <= CUT)
    status[o1] = 'Overturned - Payment Pending'
    status[paid1] = 'Recovered - Appeal Overturned'
    rec_remit[paid1] = A['r1'][paid1]; rec_post[paid1] = np.minimum(A['p1'], CUT)[paid1]; rec_kind[paid1] = 'APPEAL_L1'
    res_date[paid1] = rec_post[paid1]
    # level 1 upheld, no level 2
    u1 = a1_dec & ~A['o1']
    no2 = u1 & ~A['has2']
    ok = no2 & (A['wo1'] <= CUT)
    status[no2] = 'Upheld - Write-off Pending'; status[ok] = 'Written Off'; wo_date[ok] = A['wo1'][ok]; res_date[ok] = A['wo1'][ok]
    # level 2
    has2 = u1 & A['has2']
    a2_exists = has2 & (A['a2s'] <= CUT)
    a2_dec = a2_exists & (A['a2d'] <= CUT)
    status[a2_exists & ~a2_dec] = 'Appeal Pending'
    o2 = a2_dec & A['o2']
    paid2 = o2 & (A['r2'] <= CUT)
    status[o2] = 'Overturned - Payment Pending'; status[paid2] = 'Recovered - Appeal Overturned'
    rec_remit[paid2] = A['r2'][paid2]; rec_post[paid2] = np.minimum(A['p2'], CUT)[paid2]; rec_kind[paid2] = 'APPEAL_L2'
    res_date[paid2] = rec_post[paid2]
    u2 = a2_dec & ~A['o2']
    ok = u2 & (A['wo2'] <= CUT)
    status[u2] = 'Upheld - Write-off Pending'; status[ok] = 'Written Off'; wo_date[ok] = A['wo2'][ok]; res_date[ok] = A['wo2'][ok]
    di['status'], di['res_date'], di['rec_remit'], di['rec_post'], di['rec_kind'], di['wo_date'] = status, res_date, rec_remit, rec_post, rec_kind, wo_date
    di['work_start'] = work_start
    di['appeal_filed'] = a1_exists
    # ---- appeals rows
    rows = []
    for lvl, ex, dec, s, d, ov, r in ((1, a1_exists, a1_dec, A['a1s'], A['a1d'], A['o1'], A['r1']),
                                      (2, a2_exists, a2_dec, A['a2s'], A['a2d'], A['o2'], A['r2'])):
        idx = np.where(ex)[0]
        if len(idx) == 0:
            continue
        stt = np.where(dec[idx], np.where(ov[idx], 'Overturned', 'Upheld'), 'Pending Review')
        rows.append(pd.DataFrame(dict(di_pos=idx, appeal_level=lvl, submitted=s[idx], decision=np.where(dec[idx], d[idx], NAT).astype(D),
                                      appeal_status=stt, window_days=aw[idx].astype(int))))
    appeals = pd.concat(rows, ignore_index=True) if rows else pd.DataFrame()
    ev = di.loc[rec_kind != '', ['line_idx']].copy()
    ev['kind'] = rec_kind[rec_kind != '']; ev['remit_date'] = rec_remit[rec_kind != '']; ev['post_date'] = rec_post[rec_kind != '']
    ev['di_pos'] = np.where(rec_kind != '')[0]
    wo = di.loc[~pd.isna(wo_date), ['line_idx']].copy()
    wo['date'] = wo_date[~pd.isna(wo_date)]; wo['di_pos'] = np.where(~pd.isna(wo_date))[0]
    # ---- DI level 2 from re-denied corrected claims
    di2 = None
    if allow_corr:
        sel = np.where(reden)[0]
        di2 = di.iloc[sel][['line_idx', 'claim_pos', 'payer_idx']].copy().reset_index(drop=True)
        di2['parent_pos'] = sel
        di2['seq'] = 2
        c = rng.random(len(sel))
        di2['code'] = np.where(c < .55, 'CO-50', np.where(c < .80, 'CO-97', 'CO-16'))
        di2['den_date'] = cremit[sel]
        di2['post_date'] = np.minimum(cpost, CUT)[sel]
        di2['remittance_kind'] = 'CORRECTED'
    return di, appeals, ev, wo, di2
