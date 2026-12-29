"""rcm_tables.py - assemble transactional fact tables from simulated events."""
import numpy as np
import pandas as pd
import rcm_ref as R
from rcm_lifecycle import DEN, CUT, D, td
from rcm_masters import fmt_id

KIND_TEXT = {'INITIAL': 'Initial Adjudication', 'CORRECTED': 'Corrected Claim Adjudication', 'APPEAL_L1': 'Appeal Level 1 Payment',
             'APPEAL_L2': 'Appeal Level 2 Payment', 'REVERSAL': 'Payment Reversal', 'REPROCESS': 'Corrected Payment (Reprocessed)',
             'PR_CORRECTION': 'Patient Responsibility Correction'}
KIND_ORDER = {k: i for i, k in enumerate(KIND_TEXT)}
usd = lambda c: np.round(np.asarray(c, dtype='float64') / 100.0, 2)


def build_remittances(rng, EV, claims, claim_ids, payer_ids):
    EV = EV.copy()
    EV['post_date'] = EV.groupby(['claim_pos', 'kind', 'remit_date']).post_date.transform('max')
    g = EV.groupby(['claim_pos', 'kind', 'remit_date'], as_index=False).agg(
        post_date=('post_date', 'max'), billed=('billed_in_event', 'sum'), allowed=('A', 'sum'), contractual=('C', 'sum'), other=('O', 'sum'),
        pr=('P', 'sum'), denied=('denied', 'sum'), pay=('I', 'sum'), lines=('line_idx', 'nunique'),
        paid_lines=('outcome', lambda s: (s == 'PAID').sum()), denied_lines=('outcome', lambda s: (s == 'DENIED').sum()))
    g['kord'] = g.kind.map(KIND_ORDER)
    g = g.sort_values(['remit_date', 'claim_pos', 'kord']).reset_index(drop=True)
    g['remittance_id'] = fmt_id('RMT', np.arange(1, len(g) + 1), 7)
    g['payer_idx'] = claims.payer_idx.values[g.claim_pos.values]
    code = np.where(g.kind == 'REVERSAL', 'Reversal of Previous Payment',
           np.where(g.kind.isin(['REPROCESS', 'PR_CORRECTION']), 'Reprocessed / Corrected Payment',
           np.where(g.denied_lines == 0, 'Processed as Primary',
           np.where(g.paid_lines == 0, 'Denied', 'Processed as Primary with Denials'))))
    g['claim_status_code'] = code
    bk = g[['payer_idx', 'remit_date']].drop_duplicates().sort_values(['remit_date', 'payer_idx']).reset_index(drop=True)
    bk['batch_id'] = fmt_id('RBT', np.arange(1, len(bk) + 1), 6)
    g = g.merge(bk, on=['payer_idx', 'remit_date'], how='left')
    rem = pd.DataFrame(dict(remittance_id=g.remittance_id, batch_id=g.batch_id, claim_id=claim_ids[g.claim_pos.values], payer_id=payer_ids[g.payer_idx.values],
                            remittance_type=g.kind.map(KIND_TEXT), claim_status_code=g.claim_status_code, remit_date=g.remit_date, posting_date=g.post_date,
                            total_billed_amount=usd(g.billed), total_allowed_amount=usd(g.allowed), contractual_adjustment_amount=usd(g.contractual),
                            other_adjustment_amount=usd(g.other), patient_responsibility_amount=usd(g.pr), denied_amount=usd(g.denied),
                            payment_amount=usd(g.pay), line_count=g.lines, paid_line_count=g.paid_lines, denied_line_count=g.denied_lines))
    b = g.groupby('batch_id', as_index=False).agg(payer_idx=('payer_idx', 'first'), payment_date=('remit_date', 'first'), total=('pay', 'sum'),
                                                   remits=('remittance_id', 'count'), claims=('claim_pos', 'nunique'))
    b['payment_method'] = np.where(rng.random(len(b)) < .9, 'EFT', 'Check')
    b['trace_number'] = ['TRN' + f'{x:010d}' for x in rng.integers(0, 10 ** 10, len(b))]
    batches = pd.DataFrame(dict(batch_id=b.batch_id, payer_id=payer_ids[b.payer_idx.values], payment_date=b.payment_date, payment_method=b.payment_method,
                                trace_number=b.trace_number, total_payment_amount=usd(b.total), remittance_count=b.remits, claim_count=b.claims,
                                is_simulated=1))
    # remittance id per EV row
    key = g[['claim_pos', 'kind', 'remit_date', 'remittance_id', 'post_date']].rename(columns={'post_date': 'post_final'})
    EV = EV.merge(key, on=['claim_pos', 'kind', 'remit_date'], how='left')
    EV['post_date'] = EV.post_final
    return rem, batches, EV


def build_denials_appeals(rng, claims, L, DI, AP, EV, claim_ids, line_ids, payer_ids, spec_ids, staff_df):
    """DI: concatenated denial instances (global position = row order). AP: appeals with global di_pos."""
    n = len(DI)
    order = np.lexsort((DI.seq.values, DI.line_idx.values, DI.den_date.values.astype('int64')))
    den_id = np.empty(n, dtype=object)
    den_id[order] = fmt_id('DEN', np.arange(1, n + 1), 7)
    DI['denial_id'] = den_id
    # parent id for sequence-2 denials
    par = np.full(n, '', dtype=object)
    m2 = DI.seq.values == 2
    par[m2] = den_id[DI.parent_gpos.values[m2].astype(int)]
    DI['parent_denial_id'] = par
    dn = EV[EV.outcome == 'DENIED'][['line_idx', 'kind', 'remit_date', 'remittance_id']]
    DI['kind'] = np.where(DI.seq.values == 1, 'INITIAL', 'CORRECTED')
    DI = DI.merge(dn.rename(columns={'remit_date': 'den_date'}), on=['line_idx', 'kind', 'den_date'], how='left')
    code = DI.code.values
    g = lambda k: np.array([DEN[c][k] for c in code])
    ln = DI.line_idx.values
    rec = DI.rec_kind.values != ''
    wo = ~pd.isna(DI.wo_date.values)
    term = np.isin(DI.status.values, ['Recovered - Corrected Claim', 'Recovered - Appeal Overturned', 'Written Off', 'Re-Denied on Corrected Claim'])
    dcode = {c[0]: c for c in R.DENIAL_CODES}
    den = pd.DataFrame(dict(
        denial_id=DI.denial_id.values, claim_id=claim_ids[DI.claim_pos.values], service_line_id=line_ids[ln], remittance_id=DI.remittance_id.values,
        payer_id=payer_ids[DI.payer_idx.values], specialty_id=spec_ids[DI.claim_pos.values], procedure_code=L.procedure_code.values[ln],
        denial_sequence=DI.seq.values, parent_denial_id=DI.parent_denial_id.values, denial_date=DI.den_date.values, denial_posting_date=DI.post_date.values,
        denial_category=g('category'), denial_code=code, carc_code=[dcode[c][2] for c in code], group_code=[dcode[c][1] for c in code],
        rarc_code=g('rarc'), denial_description=g('desc'), root_cause=g('root'), responsible_party=g('resp'),
        denied_amount=usd(L.billed_cents.values[ln]), expected_allowed_amount=usd(L.allowed_cents.values[ln]),
        expected_insurance_payment=usd(L.ins_pay_cents.values[ln]), correctable_flag=g('corr').astype(int),
        appeal_eligible_flag=g('appeal').astype(int), preventable_flag=g('prev').astype(int), appeal_filed_flag=DI.appeal_filed.values.astype(int),
        resolution_status=DI.status.values, resolution_date=DI.res_date.values, is_resolved_flag=term.astype(int),
        recovery_amount=usd(np.where(rec, L.ins_pay_cents.values[ln], 0)), written_off_amount=usd(np.where(wo, L.billed_cents.values[ln], 0))))
    den['days_to_resolution'] = np.where(pd.isna(den.resolution_date), np.nan,
                                         (den.resolution_date.values.astype(D) - den.denial_date.values.astype(D)).astype('timedelta64[D]').astype(float))
    den = den.sort_values('denial_id').reset_index(drop=True)
    # ---- appeals
    ap = AP.copy()
    ap['denial_id'] = DI.denial_id.values[ap.di_pos.values]
    dd = DI.iloc[ap.di_pos.values]
    ap['claim_pos'] = dd.claim_pos.values; ap['line_idx'] = dd.line_idx.values; ap['payer_idx'] = dd.payer_idx.values
    ap['den_date'] = dd.den_date.values; ap['code'] = dd.code.values
    ap['rec_kind'] = dd.rec_kind.values
    ap['order'] = np.lexsort((ap.appeal_level.values, ap.line_idx.values, ap.submitted.values.astype('int64')))
    ap = ap.sort_values('order').reset_index(drop=True)
    ap['appeal_id'] = fmt_id('APL', np.arange(1, len(ap) + 1), 6)
    l1 = ap[ap.appeal_level == 1].set_index('denial_id').decision
    base_due = np.where(ap.appeal_level.values == 2, l1.reindex(ap.denial_id.values).values.astype(D), ap.den_date.values.astype(D))
    reasons = {'CO-50': 'Clinical documentation supporting medical necessity submitted', 'CO-197': 'Retro-authorization request with clinical records',
               'CO-29': 'Proof of timely filing submitted', 'CO-97': 'Documentation supporting separately identifiable service',
               'CO-119': 'Benefit exception request', 'CO-4': 'Corrected coding documentation', 'CO-11': 'Diagnosis support documentation',
               'CO-16': 'Additional information submitted', 'CO-27': 'Proof of eligibility submitted'}
    typ = np.where(ap.appeal_level.values == 2, 'Second-Level Appeal', rng.choice(['Written Appeal', 'Reconsideration', 'Peer-to-Peer Review'], len(ap), p=[.7, .2, .1]))
    team = staff_df[staff_df.team == 'Appeals'].staff_id.values
    over_paid = (ap.appeal_status.values == 'Overturned') & (ap.rec_kind.values == np.where(ap.appeal_level.values == 1, 'APPEAL_L1', 'APPEAL_L2'))
    ln = ap.line_idx.values
    dec = ap.decision.values.astype(D)
    appeals = pd.DataFrame(dict(
        appeal_id=ap.appeal_id.values, denial_id=ap.denial_id.values, claim_id=claim_ids[ap.claim_pos.values], service_line_id=line_ids[ln],
        payer_id=payer_ids[ap.payer_idx.values], appeal_level=ap.appeal_level.values, appeal_type=typ, appeal_reason=[reasons[c] for c in ap.code.values],
        appeal_submitted_date=ap.submitted.values, appeal_due_date=base_due.astype(D) + td(ap.window_days.values),
        filed_within_window_flag=1, appeal_decision_date=ap.decision.values, appeal_status=ap.appeal_status.values,
        appeal_amount=usd(L.billed_cents.values[ln]), recovered_amount=usd(np.where(over_paid, L.ins_pay_cents.values[ln], 0)),
        days_to_decision=np.where(pd.isna(dec), np.nan, (dec - ap.submitted.values.astype(D)).astype('timedelta64[D]').astype(float)),
        assigned_staff_id=team[rng.integers(0, len(team), len(ap))]))
    return den, appeals, DI


def build_txn(rng, claims, L, EV, PS, refunds, WO, claim_ids, line_ids, payer_ids, DI):
    """Adjustments, payment allocations, patient payments, unapplied cash, PR transfers."""
    ev = EV
    # ---------------- adjustments
    parts = []
    c = ev[(ev.outcome == 'PAID') & (ev.C > 0)]
    parts.append(pd.DataFrame(dict(line_idx=c.line_idx, date=c.post_date, remittance_id=c.remittance_id, amt=c.C, cat='Contractual', typ='Contractual Adjustment', code='CO-45', grp='CO', carc='45', denial_id='')))
    o = ev[(ev.outcome == 'PAID') & (ev.O > 0)]
    parts.append(pd.DataFrame(dict(line_idx=o.line_idx, date=o.post_date, remittance_id=o.remittance_id, amt=o.O, cat='Other', typ='Sequestration', code='CO-253', grp='CO', carc='253', denial_id='')))
    sd = PS['sp_discount']
    parts.append(pd.DataFrame(dict(line_idx=sd.line_idx, date=sd.date, remittance_id='', amt=sd.amount, cat='Contractual', typ='Self-Pay Discount', code='SP-DISC', grp='SP', carc='SPD', denial_id='')))
    if len(WO):
        w = WO
        parts.append(pd.DataFrame(dict(line_idx=w.line_idx, date=w.date, remittance_id='', amt=L.billed_cents.values[w.line_idx.values], cat='Write-off', typ='Denial Write-off',
                                       code=w.code, grp='CO', carc=[x.split('-')[1] for x in w.code], denial_id=w.denial_id)))
    pw = PS['wo_patient']
    parts.append(pd.DataFrame(dict(line_idx=pw.line_idx, date=pw.date, remittance_id='', amt=pw.amount, cat='Write-off', typ=pw.wo_type,
                                   code=np.where(pw.wo_type == 'Small Balance Write-off', 'WO-SB', 'WO-BD'), grp='WO', carc=np.where(pw.wo_type == 'Small Balance Write-off', 'SB', 'BD'), denial_id='')))
    adj = pd.concat(parts, ignore_index=True)
    adj['claim_pos'] = L.claim_pos.values[adj.line_idx.values]
    adj = adj.sort_values(['date', 'claim_pos', 'line_idx']).reset_index(drop=True)
    adj['adjustment_id'] = fmt_id('ADJ', np.arange(1, len(adj) + 1), 8)
    adjustments = pd.DataFrame(dict(adjustment_id=adj.adjustment_id, claim_id=claim_ids[adj.claim_pos.values], service_line_id=line_ids[adj.line_idx.values],
                                    remittance_id=adj.remittance_id.replace('', np.nan), denial_id=adj.denial_id.replace('', np.nan), adjustment_date=adj.date,
                                    adjustment_category=adj.cat, adjustment_type=adj.typ, adjustment_code=adj.code, group_code=adj.grp, carc_code=adj.carc,
                                    adjustment_amount=usd(adj.amt), is_reversal_flag=0))
    # ---------------- patient payments (POS, statement payments, refunds)
    pos, inst = PS['pos_rows'], PS['inst']
    p1 = pd.DataFrame(dict(src='POS', src_key=np.arange(len(pos)), claim_pos=pos.claim_pos.values, payment_date=pos.payment_date.values,
                           posting_date=pos.posting_date.values, amount=pos.amount.values, payment_type='POS Copay', applied_date=pos.applied_date.values))
    p2 = pd.DataFrame(dict(src='INS', src_key=inst.pp_key.values, claim_pos=inst.claim_pos.values, payment_date=inst.payment_date.values,
                           posting_date=inst.posting_date.values, amount=inst.amount.values, payment_type='Patient Payment', applied_date=inst.posting_date.values))
    p3 = pd.DataFrame(dict(src='REF', src_key=np.arange(len(refunds)), claim_pos=refunds.claim_pos.values, payment_date=refunds.payment_date.values,
                           posting_date=refunds.posting_date.values, amount=refunds.amount.values, payment_type='Patient Refund', applied_date=refunds.posting_date.values))
    pp = pd.concat([p1, p2, p3], ignore_index=True)
    pp = pp.sort_values(['payment_date', 'claim_pos', 'src']).reset_index(drop=True)
    pp['patient_payment_id'] = fmt_id('PPY', np.arange(1, len(pp) + 1), 8)
    meth = np.where(pp.src.values == 'POS', rng.choice(['Credit/Debit Card', 'Cash', 'Check'], len(pp), p=[.7, .2, .1]),
           np.where(pp.src.values == 'REF', rng.choice(['Check', 'Card Refund'], len(pp), p=[.7, .3]),
                    rng.choice(['Credit/Debit Card', 'Online Portal', 'Check', 'Cash'], len(pp), p=[.5, .3, .15, .05])))
    pats = claims.patient_id.values[pp.claim_pos.values]
    pstat = np.where(pp.src.values == 'POS', np.where(pd.isna(pp.applied_date.values), 'Unapplied', 'Applied'), 'Applied')
    patient_payments = pd.DataFrame(dict(patient_payment_id=pp.patient_payment_id, claim_id=claim_ids[pp.claim_pos.values], patient_id=pats,
                                         payment_date=pp.payment_date, posting_date=pp.posting_date, payment_type=pp.payment_type, payment_method=meth,
                                         payment_amount=usd(pp.amount), is_pos_collection_flag=(pp.src.values == 'POS').astype(int), application_status=pstat))
    idmap = {(s, k): i for s, k, i in zip(pp.src.values, pp.src_key.values, pp.patient_payment_id.values)}
    posm = pp[pp.src == 'POS']
    unapplied = pd.DataFrame(dict(patient_payment_id=posm.patient_payment_id.values, claim_pos=posm.claim_pos.values, received_date=posm.payment_date.values,
                                  applied_date=posm.applied_date.values, amount=posm.amount.values)).sort_values(['received_date', 'claim_pos']).reset_index(drop=True)
    unapplied['unapplied_cash_id'] = fmt_id('UAC', np.arange(1, len(unapplied) + 1), 7)
    enc_by_claim = claims.encounter_id.values
    unapplied_cash = pd.DataFrame(dict(unapplied_cash_id=unapplied.unapplied_cash_id, patient_payment_id=unapplied.patient_payment_id,
                                       claim_id=claim_ids[unapplied.claim_pos.values], encounter_id=enc_by_claim[unapplied.claim_pos.values],
                                       received_date=unapplied.received_date, applied_date=unapplied.applied_date,
                                       unapplied_amount=usd(unapplied.amount),
                                       status=np.where(pd.isna(unapplied.applied_date.values), 'Unapplied', 'Applied'),
                                       days_held=((np.where(pd.isna(unapplied.applied_date.values), CUT, unapplied.applied_date.values).astype(D) - unapplied.received_date.values.astype(D)).astype('timedelta64[D]').astype(int))))
    # ---------------- payment allocations
    insr = ev[ev.I != 0]
    a1 = pd.DataFrame(dict(line_idx=insr.line_idx.values, remittance_id=insr.remittance_id.values, patient_payment_id=None, amt=insr.I.values,
                           typ=np.where(insr.I.values > 0, 'Insurance Payment', 'Insurance Reversal'), src='Insurance ERA', date=insr.post_date.values))
    pa = PS['pos_alloc']
    a2 = pd.DataFrame(dict(line_idx=pa.line_idx.values, remittance_id=None, patient_payment_id=[idmap[('POS', k)] for k in pa.pp_row.values],
                           amt=pa.alloc.values, typ='Patient Payment - POS Copay', src='Patient', date=pa.posting_date.values))
    ia = PS['inst_alloc']
    a3 = pd.DataFrame(dict(line_idx=ia.line_idx.values, remittance_id=None, patient_payment_id=[idmap[('INS', k)] for k in ia.pp_key.values],
                           amt=ia.alloc.values, typ='Patient Payment', src='Patient', date=ia.posting_date.values))
    a4 = pd.DataFrame(dict(line_idx=refunds.line_idx.values, remittance_id=None, patient_payment_id=[idmap[('REF', k)] for k in range(len(refunds))],
                           amt=refunds.amount.values, typ='Patient Refund', src='Patient', date=refunds.posting_date.values))
    al = pd.concat([a1, a2, a3, a4], ignore_index=True)
    al = al[al.amt != 0]
    al['claim_pos'] = L.claim_pos.values[al.line_idx.values]
    al = al.sort_values(['date', 'claim_pos', 'line_idx']).reset_index(drop=True)
    al['allocation_id'] = fmt_id('ALC', np.arange(1, len(al) + 1), 8)
    allocations = pd.DataFrame(dict(allocation_id=al.allocation_id, payment_source=al.src, remittance_id=al.remittance_id, patient_payment_id=al.patient_payment_id,
                                    claim_id=claim_ids[al.claim_pos.values], service_line_id=line_ids[al.line_idx.values], allocation_type=al.typ,
                                    allocated_amount=usd(al.amt), posting_date=al.date, is_reversal_flag=(al.amt.values < 0).astype(int)))
    # ---------------- patient responsibility transfers
    pr = ev[ev.P != 0].copy()
    pr_type = np.where(pr.kind.values == 'PR_CORRECTION', 'PR Recalculation', np.where(L.copay_line_flag.values[pr.line_idx.values], 'Copay', 'Coinsurance'))
    pr['claim_pos'] = L.claim_pos.values[pr.line_idx.values]
    pr = pr.assign(pr_type=pr_type).sort_values(['post_date', 'claim_pos', 'line_idx']).reset_index(drop=True)
    pr_tbl = pd.DataFrame(dict(pr_id=fmt_id('PRT', np.arange(1, len(pr) + 1), 8), claim_id=claim_ids[pr.claim_pos.values], service_line_id=line_ids[pr.line_idx.values],
                               remittance_id=pr.remittance_id.values, transfer_date=pr.post_date.values, pr_type=pr.pr_type.values, pr_amount=usd(pr.P),
                               transfer_direction=np.where(pr.P.values > 0, 'Insurance AR to Patient AR', 'Patient AR to Insurance AR (reversal)')))
    return adjustments, patient_payments, unapplied_cash, allocations, pr_tbl
