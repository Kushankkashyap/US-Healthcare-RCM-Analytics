"""rcm_ops.py - claim status history, clearinghouse events, work queue, AR ledger and AR snapshots."""
import numpy as np
import pandas as pd
import rcm_ref as R
from rcm_lifecycle import CUT, D, td
from rcm_masters import fmt_id

NAT = np.datetime64('NaT', 'D')
RANK = {'Created': 1, 'Scrub Failed': 2, 'Scrub Passed': 3, 'Submitted to Clearinghouse': 4, 'Clearinghouse Rejected': 5,
        'Resubmitted to Clearinghouse': 6, 'Clearinghouse Accepted': 7, 'Submitted to Payer': 8, 'Adjudicated - Paid': 9,
        'Adjudicated - Partially Paid': 9, 'Adjudicated - Denied': 9, 'ERA Posted': 10, 'In Denial Management': 20,
        'Corrected Claim Submitted': 21, 'Appeal Submitted': 22, 'Appeal Overturned': 23, 'Appeal Upheld': 23,
        'Written Off - Denial': 24, 'Payment Reversed': 25, 'Corrected Payment Posted': 26, 'Patient Responsibility Adjusted': 27,
        'Patient Billed': 30, 'Patient Payment Posted': 31, 'Patient Refund Issued': 32, 'Written Off - Patient Balance': 33, 'Closed': 99}
PRE_ADJ_EDGES = {('Created', 'Scrub Failed'), ('Created', 'Scrub Passed'), ('Scrub Failed', 'Scrub Passed'), ('Scrub Passed', 'Submitted to Clearinghouse'),
                 ('Submitted to Clearinghouse', 'Clearinghouse Rejected'), ('Submitted to Clearinghouse', 'Clearinghouse Accepted'),
                 ('Clearinghouse Rejected', 'Resubmitted to Clearinghouse'), ('Resubmitted to Clearinghouse', 'Clearinghouse Rejected'),
                 ('Resubmitted to Clearinghouse', 'Clearinghouse Accepted'), ('Clearinghouse Accepted', 'Submitted to Payer'),
                 ('Submitted to Payer', 'Adjudicated - Paid'), ('Submitted to Payer', 'Adjudicated - Partially Paid'),
                 ('Submitted to Payer', 'Adjudicated - Denied'), ('Created', 'Patient Billed')}
POST_SET = {s for s, r in RANK.items() if 10 <= r < 99}
ERA_KIND_STATUS = {'INITIAL': 'ERA Posted', 'CORRECTED': 'ERA Posted', 'APPEAL_L1': 'ERA Posted', 'APPEAL_L2': 'ERA Posted',
                   'REVERSAL': 'Payment Reversed', 'REPROCESS': 'Corrected Payment Posted', 'PR_CORRECTION': 'Patient Responsibility Adjusted'}
REJECT_REASONS = ['Invalid or missing subscriber member ID', 'Missing rendering provider NPI', 'Invalid diagnosis pointer', 'Subscriber date of birth mismatch',
                  'Payer ID not recognized', 'Missing service facility information', 'Claim format / syntax error']


def ev_frame(claim_pos, date, status):
    d = pd.DataFrame(dict(claim_pos=np.asarray(claim_pos), event_date=np.asarray(date).astype(D), status=status))
    return d[d.event_date <= CUT]


def build_status_events(claims, L, T, EV, DI, AP, WO, PS, refunds, alloc_pat):
    n = len(claims)
    is_self = claims.is_self_pay.values
    pay = np.where(~is_self)[0]
    parts = [ev_frame(np.arange(n), T['created'], 'Created')]
    sf = pay[T['scrub_failed'][pay]]
    parts.append(ev_frame(sf, T['created'][sf], 'Scrub Failed'))
    parts += [ev_frame(pay, T['scrub_pass'][pay], 'Scrub Passed'), ev_frame(pay, T['submit1'][pay], 'Submitted to Clearinghouse')]
    r1 = pay[T['rej1'][pay]]; r2 = pay[T['rej2'][pay]]
    parts += [ev_frame(r1, T['reject1'][r1], 'Clearinghouse Rejected'), ev_frame(r1, T['resub1'][r1], 'Resubmitted to Clearinghouse'),
              ev_frame(r2, T['reject2'][r2], 'Clearinghouse Rejected'), ev_frame(r2, T['resub2'][r2], 'Resubmitted to Clearinghouse'),
              ev_frame(pay, T['ch_accept'][pay], 'Clearinghouse Accepted'), ev_frame(pay, T['payer_sub'][pay], 'Submitted to Payer')]
    cp = L.claim_pos.values
    nden = np.bincount(cp, weights=L.init_denied.values.astype(int), minlength=n)
    nl = np.bincount(cp, minlength=n)
    adj_status = np.where(nden == nl, 'Adjudicated - Denied', np.where(nden > 0, 'Adjudicated - Partially Paid', 'Adjudicated - Paid'))
    parts.append(ev_frame(pay, T['d_adj'][pay], adj_status[pay]))
    e = EV.drop_duplicates(['claim_pos', 'kind', 'post_date'])
    parts.append(ev_frame(e.claim_pos.values, e.post_date.values, e.kind.map(ERA_KIND_STATUS).values))
    ws = DI.groupby('claim_pos').work_start.min()
    parts.append(ev_frame(ws.index.values, ws.values, 'In Denial Management'))
    cs = DI[~pd.isna(DI.corr_submit)].drop_duplicates(['claim_pos', 'corr_submit'])
    parts.append(ev_frame(cs.claim_pos.values, cs.corr_submit.values, 'Corrected Claim Submitted'))
    if len(AP):
        a = AP.copy(); a['claim_pos'] = DI.claim_pos.values[a.di_pos.values]
        s = a.drop_duplicates(['claim_pos', 'submitted'])
        parts.append(ev_frame(s.claim_pos.values, s.submitted.values, 'Appeal Submitted'))
        d = a[~pd.isna(a.decision)].drop_duplicates(['claim_pos', 'decision', 'appeal_status'])
        parts.append(ev_frame(d.claim_pos.values, d.decision.values, np.where(d.appeal_status.values == 'Overturned', 'Appeal Overturned', 'Appeal Upheld')))
    if len(WO):
        w = WO.drop_duplicates(['claim_pos', 'date'])
        parts.append(ev_frame(w.claim_pos.values, w.date.values, 'Written Off - Denial'))
    st = np.where(~pd.isna(T['stmt']))[0]
    parts.append(ev_frame(st, T['stmt'][st], 'Patient Billed'))
    ap_ = alloc_pat[alloc_pat.allocated_amount > 0].drop_duplicates(['claim_pos', 'posting_date'])
    parts.append(ev_frame(ap_.claim_pos.values, ap_.posting_date.values, 'Patient Payment Posted'))
    rf = alloc_pat[alloc_pat.allocated_amount < 0].drop_duplicates(['claim_pos', 'posting_date'])
    parts.append(ev_frame(rf.claim_pos.values, rf.posting_date.values, 'Patient Refund Issued'))
    pw = PS['wo_patient'].drop_duplicates(['claim_pos', 'date'])
    parts.append(ev_frame(pw.claim_pos.values, pw.date.values, 'Written Off - Patient Balance'))
    S = pd.concat(parts, ignore_index=True)
    S['rank'] = S.status.map(RANK)
    S = S.drop_duplicates(['claim_pos', 'event_date', 'status'])
    S = S.sort_values(['claim_pos', 'event_date', 'rank']).reset_index(drop=True)
    return S


def build_ch_events(rng, claims, T, DI, claim_ids, payer_ids):
    pay = np.where(~claims.is_self_pay.values)[0]
    rows = []

    def add(cp, d, typ, code, sub, reason=None):
        d = np.asarray(d).astype(D)
        m = d <= CUT
        sub = np.asarray(sub)[m] if np.ndim(sub) > 0 else sub
        rows.append(pd.DataFrame(dict(claim_pos=np.asarray(cp)[m], event_date=d[m], event_type=typ, status_code=code, submission_number=sub,
                                      rejection_reason=(np.asarray(reason)[m] if reason is not None else None))))
    add(pay, T['submit1'][pay], 'Claim Submitted', 'A1 Received', 1)
    r1 = pay[T['rej1'][pay]]; r2 = pay[T['rej2'][pay]]
    add(r1, T['reject1'][r1], 'Claim Rejected', 'A3 Returned Unprocessable', 1, np.array(REJECT_REASONS)[rng.integers(0, len(REJECT_REASONS), len(r1))])
    add(r1, T['resub1'][r1], 'Claim Resubmitted', 'A1 Received', 2)
    add(r2, T['reject2'][r2], 'Claim Rejected', 'A3 Returned Unprocessable', 2, np.array(REJECT_REASONS)[rng.integers(0, len(REJECT_REASONS), len(r2))])
    add(r2, T['resub2'][r2], 'Claim Resubmitted', 'A1 Received', 3)
    add(pay, T['ch_accept'][pay], 'Claim Accepted by Clearinghouse', 'A2 Accepted', 1 + T['rej1'][pay] + T['rej2'][pay])
    add(pay, T['payer_sub'][pay], 'Claim Forwarded to Payer', 'FWD Sent', 1 + T['rej1'][pay] + T['rej2'][pay])
    cs = DI[~pd.isna(DI.corr_submit)].drop_duplicates(['claim_pos', 'corr_submit'])
    if len(cs):
        d0 = cs.corr_submit.values.astype(D)
        add(cs.claim_pos.values, d0, 'Corrected Claim Submitted', 'A1 Received', 1)
        add(cs.claim_pos.values, d0 + td(1), 'Claim Accepted by Clearinghouse', 'A2 Accepted', 1)
        add(cs.claim_pos.values, d0 + td(1), 'Claim Forwarded to Payer', 'FWD Sent', 1)
    ch = pd.concat(rows, ignore_index=True)
    ch['ord'] = ch.event_type.map({'Claim Submitted': 1, 'Corrected Claim Submitted': 1, 'Claim Rejected': 2, 'Claim Resubmitted': 3,
                                   'Claim Accepted by Clearinghouse': 4, 'Claim Forwarded to Payer': 5})
    ch = ch.sort_values(['event_date', 'claim_pos', 'ord']).reset_index(drop=True)
    ch['clearinghouse_event_id'] = fmt_id('CHE', np.arange(1, len(ch) + 1), 8)
    out = pd.DataFrame(dict(clearinghouse_event_id=ch.clearinghouse_event_id, claim_id=claim_ids[ch.claim_pos.values], payer_id=payer_ids[claims.payer_idx.values[ch.claim_pos.values]],
                            event_date=ch.event_date, event_type=ch.event_type, status_code=ch.status_code, submission_number=ch.submission_number.astype(int),
                            rejection_reason=ch.rejection_reason, is_corrected_claim_flag=(ch.event_type.str.startswith('Corrected') | False).astype(int)))
    return out


def build_ledger(adjustments, allocations, pr_tbl, L, claims, T):
    """Independent AR ledger derived from the final transaction tables. Returns DataFrame(line_idx, claim_pos, date, ins, pat) in cents."""
    cp = L.claim_pos.values
    is_self = claims.is_self_pay.values[cp]
    B = L.billed_cents.values
    z = np.zeros(len(L), 'int64')
    ch = pd.DataFrame(dict(line_idx=np.arange(len(L)), date=T['created'][cp], ins=np.where(is_self, z, B), pat=np.where(is_self, B, z)))
    lid = lambda s: s.str[2:].astype(int).values - 1
    amt = lambda s: np.round(s.values * 100).astype('int64')
    a = adjustments
    pat_types = ['Self-Pay Discount', 'Bad Debt Write-off', 'Small Balance Write-off']
    ispat = a.adjustment_type.isin(pat_types).to_numpy(dtype=bool)
    av = amt(a.adjustment_amount)
    adjl = pd.DataFrame(dict(line_idx=lid(a.service_line_id), date=a.adjustment_date.values, ins=np.where(ispat, 0, -av), pat=np.where(ispat, -av, 0)))
    al = allocations
    isins = (al.payment_source == 'Insurance ERA').to_numpy(dtype=bool)
    lv = amt(al.allocated_amount)
    all_ = pd.DataFrame(dict(line_idx=lid(al.service_line_id), date=al.posting_date.values, ins=np.where(isins, -lv, 0), pat=np.where(isins, 0, -lv)))
    p = pr_tbl
    pv = amt(p.pr_amount)
    prl = pd.DataFrame(dict(line_idx=lid(p.service_line_id), date=p.transfer_date.values, ins=-pv, pat=pv))
    led = pd.concat([ch, adjl, all_, prl], ignore_index=True)
    led['claim_pos'] = cp[led.line_idx.values]
    led['date'] = led.date.values.astype(D)
    return led


AGE_BUCKETS = [(30, '0-30 Days'), (60, '31-60 Days'), (90, '61-90 Days'), (120, '91-120 Days')]


def age_bucket(age):
    return np.where(age <= 30, '0-30 Days', np.where(age <= 60, '31-60 Days', np.where(age <= 90, '61-90 Days', np.where(age <= 120, '91-120 Days', '120+ Days'))))


def snapshot_dates():
    out = []
    for y in (2024, 2025, 2026):
        for m in range(1, 13):
            if y == 2026 and m > 3:
                break
            out.append((np.datetime64(f'{y}-{m:02d}', 'M') + 1).astype(D) - 1)
    return [d for d in out if d <= CUT]


def build_ar_snapshots(claims, led, T, S, DI, AP, claim_ids, payer_ids, spec_ids, dates):
    n = len(claims)
    ci = led.claim_pos.values
    ld = led.date.values.astype(D).astype('int64')
    order = np.argsort(ld, kind='stable')
    ci, ld = ci[order], ld[order]
    ins_d, pat_d = led.ins.values[order], led.pat.values[order]
    created = T['created'].astype('int64')
    # denial intervals
    far = np.datetime64('2100-01-01').astype('int64')
    den_s = DI.den_date.values.astype(D).astype('int64')
    res = DI.res_date.values.astype(D)
    den_e = np.where(pd.isna(res), far, res.astype('int64'))
    den_c = DI.claim_pos.values
    if len(AP):
        ap_c = DI.claim_pos.values[AP.di_pos.values]
        ap_s = AP.submitted.values.astype(D).astype('int64')
        dec = AP.decision.values.astype(D)
        ap_e = np.where(pd.isna(dec), far, dec.astype('int64'))
    # status events as arrays
    sc, sd, sr, ss = S.claim_pos.values, S.event_date.values.astype(D).astype('int64'), S['rank'].values, S.status.values
    adj_rank = 9
    rows = []
    for k, sdt in enumerate(dates, start=1):
        sint = int(sdt.astype('int64'))
        m = ld <= sint
        ins = np.bincount(ci[m], weights=ins_d[m], minlength=n).astype('int64')
        pat = np.bincount(ci[m], weights=pat_d[m], minlength=n).astype('int64')
        tot = ins + pat
        sel = np.where((tot > 0) & (created <= sint))[0]
        if len(sel) == 0:
            continue
        # claim status as of snapshot
        ms = (sd <= sint) & np.isin(sc, sel)
        last = pd.DataFrame(dict(c=sc[ms], s=ss[ms], r=sr[ms])).drop_duplicates('c', keep='last').set_index('c')
        status = last.s.reindex(sel).values
        adjudicated = pd.Series(sr[ms]).groupby(sc[ms]).max().reindex(sel).fillna(0).values >= adj_rank
        mo = (den_s <= sint) & (sint < den_e)
        n_open = np.bincount(den_c[mo], minlength=n)[sel]
        n_any = np.bincount(den_c[den_s <= sint], minlength=n)[sel]
        if len(AP):
            ma = (ap_s <= sint) & (sint < ap_e)
            n_app = np.bincount(ap_c[ma], minlength=n)[sel]
        else:
            n_app = np.zeros(len(sel), int)
        age = sint - created[sel]
        den_status = np.where(n_app > 0, 'In Appeal', np.where(n_open > 0, 'Open Denial', np.where(n_any > 0, 'Denial Resolved', 'No Denial')))
        sub_before = pd.Series(sr[ms]).groupby(sc[ms]).max().reindex(sel).fillna(0).values >= 4
        follow = np.where(n_app > 0, 'Appeal In Progress',
                 np.where(n_open > 0, 'Denial Work Queue',
                 np.where((ins[sel] > 0) & ~adjudicated & sub_before, 'Awaiting Payer Adjudication',
                 np.where((ins[sel] > 0) & ~adjudicated, 'Pre-Submission Billing Hold',
                 np.where(ins[sel] > 0, np.where(age > 45, 'Payer Follow-up Required', 'Payment Pending'),
                 np.where(age > 120, 'Patient Collections', 'Patient Statement Cycle'))))))
        rows.append(pd.DataFrame(dict(snapshot_date=sdt, claim_pos=sel, ins=ins[sel], pat=pat[sel], age=age, status=status, den=den_status, follow=follow)))
    A = pd.concat(rows, ignore_index=True)
    A['snapshot_id'] = fmt_id('ARS', np.arange(1, len(A) + 1), 8)
    out = pd.DataFrame(dict(snapshot_id=A.snapshot_id, snapshot_date=A.snapshot_date, claim_id=claim_ids[A.claim_pos.values],
                            payer_id=payer_ids[claims.payer_idx.values[A.claim_pos.values]], specialty_id=spec_ids[A.claim_pos.values],
                            outstanding_insurance_ar=np.round(A.ins.values / 100, 2), patient_ar=np.round(A.pat.values / 100, 2),
                            total_ar=np.round((A.ins.values + A.pat.values) / 100, 2), ar_age_days=A.age.values, ar_aging_bucket=age_bucket(A.age.values),
                            claim_status=A.status.values, denial_status=A.den.values, follow_up_status=A.follow.values))
    return out


QUEUE_TEAM = {'Denial Management': 'Denial Management', 'Appeals': 'Appeals', 'Claim Edits / Scrubbing': 'Claim Edits / Scrubbing',
              'AR Follow-up': 'AR Follow-up', 'Patient Collections': 'Patient Collections'}


def build_work_queue(rng, claims, L, T, DI, AP, PS, staff, claim_ids, line_ids, payer_ids):
    n = len(claims)
    cpos = L.claim_pos.values
    claim_B = np.bincount(cpos, weights=L.billed_cents.values, minlength=n)
    prio = lambda cp: np.where(claim_B[cp] >= 300000, 'High', np.where(claim_B[cp] >= 50000, 'Medium', 'Low'))
    rows = []

    def add(queue, activity, cp, created, completed, outcome_done, line_idx=None, denial_id=None):
        created = np.asarray(created).astype(D); completed = np.asarray(completed).astype(D)
        m = created <= CUT
        cp = np.asarray(cp)[m]; created = created[m]; completed = completed[m]
        li = np.asarray(line_idx)[m] if line_idx is not None else np.full(m.sum(), -1)
        di = np.asarray(denial_id)[m] if denial_id is not None else np.full(m.sum(), None, dtype=object)
        out = np.asarray(outcome_done)[m] if not np.isscalar(outcome_done) else np.full(m.sum(), outcome_done, dtype=object)
        done = completed <= CUT
        rows.append(pd.DataFrame(dict(queue_name=queue, activity_type=activity, claim_pos=cp, line_idx=li, denial_id=di, created_date=created,
                                      completed_date=np.where(done, completed, np.datetime64('NaT', 'D')).astype(D),
                                      outcome=np.where(done, out, 'Open'))))
    # denial / appeal work
    act = DI.action.values
    appeal1 = AP[AP.appeal_level == 1] if len(AP) else AP
    a1 = np.full(len(DI), np.datetime64('NaT', 'D'), dtype=D)
    if len(appeal1):
        a1[appeal1.di_pos.values] = appeal1.submitted.values
    comp = np.where(act == 'CORR', DI.corr_submit.values, np.where(act == 'APPEAL', a1, np.where(act == 'WO', DI.wo_date.values, np.datetime64('NaT', 'D')))).astype(D)
    outc = np.where(act == 'CORR', 'Corrected Claim Resubmitted', np.where(act == 'APPEAL', 'Appeal Filed', np.where(act == 'WO', 'Written Off', 'Open')))
    actname = np.where(act == 'CORR', 'Correct and Resubmit Claim', np.where(act == 'APPEAL', 'Prepare and File Appeal', np.where(act == 'WO', 'Write-off Review', 'Denial Review')))
    ok = DI.work_start.values.astype(D) <= CUT
    qn = np.where(act == 'APPEAL', 'Appeals', 'Denial Management')
    for q in ('Denial Management', 'Appeals'):
        mm = ok & (qn == q)
        a = pd.DataFrame(dict(queue_name=q, activity_type=actname[mm], claim_pos=DI.claim_pos.values[mm], line_idx=DI.line_idx.values[mm], denial_id=DI.denial_id.values[mm],
                              created_date=DI.work_start.values.astype(D)[mm], completed_date=comp[mm], outcome=outc[mm]))
        a['completed_date'] = np.where(a.completed_date.values.astype(D) <= CUT, a.completed_date.values.astype(D), np.datetime64('NaT', 'D')).astype(D)
        a['outcome'] = np.where(pd.isna(a.completed_date), 'Open', a.outcome)
        rows.append(a)
    pay = np.where(~claims.is_self_pay.values)[0]
    sf = pay[T['scrub_failed'][pay]]
    add('Claim Edits / Scrubbing', 'Resolve Claim Scrubber Edit', sf, T['created'][sf], T['scrub_pass'][sf], 'Edit Resolved')
    r1 = pay[T['rej1'][pay]]; r2 = pay[T['rej2'][pay]]
    add('Claim Edits / Scrubbing', 'Fix Clearinghouse Rejection', r1, T['reject1'][r1], T['resub1'][r1], 'Corrected and Resubmitted')
    add('Claim Edits / Scrubbing', 'Fix Clearinghouse Rejection', r2, T['reject2'][r2], T['resub2'][r2], 'Corrected and Resubmitted')
    slow = pay[(T['d_remit'][pay] > T['payer_sub'][pay] + td(30))]
    c0 = T['payer_sub'][slow] + td(30)
    add('AR Follow-up', 'Payer Status Follow-up (Call / Portal)', slow, c0, c0 + td(rng.integers(1, 11, len(slow))), 'Status Obtained')
    stm = np.where(~pd.isna(T['stmt']) & (PS['cls'] != 'FULL'))[0]
    c1 = T['stmt'][stm] + td(45)
    add('Patient Collections', 'Patient Balance Collection Call', stm, c1, c1 + td(rng.integers(1, 15, len(stm))), 'Contact Made')
    W = pd.concat(rows, ignore_index=True)
    W = W.sort_values(['created_date', 'claim_pos', 'queue_name']).reset_index(drop=True)
    W['work_item_id'] = fmt_id('WRK', np.arange(1, len(W) + 1), 7)
    P = prio(W.claim_pos.values)
    sla = np.where(P == 'High', 3, np.where(P == 'Medium', 7, 14))
    W['due_date'] = W.created_date.values.astype(D) + td(sla)
    teams = {t: staff[staff.team == t].staff_id.values for t in staff.team.unique()}
    st = np.empty(len(W), dtype=object)
    for q in W.queue_name.unique():
        mm = (W.queue_name == q).values
        pool = teams[QUEUE_TEAM[q]]
        st[mm] = pool[rng.integers(0, len(pool), mm.sum())]
    done = ~pd.isna(W.completed_date)
    age = np.where(done, (W.completed_date.values.astype(D) - W.created_date.values.astype(D)).astype('timedelta64[D]').astype(float),
                   (CUT - W.created_date.values.astype(D)).astype('timedelta64[D]').astype(float)).astype(int)
    status = np.where(done, 'Completed', np.where(age > 45, 'Escalated', 'Open'))
    sla_met = np.where(done, (W.completed_date.values.astype(D) <= W.due_date.values.astype(D)), False)
    out = pd.DataFrame(dict(work_item_id=W.work_item_id, queue_name=W.queue_name, activity_type=W.activity_type, claim_id=claim_ids[W.claim_pos.values],
                            service_line_id=np.where(W.line_idx.values >= 0, line_ids[np.maximum(W.line_idx.values, 0)], None), denial_id=W.denial_id.values,
                            payer_id=payer_ids[claims.payer_idx.values[W.claim_pos.values]], priority=P, created_date=W.created_date, due_date=W.due_date,
                            completed_date=W.completed_date, work_status=status, outcome=W.outcome.values, age_days=age, sla_met_flag=sla_met.astype(int),
                            backlog_flag=(~done).astype(int), assigned_staff_id=st, claim_billed_amount=np.round(claim_B[W.claim_pos.values] / 100, 2)))
    return out
