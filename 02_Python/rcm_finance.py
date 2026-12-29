"""rcm_finance.py - builds financial transactions (remittance events, allocations, adjustments,
patient responsibility transfers, patient payments, refunds, reversals, write-offs)."""
import numpy as np
import pandas as pd
import rcm_ref as R
from rcm_lifecycle import td, gamma_days, CUT, D

NAT = np.datetime64('NaT', 'D')


def alloc_cum(claim_pos_pay, cum_amt, lw):
    """Allocate cumulative payment amounts (one row per claim) across that claim's lines proportional to weights.
    lw: DataFrame(claim_pos, line_idx, w). Returns DataFrame(claim_pos, line_idx, alloc)."""
    pay = pd.DataFrame(dict(claim_pos=claim_pos_pay, X=cum_amt))
    j = lw.merge(pay, on='claim_pos')
    W = j.groupby('claim_pos').w.transform('sum').values
    j['alloc'] = (j.X.values * j.w.values) // np.maximum(W, 1)
    rem = j.X.values - j.groupby('claim_pos').alloc.transform('sum').values
    j['rem'] = rem
    j['is_max'] = j.groupby('claim_pos').w.transform('max').values == j.w.values
    j['first_max'] = j.is_max & (j.groupby(['claim_pos', 'is_max']).cumcount().values == 0)
    j['alloc'] = j.alloc + np.where(j.first_max, j.rem, 0)
    return j[['claim_pos', 'line_idx', 'alloc']]


def build_events(rng, claims, L, T, payer_df, di1, ev1, di2, ev2):
    """Assemble line-level adjudication events (INITIAL / CORRECTED / APPEAL)."""
    cp = L.claim_pos.values
    is_self = claims.is_self_pay.values[cp]
    rem_ok = (T['d_remit'][cp] <= CUT) & ~is_self
    rows = []
    idx = np.where(rem_ok)[0]
    rows.append(pd.DataFrame(dict(line_idx=idx, kind='INITIAL', remit_date=T['d_remit'][cp][idx], post_date=T['d_post_eff'][cp][idx],
                                  outcome=np.where(L.init_denied.values[idx], 'DENIED', 'PAID'))))
    # corrected-claim recoveries and re-denials, appeal payments
    for ev in (ev1, ev2):
        if len(ev):
            rows.append(pd.DataFrame(dict(line_idx=ev.line_idx.values, kind=ev.kind.values, remit_date=ev.remit_date.values,
                                          post_date=ev.post_date.values, outcome='PAID')))
    if di2 is not None and len(di2):
        rows.append(pd.DataFrame(dict(line_idx=di2.line_idx.values, kind='CORRECTED', remit_date=di2.den_date.values,
                                      post_date=di2.post_date.values, outcome='DENIED')))
    EV = pd.concat(rows, ignore_index=True)
    EV['claim_pos'] = cp[EV.line_idx.values]
    ln = EV.line_idx.values
    paid = EV.outcome.values == 'PAID'
    for col, src in (('B', 'billed_cents'), ('A', 'allowed_cents'), ('C', 'contractual_cents'), ('O', 'other_adj_cents'),
                     ('P', 'pr_cents'), ('I', 'ins_pay_cents')):
        EV[col] = np.where(paid, L[src].values[ln], 0).astype('int64')
    EV['denied'] = np.where(~paid, L.billed_cents.values[ln], 0).astype('int64')
    EV['billed_in_event'] = L.billed_cents.values[ln]
    return EV


def patient_side(rng, claims, L, T, EV, payer_df):
    """Patient payments (POS + statement payments), refunds, write-offs, self-pay discount."""
    nclaim = len(claims)
    cp = L.claim_pos.values
    pidx = claims.payer_idx.values
    is_self = claims.is_self_pay.values
    NL = len(L)
    out = {}
    # ---- patient-responsibility base per line (PAID events only, excluding corrections)
    paid = EV[(EV.outcome == 'PAID') & EV.kind.isin(['INITIAL', 'CORRECTED', 'APPEAL_L1', 'APPEAL_L2'])]
    pr_line = np.zeros(NL, 'int64'); pr_line[paid.line_idx.values] = paid.P.values
    post_line = np.full(NL, NAT, dtype=D); post_line[paid.line_idx.values] = paid.post_date.values
    # self-pay: patient responsibility = allowed (after discount)
    sp_line = is_self[cp]
    pr_line = np.where(sp_line, L.allowed_cents.values, pr_line)
    pr_claim = np.bincount(cp, weights=pr_line, minlength=nclaim).astype('int64')
    lastpr = np.full(nclaim, -1, dtype='int64')
    valid = (pr_line > 0) & ~pd.isna(post_line) & ~sp_line
    np.maximum.at(lastpr, cp[valid], post_line[valid].astype('int64'))
    has_pr = pr_claim > 0
    stmt = np.full(nclaim, NAT, dtype=D)
    pp_ = np.where(has_pr & ~is_self & (lastpr >= 0))[0]
    stmt[pp_] = lastpr[pp_].astype('datetime64[D]') + td(rng.integers(2, 8, len(pp_)))
    sp_ = np.where(has_pr & is_self)[0]
    stmt[sp_] = T['created'][sp_] + td(rng.integers(3, 9, len(sp_)))
    T['stmt'] = stmt
    # ---- self-pay discount adjustment rows (contractual-like) at statement date
    sp_lines = np.where(sp_line & (stmt[cp] <= CUT))[0]
    disc = pd.DataFrame(dict(line_idx=sp_lines, date=stmt[cp][sp_lines], amount=L.contractual_cents.values[sp_lines]))
    out['sp_discount'] = disc[disc.amount > 0].reset_index(drop=True)
    # ---- POS copay collections (payer claims)
    initial_pr = np.bincount(cp, weights=np.where(~L.init_denied.values & ~sp_line, L.pr_cents.values, 0), minlength=nclaim).astype('int64')
    copay_claim = np.bincount(cp, weights=L.copay_cents.values, minlength=nclaim).astype('int64')
    pos_flag = (~is_self) & (copay_claim > 0) & (initial_pr > 0) & (rng.random(nclaim) < .7)
    pos_amt = np.where(pos_flag, np.minimum(copay_claim, initial_pr), 0)
    pos_idx = np.where(pos_flag)[0]
    svc = claims.service_date.values.astype(D)
    applied = pos_flag & (T['d_remit'] <= CUT)
    pos_rows = pd.DataFrame(dict(claim_pos=pos_idx, payment_date=svc[pos_idx], posting_date=svc[pos_idx], amount=pos_amt[pos_idx],
                                 payment_type='POS Copay', installment=0, applied_date=np.where(applied[pos_idx], T['d_post_eff'][pos_idx], NAT).astype(D)))
    # POS allocation weights: lines paid at INITIAL
    ev_init = EV[(EV.kind == 'INITIAL') & (EV.outcome == 'PAID') & EV.claim_pos.isin(pos_idx[applied[pos_idx]])]
    lw_pos = pd.DataFrame(dict(claim_pos=ev_init.claim_pos.values, line_idx=ev_init.line_idx.values, w=ev_init.P.values))
    lw_pos = lw_pos[lw_pos.w > 0]
    ap = pos_rows[~pos_rows.applied_date.isna()]
    pos_alloc = alloc_cum(ap.claim_pos.values, ap.amount.values, lw_pos)
    pos_alloc = pos_alloc.merge(ap.reset_index()[['claim_pos', 'index', 'applied_date']], on='claim_pos')
    pos_alloc = pos_alloc.rename(columns={'index': 'pp_row', 'applied_date': 'posting_date'})
    pos_alloc = pos_alloc[pos_alloc.alloc > 0]
    pos_line = np.zeros(NL, 'int64'); pos_line[pos_alloc.line_idx.values] = pos_alloc.alloc.values
    # ---- statement payments
    w_line = pr_line - pos_line
    rem_claim = np.bincount(cp, weights=w_line, minlength=nclaim).astype('int64')
    cls_u = rng.random(nclaim)
    full_p = payer_df.patient_full_pay_probability.values.astype(float)[pidx]
    cls = np.where(cls_u < full_p, 'FULL', np.where(cls_u < full_p + .15, 'PARTIAL', 'NONE'))
    active = np.where((rem_claim > 0) & ~pd.isna(stmt))[0]
    total_pay = np.where(cls == 'FULL', rem_claim, np.where(cls == 'PARTIAL', np.round(rem_claim * rng.uniform(.25, .75, nclaim)), 0)).astype('int64')
    two = (cls == 'FULL') & (rng.random(nclaim) < .35) & (rem_claim > 2000)
    share = rng.uniform(.4, .7, nclaim)
    amt1 = np.where(two, np.round(total_pay * share), total_pay).astype('int64')
    amt2 = np.where(two, total_pay - amt1, 0)
    d1 = stmt + td(5 + gamma_days(rng, 14, 2, 0, 90))
    d2 = d1 + td(rng.integers(20, 46, nclaim))
    inst = []
    for k, (amt, dd) in enumerate(((amt1, d1), (amt2, d2)), start=1):
        sel = active[(amt[active] > 0) & (dd[active] <= CUT)]
        inst.append(pd.DataFrame(dict(claim_pos=sel, payment_date=dd[sel], amount=amt[sel], installment=k)))
    inst = pd.concat(inst, ignore_index=True).sort_values(['claim_pos', 'installment']).reset_index(drop=True)
    inst['posting_date'] = np.minimum(inst.payment_date.values + td(rng.integers(0, 3, len(inst))), CUT)
    inst['payment_type'] = 'Patient Payment'
    inst['cum'] = inst.groupby('claim_pos').amount.cumsum().values
    inst['prev_cum'] = inst.cum - inst.amount
    lw = pd.DataFrame(dict(claim_pos=cp, line_idx=np.arange(NL), w=w_line))
    lw = lw[lw.w > 0]
    inst['pp_key'] = np.arange(len(inst))
    ca = alloc_installments(inst, lw)
    # ---- write-offs for unpaid remainder (PARTIAL / NONE classes only)
    paid_claim = inst.groupby('claim_pos').amount.sum().reindex(range(nclaim)).fillna(0).values.astype('int64')
    rem_after = rem_claim - paid_claim
    wo_c = np.where((cls != 'FULL') & (rem_after > 0) & ~pd.isna(stmt))[0]
    sb = rem_after[wo_c] < 500
    wo_d = stmt[wo_c] + td(np.where(sb, rng.integers(45, 91, len(wo_c)), rng.integers(100, 181, len(wo_c))))
    last_pay_dt = inst.groupby('claim_pos').payment_date.max().reindex(wo_c).values.astype(D)
    wo_d = np.where(pd.isna(last_pay_dt), wo_d, np.maximum(wo_d, last_pay_dt + td(30))).astype(D)
    keep = wo_d <= CUT
    wo_c, wo_d, sb = wo_c[keep], wo_d[keep], sb[keep]
    wo_df = pd.DataFrame(dict(claim_pos=wo_c, date=wo_d, wo_type=np.where(sb, 'Small Balance Write-off', 'Bad Debt Write-off')))
    # line allocation totals of statement payments
    alloc_tot = np.zeros(NL, 'int64')
    np.add.at(alloc_tot, ca.line_idx.values, ca.alloc.values)
    line_rem = w_line - alloc_tot
    lwo = pd.DataFrame(dict(line_idx=np.arange(NL), claim_pos=cp, rem=line_rem)).merge(wo_df, on='claim_pos')
    lwo = lwo[lwo.rem > 0].rename(columns={'rem': 'amount'})
    out.update(dict(pos_rows=pos_rows, pos_alloc=pos_alloc, inst=inst, inst_alloc=ca, wo_patient=lwo, cls=cls, pr_line=pr_line,
                    pos_line=pos_line, w_line=w_line, rem_claim=rem_claim, two=two))
    return out


def alloc_installments(inst, lw):
    # cumulative allocation for 'cum' and 'prev_cum', keyed by pp_key (row key) - vectorised through merge on claim
    parts = []
    for col, sign in (('cum', 1), ('prev_cum', -1)):
        x = inst[['claim_pos', 'pp_key', col, 'posting_date']].rename(columns={col: 'X'})
        j = lw.merge(x, on='claim_pos')
        W = j.groupby('pp_key').w.transform('sum').values
        j['alloc'] = (j.X.values * j.w.values) // np.maximum(W, 1)
        rem = j.X.values - j.groupby('pp_key').alloc.transform('sum').values
        mx = j.groupby('pp_key').w.transform('max').values == j.w.values
        fm = mx & (j.assign(mx=mx).groupby(['pp_key', 'mx']).cumcount().values == 0)
        j['alloc'] = (j.alloc + np.where(fm, rem, 0)) * sign
        parts.append(j[['claim_pos', 'line_idx', 'pp_key', 'posting_date', 'alloc']])
    allp = pd.concat(parts)
    res = allp.groupby(['claim_pos', 'line_idx', 'pp_key', 'posting_date'], as_index=False).alloc.sum()
    return res[res.alloc != 0].reset_index(drop=True)


def special_events(rng, claims, L, T, EV, PS):
    """Explicit reversal / corrected-payment (R1) and patient-responsibility-recalculation + refund (R2) transactions."""
    nclaim, NL = len(claims), len(L)
    cp = L.claim_pos.values
    is_self = claims.is_self_pay.values
    inst = PS['inst']
    paid_claim = inst.groupby('claim_pos').amount.sum().reindex(range(nclaim)).fillna(0).values.astype('int64')
    last_pay = inst.groupby('claim_pos').payment_date.max().reindex(range(nclaim)).values.astype(D)
    pr_line, rem_claim, cls = PS['pr_line'], PS['rem_claim'], PS['cls']
    # ---------------- R2: PR recalculation after patient paid in full -> insurance pays more, patient refunded
    elig2 = (~is_self) & (cls == 'FULL') & (rem_claim > 0) & (paid_claim == rem_claim) & (rng.random(nclaim) < .014)
    c2 = np.where(elig2)[0]
    lines_df = pd.DataFrame(dict(line_idx=np.arange(NL), claim_pos=cp, pr=pr_line))
    best = lines_df[lines_df.claim_pos.isin(c2)].sort_values(['claim_pos', 'pr'], ascending=[True, False]).drop_duplicates('claim_pos')
    best = best[best.pr >= 2000]
    d = np.round(best.pr.values * rng.uniform(.15, .5, len(best))).astype('int64')
    lastpr_dt = EV[EV.outcome == 'PAID'].groupby('claim_pos').post_date.max().reindex(best.claim_pos.values).values.astype(D)
    base_dt = np.maximum(last_pay[best.claim_pos.values], lastpr_dt)
    rc = base_dt + td(rng.integers(15, 61, len(best)))
    ok = rc <= CUT
    best, d, rc = best[ok], d[ok], rc[ok]
    post_c = np.minimum(rc + td(rng.integers(0, 3, len(best))), CUT)
    z = np.zeros(len(best), 'int64')
    ev2 = pd.DataFrame(dict(line_idx=best.line_idx.values, kind='PR_CORRECTION', remit_date=rc, post_date=post_c, outcome='PAID',
                            claim_pos=best.claim_pos.values, B=z, A=z, C=z, O=z, P=-d, I=d, denied=z, billed_in_event=z))
    rf = post_c + td(rng.integers(5, 21, len(best)))
    rok = rf <= CUT
    refunds = pd.DataFrame(dict(claim_pos=best.claim_pos.values[rok], line_idx=best.line_idx.values[rok], payment_date=rf[rok],
                                posting_date=rf[rok], amount=-d[rok], payment_type='Patient Refund'))
    # ---------------- R1: payer reverses payment (recoupment) and later re-pays (corrected payment)
    init = EV[EV.kind == 'INITIAL']
    nline = pd.Series(1, index=np.arange(NL)).groupby(cp).sum().reindex(range(nclaim)).values
    paid_init = init[init.outcome == 'PAID'].groupby('claim_pos').size().reindex(range(nclaim)).fillna(0).values
    all_paid = (paid_init == nline) & (paid_init > 0)
    in_r2 = np.zeros(nclaim, bool); in_r2[best.claim_pos.values] = True
    el1 = all_paid & ~is_self & ~in_r2 & (rng.random(nclaim) < .014)
    sel = init[init.claim_pos.isin(np.where(el1)[0]) & (init.I > 0)].copy()
    rv_claim = pd.Series(T['d_post_eff'][sel.claim_pos.values] + td(rng.integers(30, 151, len(sel))), index=sel.index)
    # one date per claim
    rv_by_claim = pd.Series(rv_claim.values, index=sel.claim_pos.values).groupby(level=0).first()
    rv = rv_by_claim.reindex(sel.claim_pos.values).values.astype(D)
    rp_by_claim = pd.Series((rv_by_claim.values + td(rng.integers(10, 46, len(rv_by_claim)))), index=rv_by_claim.index)
    rp = rp_by_claim.reindex(sel.claim_pos.values).values.astype(D)
    keep = rv <= CUT
    sel, rv, rp = sel[keep], rv[keep], rp[keep]
    z = np.zeros(len(sel), 'int64')
    jit = rng.integers(0, 3, len(sel))
    rev = pd.DataFrame(dict(line_idx=sel.line_idx.values, kind='REVERSAL', remit_date=rv, post_date=np.minimum(rv + td(jit), CUT), outcome='PAID',
                            claim_pos=sel.claim_pos.values, B=z, A=z, C=z, O=z, P=z, I=-sel.I.values, denied=z, billed_in_event=z))
    k2 = rp <= CUT
    rep = pd.DataFrame(dict(line_idx=sel.line_idx.values[k2], kind='REPROCESS', remit_date=rp[k2], post_date=np.minimum(rp[k2] + td(jit[k2]), CUT), outcome='PAID',
                            claim_pos=sel.claim_pos.values[k2], B=z[k2], A=z[k2], C=z[k2], O=z[k2], P=z[k2], I=sel.I.values[k2], denied=z[k2], billed_in_event=z[k2]))
    return pd.concat([ev2, rev, rep], ignore_index=True), refunds
