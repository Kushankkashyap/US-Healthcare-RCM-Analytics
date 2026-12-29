"""rcm_claims.py - encounters, claims, service lines, eligibility checks and prior authorizations."""
import numpy as np
import pandas as pd
import rcm_ref as R
from rcm_masters import fmt_id

PC = R.PROCS
CODE_IDX = {p[0]: i for i, p in enumerate(PC)}
UNRELATED_DX = ['L70.0', 'K35.80', 'S72.001A', 'F31.9', 'D22.9', 'N20.0', 'I21.9', 'S52.501A', 'M75.100', 'Z12.31']


def weekday_of(days_since_epoch):
    return (days_since_epoch + 3) % 7          # Monday = 0


def _draw_dates(rng, spec_code):
    n = len(spec_code)
    span = int((R.SERVICE_END - R.SERVICE_START).astype(int)) + 1
    base = R.SERVICE_START.astype('datetime64[D]').astype(int)
    d = rng.integers(0, span, n)
    acc = np.array([1, 1, 1, 1, 1, .25, .12])
    for _ in range(8):
        wd = weekday_of(base + d)
        rej = (rng.random(n) > acc[wd]) & (spec_code != 'ED')
        if not rej.any():
            break
        d[rej] = rng.integers(0, span, rej.sum())
    return (R.SERVICE_START + d.astype('timedelta64[D]')).astype('datetime64[D]')


def build_encounters(rng, pat, cov, visit_w, spec_df, prv, fac):
    N = R.N_ENCOUNTERS
    sw = np.array([s[3] for s in R.SPECIALTIES])
    codes = np.array([s[0] for s in R.SPECIALTIES])
    spec_code = codes[rng.choice(len(codes), N, p=sw)]
    pat_idx = rng.choice(len(pat), N, p=visit_w / visit_w.sum())
    pool = rng.choice(len(pat), 1900, replace=False)
    wpt = rng.gamma(0.6, 1.0, 1900)
    m = spec_code == 'PT'
    pat_idx[m] = pool[rng.choice(1900, m.sum(), p=wpt / wpt.sum())]
    enc_date = _draw_dates(rng, spec_code)
    specs_arr = np.array([s[0] for s in R.SPECIALTIES])
    sp_i = np.searchsorted(np.sort(specs_arr), spec_code)
    for _ in range(10):
        key = pat_idx.astype('int64') * 10 ** 7 + enc_date.astype('datetime64[D]').astype('int64') * 20 + sp_i
        dup = pd.Series(key).duplicated(keep='first').values
        if not dup.any():
            break
        enc_date[dup] = enc_date[dup] + np.timedelta64(1, 'D')
        enc_date[enc_date > R.SERVICE_END] = R.SERVICE_END - np.timedelta64(7, 'D')
    order = np.lexsort((pat_idx, enc_date))
    spec_code, pat_idx, enc_date = spec_code[order], pat_idx[order], enc_date[order]

    enc = pd.DataFrame(dict(spec_code=spec_code, pat_idx=pat_idx, encounter_date=enc_date))
    enc['encounter_id'] = fmt_id('ENC', np.arange(1, N + 1), 7)
    enc['patient_id'] = pat.patient_id.values[pat_idx]
    # category by specialty
    cat = np.empty(N, dtype=object)
    for sp, lst in R.SPEC_CATS.items():
        mm = np.where(spec_code == sp)[0]
        names = [c for c, _ in lst]
        w = np.array([w for _, w in lst]); w = w / w.sum()
        cat[mm] = np.array(names)[rng.choice(len(names), len(mm), p=w)]
    enc['category'] = cat
    # provider
    prv_spec = prv.merge(spec_df[['specialty_id', 'specialty_code']], on='specialty_id')
    prov_id = np.empty(N, dtype=object)
    fac_id = np.empty(N, dtype=object)
    spec_id = np.empty(N, dtype=object)
    for sp in codes:
        pp = prv_spec[prv_spec.specialty_code == sp]
        w = rng.gamma(2.0, 1.0, len(pp)); w /= w.sum()
        mm = np.where(spec_code == sp)[0]
        ch = rng.choice(len(pp), len(mm), p=w)
        prov_id[mm] = pp.provider_id.values[ch]
        fac_id[mm] = pp.facility_id.values[ch]
        spec_id[mm] = pp.specialty_id.values[0]
    enc['provider_id'], enc['facility_id'], enc['specialty_id'] = prov_id, fac_id, spec_id
    # coverage in force on date of service
    cv = cov.sort_values(['patient_id', 'effective_date'])
    cv['k'] = cv.groupby('patient_id').cumcount()
    c1 = cv[cv.k == 0].set_index('patient_id')
    c2 = cv[cv.k == 1].set_index('patient_id')
    cov1 = c1.coverage_id.reindex(enc.patient_id).values
    cov2 = c2.coverage_id.reindex(enc.patient_id).values
    eff2 = c2.effective_date.reindex(enc.patient_id).values.astype('datetime64[D]')
    use2 = (~pd.isna(cov2)) & (enc_date >= eff2)
    enc['coverage_id'] = np.where(use2, cov2, cov1)
    # age
    dob = pat.date_of_birth.values.astype('datetime64[D]')[pat_idx]
    enc['patient_age'] = ((enc_date - dob).astype(int) / 365.25).astype(int)
    enc['new_flag'] = (enc.groupby(['patient_id', 'spec_code']).cumcount() == 0).values
    enc['first_pt_flag'] = enc.new_flag & (enc.spec_code == 'PT')
    st = rng.random(N)
    status = np.where(st < .908, 'Completed', np.where(st < .950, 'Cancelled', 'No-Show'))
    status = np.where(enc.spec_code == 'ED', 'Completed', status)
    enc['encounter_status'] = status
    return enc


def select_lines(rng, enc):
    """Return DataFrame(enc_pos, line_no, code) for COMPLETED encounters."""
    comp = np.where(enc.encounter_status.values == 'Completed')[0]
    e = enc.iloc[comp]
    out_pos, out_ln, out_code = [], [], []
    for (sp, cat, newf), g in e.groupby(['spec_code', 'category', 'new_flag']):
        pos = comp[e.index.get_indexer(g.index)]
        m = len(pos)
        cand = [i for i, p in enumerate(PC) if sp in p[2] and (p[5] == '*' or cat in p[5])]
        if sp in R.NON_EM_SPECS:
            prim = [i for i in cand if PC[i][6] == 'B' and PC[i][11] > 0]
        elif sp == 'ED':
            prim = [i for i in cand if PC[i][6] == 'P']
        else:
            prim = [i for i in cand if (PC[i][6] == 'P' and PC[i][11] > 0) or (PC[i][6] == 'B' and PC[i][3] == 'Surgical Procedure')]
        w = np.array([PC[i][11] for i in prim], dtype=float)
        for k, i in enumerate(prim):
            if PC[i][0] in ('99203', '99204', '99244', '99245'):
                w[k] *= .6 if newf else .03
            if PC[i][0] in ('99213', '99214', '99215'):
                w[k] *= 1.0
        prim_codes = np.array([PC[i][0] for i in prim])
        pc = prim_codes[rng.choice(len(prim), m, p=w / w.sum())]
        age = g.patient_age.values
        if sp == 'PC' and cat == 'PREV':
            prev_code = np.where(age >= 65, '99397', np.where(age >= 40, '99396', '99395'))
            pc = np.where(rng.random(m) < .85, prev_code, pc)
        if sp == 'PT':
            pc = np.where(g.first_pt_flag.values, '97161', pc)
        pool = [i for i in cand if (PC[i][6] == 'A' or (PC[i][6] == 'B' and PC[i][3] != 'Surgical Procedure')) and PC[i][11] > 0]
        pool_codes = np.array([PC[i][0] for i in pool]) if pool else np.array([], dtype=str)
        pool_w = np.array([PC[i][11] for i in pool], dtype=float)
        pd_ = np.array(SPEC_N[sp])
        k = rng.choice(5, m, p=pd_ / pd_.sum())
        surg_prim = np.array([PC[CODE_IDX[c]][3] == 'Surgical Procedure' and PC[CODE_IDX[c]][6] == 'B' for c in pc])
        out_pos.append(pos); out_ln.append(np.ones(m, int)); out_code.append(pc)
        if len(pool) == 0:
            continue
        # surgical primary: only pathology add-on (if available)
        if '88305' in pool_codes:
            path_rows = surg_prim & (rng.random(m) < .55)
            if path_rows.any():
                out_pos.append(pos[path_rows]); out_ln.append(np.full(path_rows.sum(), 2)); out_code.append(np.full(path_rows.sum(), '88305'))
        k = np.where(surg_prim, 0, k)
        G = np.log(pool_w)[None, :] + rng.gumbel(size=(m, len(pool)))
        G[pc[:, None] == pool_codes[None, :]] = -np.inf
        eff = len(pool) - np.isin(pc, pool_codes).astype(int)
        k = np.minimum(k, eff)
        ordr = np.argsort(-G, axis=1)
        for j in range(int(k.max()) if m else 0):
            sel = k > j
            out_pos.append(pos[sel]); out_ln.append(np.full(sel.sum(), j + 2)); out_code.append(pool_codes[ordr[sel, j]])
    lines = pd.DataFrame(dict(enc_pos=np.concatenate(out_pos), line_no=np.concatenate(out_ln), procedure_code=np.concatenate(out_code)))
    return lines.sort_values(['enc_pos', 'line_no']).reset_index(drop=True)


SPEC_N = R.SPEC_NEXTRA


def assign_diagnoses(rng, enc_c, lines):
    """enc_c: completed encounters frame (claim grain). Adds dx_1..dx_4 and line pointers / defect flags."""
    n = len(enc_c)
    cat = enc_c.category.values
    d1 = np.empty(n, dtype=object); d2 = np.full(n, '', dtype=object)
    for c, lst in R.DX_CATS.items():
        mm = np.where(cat == c)[0]
        if len(mm) == 0:
            continue
        w = 1.0 / (np.arange(len(lst)) + 1) ** 1.2; w /= w.sum()
        ch = rng.choice(len(lst), len(mm), p=w)
        d1[mm] = np.array(lst)[ch]
        if len(lst) > 1:
            alt = np.array(lst)[(ch + 1 + rng.integers(0, len(lst) - 1, len(mm))) % len(lst)]
            has2 = rng.random(len(mm)) < .35
            d2[mm[has2]] = alt[has2]
    com = np.array(R.COMORBID_DX)
    d3 = com[rng.integers(0, len(com), n)].astype(object)
    d3 = np.where(rng.random(n) < .5, d3, '')
    d3 = np.where((d3 == d1) | (d3 == d2), '', d3)
    d4 = com[rng.integers(0, len(com), n)].astype(object)
    d4 = np.where(rng.random(n) < .15, d4, '')
    d4 = np.where((d4 == d1) | (d4 == d2) | (d4 == d3), '', d4)
    # line-level defects / pointers
    L = lines
    nl = len(L)
    ptr = np.ones(nl, dtype=int)
    has2_line = (d2 != '')[L.claim_pos.values]
    ptr = np.where((L.line_no.values > 1) & has2_line & (rng.random(nl) < .4), 2, 1)
    mismatch = rng.random(nl) < R.DX_MISMATCH_RATE
    first_mm = pd.Series(mismatch).groupby(L.claim_pos.values).cumsum().values == 1
    mismatch = mismatch & first_mm          # at most one mismatched line per claim
    L['dx_mismatch_flag'] = mismatch
    ptr = np.where(mismatch, 4, ptr)
    L['dx_pointer'] = ptr
    # claims with a mismatched line get an unrelated dx in slot 4 that is NOT valid for that procedure
    bridge_pairs = R.BRIDGE_SET
    mm_rows = np.where(mismatch)[0]
    for r in mm_rows:
        cp = L.claim_pos.values[r]
        proc = L.procedure_code.values[r]
        pool = [x for x in UNRELATED_DX if (proc, x) not in bridge_pairs]
        d4[cp] = pool[rng.integers(0, len(pool))]
    return d1, d2, d3, d4


def build_claims_and_lines(rng, enc, cov, plan_df, payer_df, fac, proc_df):
    lines = select_lines(rng, enc)
    comp_pos = np.where(enc.encounter_status.values == 'Completed')[0]
    pos_to_claim = np.full(len(enc), -1)
    pos_to_claim[comp_pos] = np.arange(len(comp_pos))
    lines['claim_pos'] = pos_to_claim[lines.enc_pos.values]
    enc_c = enc.iloc[comp_pos].reset_index(drop=True)
    d1, d2, d3, d4 = assign_diagnoses(rng, enc_c, lines)
    nc = len(enc_c)
    # facility attributes
    fac_i = fac.set_index('facility_id')
    ftype = fac_i.facility_type.reindex(enc_c.facility_id).values
    fmult = fac_i.charge_multiplier.reindex(enc_c.facility_id).values.astype(float)
    # procedure attrs
    L = lines
    ci = np.array([CODE_IDX[c] for c in L.procedure_code.values])
    umin = np.array([p[12] for p in PC])[ci]; umax = np.array([p[13] for p in PC])[ci]
    units = rng.integers(umin, umax + 1)
    base = np.array([p[4] for p in PC], dtype=float)[ci]
    svc = np.array([p[3] for p in PC])[ci]
    rule = np.array([p[8] for p in PC])[ci]
    pa_flag = np.array([p[7] for p in PC])[ci]
    mnr = np.array([p[9] for p in PC], dtype=float)[ci]
    br = np.array([p[10] for p in PC], dtype=float)[ci]
    cp = L.claim_pos.values
    price = base * fmult[cp] * rng.uniform(.97, 1.03, len(L))
    L['units'] = units
    L['billed_cents'] = np.round(price * units * 100).astype('int64')
    L['service_type'] = svc
    L['med_nec_risk'] = mnr
    L['bundle_risk'] = br
    # modifiers
    is_proc = (svc == 'Surgical Procedure') & ~np.isin(L.procedure_code.values, list(R.EM_CODES))
    claim_has_proc = np.zeros(nc, bool); claim_has_proc[cp[is_proc]] = True
    isem = np.isin(L.procedure_code.values, list(R.EM_CODES))
    mod = np.where((rule == '25C') & isem & claim_has_proc[cp], '25', '')
    mod = np.where(rule == 'GP', 'GP', mod)
    mod = np.where((rule == '26H') & (ftype[cp] == 'Hospital Outpatient'), '26', mod)
    mod = np.where(rule == 'LR', np.where(rng.random(len(L)) < .5, 'RT', 'LT'), mod)
    L['modifier_expected'] = mod
    miss = (mod != '') & (rng.random(len(L)) < R.MODIFIER_ERROR_RATE)
    L['modifier_1'] = np.where(miss, '', mod)
    L['modifier_missing_flag'] = miss
    # payer / plan per claim
    cvi = cov.set_index('coverage_id')
    payer_id = cvi.payer_id.reindex(enc_c.coverage_id).values
    plan_id = cvi.plan_id.reindex(enc_c.coverage_id).values
    # prior auth
    pay_i = payer_df.set_index('payer_id')
    pa_rate = pay_i.prior_auth_policy_rate.reindex(payer_id).values.astype(float)
    pa_line = (pa_flag == 1) & (rng.random(len(L)) < pa_rate[cp]) & (svc != 'Emergency Service')
    claim_pa = np.zeros(nc, bool); claim_pa[cp[pa_line]] = True
    pa_obtained = rng.random(nc) < R.PA_OBTAINED_RATE
    L['prior_auth_required_flag'] = pa_line
    L['_pa_obtained'] = pa_obtained[cp]
    return enc_c, L, dict(d1=d1, d2=d2, d3=d3, d4=d4, payer_id=payer_id, plan_id=plan_id, ftype=ftype, claim_pa=claim_pa, pa_obtained=pa_obtained)


def build_eligibility(rng, enc, enc_c_info, pat, payer_df, cov, plan_df):
    n = len(enc)
    cvi = cov.set_index('coverage_id')
    payer_id = cvi.payer_id.reindex(enc.coverage_id).values
    ptype = payer_df.set_index('payer_id').payer_type.reindex(payer_id).values
    selfpay = ptype == 'Self-Pay'
    first_enc = enc.groupby('patient_id').encounter_date.min()
    reg = (first_enc.reindex(pat.patient_id).values.astype('datetime64[D]') - rng.integers(0, 46, len(pat)).astype('timedelta64[D]'))
    reg = np.where(pd.isna(reg), np.datetime64('2023-06-01') + rng.integers(0, 900, len(pat)).astype('timedelta64[D]'), reg)
    reg = np.maximum(reg.astype('datetime64[D]'), np.datetime64('2023-06-01'))
    reg_by_pat = pd.Series(reg, index=pat.patient_id)
    regd = reg_by_pat.reindex(enc.patient_id).values.astype('datetime64[D]')
    chk1 = np.maximum(regd, enc.encounter_date.values - rng.integers(0, 4, n).astype('timedelta64[D]'))
    r = rng.random(n)
    res1 = np.where(r < R.ELIG_FAIL_RATE * .5, 'Inactive', np.where(r < R.ELIG_FAIL_RATE * .8, 'Member Not Found',
           np.where(r < R.ELIG_FAIL_RATE, 'Plan Mismatch', 'Active')))
    res1 = np.where(selfpay, 'Self-Pay - No Coverage', res1)
    failed = (res1 != 'Active') & ~selfpay
    recheck_ok = failed & (rng.random(n) < R.ELIG_RECHECK_SUCCESS)
    verified = ~failed | recheck_ok
    verified = np.where(selfpay, True, verified)
    plan_i = plan_df.set_index('plan_id')
    plan_id = cvi.plan_id.reindex(enc.coverage_id).values
    coins = plan_i.coinsurance_rate.reindex(plan_id).values.astype(float)
    method = rng.choice(['270/271 EDI', 'Payer Portal', 'Phone'], n, p=[.78, .17, .05])
    base = pd.DataFrame(dict(encounter_id=enc.encounter_id.values, patient_id=enc.patient_id.values, coverage_id=enc.coverage_id.values,
                             payer_id=payer_id, check_sequence=1, check_date=chk1, check_method=method, result_status=res1,
                             coinsurance_rate=coins, deductible_remaining=np.where(selfpay, 0, np.round(rng.gamma(2, 300, n), 2)),
                             response_seconds=np.round(rng.gamma(2, 3, n), 1)))
    f = np.where(failed)[0]
    chk2 = np.minimum(base.check_date.values[f] + rng.integers(0, 3, len(f)).astype('timedelta64[D]'), enc.encounter_date.values[f])
    chk2 = np.maximum(chk2, base.check_date.values[f])
    second = base.iloc[f].copy()
    second['check_sequence'] = 2
    second['check_date'] = chk2
    second['check_method'] = np.where(rng.random(len(f)) < .6, 'Phone', 'Payer Portal')
    second['result_status'] = np.where(recheck_ok[f], 'Active', np.where(rng.random(len(f)) < .5, 'Inactive', 'Member Not Found'))
    elig = pd.concat([base, second], ignore_index=True).sort_values(['encounter_id', 'check_sequence']).reset_index(drop=True)
    elig['eligibility_check_id'] = fmt_id('ELG', np.arange(1, len(elig) + 1), 7)
    elig['eligibility_verified_flag'] = (elig.result_status.isin(['Active', 'Self-Pay - No Coverage'])).astype(int)
    return elig, pd.Series(verified, index=enc.encounter_id.values), reg_by_pat
