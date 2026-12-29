"""rcm_masters.py - builds master / dimension tables."""
import numpy as np
import pandas as pd
import rcm_ref as R

CITY_BY_STATE = {
    'TX': ['Houston', 'Dallas', 'Austin'], 'CA': ['Fresno', 'San Diego', 'Sacramento'], 'FL': ['Tampa', 'Orlando', 'Jacksonville'],
    'NY': ['Albany', 'Buffalo', 'Rochester'], 'IL': ['Peoria', 'Springfield', 'Naperville'], 'PA': ['Harrisburg', 'Erie', 'Allentown'],
    'OH': ['Columbus', 'Dayton', 'Toledo'], 'GA': ['Atlanta', 'Savannah', 'Macon'], 'NC': ['Raleigh', 'Durham', 'Asheville'],
    'MI': ['Lansing', 'Flint', 'Grand Rapids'], 'AZ': ['Tucson', 'Mesa', 'Tempe'], 'WA': ['Spokane', 'Tacoma', 'Olympia']}
ZIP_PREFIX = {'TX': '75', 'CA': '93', 'FL': '33', 'NY': '12', 'IL': '61', 'PA': '17', 'OH': '43', 'GA': '30', 'NC': '27', 'MI': '48', 'AZ': '85', 'WA': '99'}
STATES = list(CITY_BY_STATE)
FIRST = ['Alex', 'Jordan', 'Taylor', 'Morgan', 'Casey', 'Riley', 'Jamie', 'Avery', 'Quinn', 'Rowan', 'Sam', 'Drew', 'Cameron', 'Reese', 'Blake', 'Parker', 'Emerson', 'Hayden', 'Kendall', 'Logan']
LAST = ['Ashford', 'Bellamy', 'Calloway', 'Dunmore', 'Everhart', 'Fairbanks', 'Garrison', 'Hollis', 'Ingram', 'Jaspers', 'Kensington', 'Lockhart', 'Mercer', 'Northcott', 'Overton', 'Pemberton', 'Quillan', 'Radcliffe', 'Sterling', 'Thorne']
FAC_ADJ = ['Riverbend', 'Lakeside', 'Summit', 'Cedar', 'Maple', 'Harbor', 'Prairie', 'Pinecrest', 'Valley', 'Oakridge', 'Bayview', 'Northgate']
FAC_NOUN = {'Hospital Outpatient': 'Medical Center', 'Clinic': 'Health Clinic', 'Imaging Center': 'Imaging Center',
            'Reference Laboratory': 'Diagnostic Laboratory', 'PT Center': 'Physical Therapy'}


def fmt_id(prefix, idx, width):
    return np.char.add(prefix, np.char.zfill(np.asarray(idx).astype(str), width))


def make_npi(rng, n, org=False):
    out = []
    seen = set()
    while len(out) < n:
        f9 = ('1' if not org else '1') + ''.join(str(x) for x in rng.integers(0, 10, 8))
        if f9 in seen:
            continue
        seen.add(f9)
        out.append(f9 + R.npi_check_digit(f9))
    return np.array(out)


def build_specialty():
    return pd.DataFrame([dict(specialty_id=f'SPC{i + 1:02d}', specialty_code=c, specialty_name=n, taxonomy_code=t,
                              default_encounter_type=e) for i, (c, n, t, w, e) in enumerate(R.SPECIALTIES)])


def build_facility(rng):
    rows = []
    for ftype, n, mult in R.FACILITY_MIX:
        for _ in range(n):
            st = STATES[rng.integers(0, len(STATES))]
            rows.append((ftype, st, CITY_BY_STATE[st][rng.integers(0, 3)], mult))
    df = pd.DataFrame(rows, columns=['facility_type', 'state', 'city', 'charge_multiplier'])
    df = df.sample(frac=1, random_state=7).reset_index(drop=True)
    df['facility_id'] = fmt_id('FAC', np.arange(1, len(df) + 1), 3)
    df['facility_name'] = [f"{FAC_ADJ[rng.integers(0, len(FAC_ADJ))]} {FAC_NOUN[t]} {i + 1:02d}" for i, t in enumerate(df.facility_type)]
    df['zip_code'] = [ZIP_PREFIX[s] + f'{rng.integers(0, 1000):03d}' for s in df.state]
    df['facility_npi'] = make_npi(rng, len(df), True)
    df['place_of_service_code'] = df.facility_type.map({'Hospital Outpatient': '22', 'Clinic': '11', 'Imaging Center': '11', 'Reference Laboratory': '81', 'PT Center': '11'})
    df['claim_form_type'] = np.where(df.facility_type == 'Hospital Outpatient', 'Institutional-837I/Professional-837P', 'Professional-837P')
    df['is_simulated'] = 1
    return df[['facility_id', 'facility_name', 'facility_type', 'place_of_service_code', 'claim_form_type', 'city', 'state', 'zip_code',
               'facility_npi', 'charge_multiplier', 'is_simulated']]


def build_provider(rng, spec_df, fac_df):
    rows = []
    cred = {'PC': ['MD', 'DO', 'NP', 'PA'], 'CARD': ['MD', 'DO'], 'ORTH': ['MD', 'DO'], 'RAD': ['MD', 'DO'], 'LAB': ['PhD', 'MD', 'MLS'],
            'ED': ['MD', 'DO', 'PA'], 'PT': ['DPT', 'PT'], 'DERM': ['MD', 'DO', 'PA'], 'GI': ['MD', 'DO'], 'BH': ['PsyD', 'MD', 'LCSW', 'NP']}
    fac_by_type = {t: fac_df[fac_df.facility_type == t].facility_id.values for t in fac_df.facility_type.unique()}
    for _, s in spec_df.iterrows():
        code = s.specialty_code
        n = R.PROVIDERS_PER_SPEC[code]
        types = R.SPEC_FACILITY_TYPES[code]
        for _ in range(n):
            ft = types[0] if rng.random() < .65 else types[-1]
            f = fac_by_type[ft][rng.integers(0, len(fac_by_type[ft]))]
            rows.append((s.specialty_id, f, cred[code][rng.integers(0, len(cred[code]))]))
    df = pd.DataFrame(rows, columns=['specialty_id', 'facility_id', 'credential'])
    df = df.sample(frac=1, random_state=11).reset_index(drop=True)
    df['provider_id'] = fmt_id('PRV', np.arange(1, len(df) + 1), 4)
    df['provider_name'] = [f"{FIRST[rng.integers(0, 20)]} {LAST[rng.integers(0, 20)]}, {c}" for c in df.credential]
    df['provider_npi'] = make_npi(rng, len(df))
    df['years_experience'] = rng.integers(1, 36, len(df))
    df['employment_type'] = rng.choice(['Employed', 'Contracted', 'Locum'], len(df), p=[.72, .22, .06])
    df['is_simulated'] = 1
    return df[['provider_id', 'provider_name', 'provider_npi', 'credential', 'specialty_id', 'facility_id', 'years_experience', 'employment_type', 'is_simulated']]


def build_payer():
    rows = []
    for i, p in enumerate(R.PAYERS):
        rows.append(dict(
            payer_id=f'PAY{i + 1:02d}', payer_name=p['name'], payer_type=p['type'],
            payer_group=('Government' if p['type'] in ('Medicare', 'Medicaid') else p['type']),
            allowed_to_billed_ratio=p['ratio'], denial_risk_factor=p['dfac'], avg_adjudication_days=p['adj'],
            avg_payment_lag_days=p['lag'], timely_filing_limit_days=p['tf'], prior_auth_policy_rate=p['pa'],
            requires_prior_auth_flag=int(p['pa'] > 0), appeal_success_probability=p['aps'], appeal_filing_window_days=p['aw'],
            avg_appeal_decision_days=p['ad'], clearinghouse_rejection_rate=p['chr'], payment_behavior=p['beh'],
            pt_visit_limit_per_year=p['ptl'], sequestration_flag=p['seq'], patient_full_pay_probability=p['full'],
            is_simulated=1, assumption_note='Synthetic engineering assumption - not real payer data or industry statistics'))
    return pd.DataFrame(rows)


def build_plan():
    rows, n = [], 0
    for i, p in enumerate(R.PAYERS):
        if p['type'] == 'Medicare':
            tpl = R.PLAN_TEMPLATES['Medicare'] if i == 0 else R.PLAN_TEMPLATES['MA']
        elif p['type'] == 'Medicaid':
            tpl = R.PLAN_TEMPLATES['Medicaid']
        elif p['type'] == 'Commercial':
            tpl = R.PLAN_TEMPLATES['Commercial']
        else:
            tpl = [('Self-Pay Standard', 'Self-Pay', 0, 0, 0, 0.0)]
        for name, ptype, c1, c2, c3, coins in tpl:
            n += 1
            rows.append(dict(plan_id=f'PLN{n:03d}', payer_id=f'PAY{i + 1:02d}', plan_name=f"{p['name'].split(' (')[0]} {name}",
                             plan_type=ptype, copay_primary_care=c1, copay_specialist=c2, copay_emergency=c3, coinsurance_rate=coins,
                             annual_deductible=0 if ptype in ('Medicaid', 'Self-Pay', 'Original Medicare') else int(rng_const(n)),
                             out_of_pocket_max=0 if ptype in ('Medicaid', 'Self-Pay', 'Original Medicare') else int(rng_const(n) * 4 + 1500)))
    return pd.DataFrame(rows)


def rng_const(n):
    return [250, 500, 1000, 1500, 2500, 3500][n % 6]


def build_procedure(spec_df):
    scode = dict(zip(spec_df.specialty_code, spec_df.specialty_id))
    rows = []
    for (code, desc, specs, svc, chg, cats, role, pa, mod, mnr, br, w, u1, u2) in R.PROCS:
        rows.append(dict(procedure_code=code, procedure_description=desc, code_type='CPT', primary_specialty_id=scode[specs[0]],
                         service_type=svc, base_charge=float(chg), typical_units_min=u1, typical_units_max=u2,
                         prior_auth_commonly_required_flag=pa, modifier_rule={'': 'No modifier required', 'GP': 'GP (therapy)', '26H': '26 when billed at hospital',
                                                                               '25C': '25 with same-day procedure', 'LR': 'RT/LT laterality'}[mod],
                         medical_necessity_risk_tier=('High' if mnr >= .07 else 'Medium' if mnr >= .02 else 'Low'),
                         bundling_risk_tier=('Medium' if br >= .04 else 'Low'), is_em_code=int(code in R.EM_CODES)))
    return pd.DataFrame(rows)


def dx_category_of(code):
    for c, lst in R.DX_CATS.items():
        if code in lst:
            return c
    return 'OTHER'


def build_diagnosis():
    rows = []
    for code, desc in R.DX_DESC.items():
        rows.append(dict(diagnosis_code=code, diagnosis_description=desc, icd_version='ICD-10-CM', clinical_category=dx_category_of(code),
                         chronic_condition_flag=int(code in R.CHRONIC_DX)))
    return pd.DataFrame(rows)


def proc_cats_for_spec(p, spec):
    cats = p[5]
    if cats == '*':
        return [c for c, _ in R.SPEC_CATS.get(spec, [])]
    return list(cats)


def build_proc_dx_bridge():
    rows = set()
    for p in R.PROCS:
        code, specs = p[0], p[2]
        cats = set()
        for sp in specs:
            cats.update(proc_cats_for_spec(p, sp))
        for c in cats:
            for dx in R.DX_CATS.get(c, []):
                rows.add((code, dx))
    df = pd.DataFrame(sorted(rows), columns=['procedure_code', 'diagnosis_code'])
    df['relationship'] = 'Medically Reasonable'
    return df


def build_denial_code_dim():
    cols = ['denial_code', 'group_code', 'carc_code', 'denial_category', 'denial_description', 'rarc_code', 'root_cause', 'responsible_party',
            'default_correctable_flag', 'default_appeal_eligible_flag', 'preventable_flag', 'appeal_success_factor', 'generated_in_dataset_flag']
    return pd.DataFrame(R.DENIAL_CODES, columns=cols)


def build_adjustment_code_dim():
    return pd.DataFrame(R.ADJUSTMENT_CODES, columns=['adjustment_code', 'group_code', 'carc_code', 'adjustment_category', 'adjustment_description'])


def build_staff(rng, n=60):
    teams = ['Denial Management', 'AR Follow-up', 'Claim Edits / Scrubbing', 'Appeals', 'Patient Collections', 'Payment Posting']
    df = pd.DataFrame(dict(staff_id=fmt_id('STF', np.arange(1, n + 1), 3), team=[teams[i % len(teams)] for i in range(n)],
                           role=rng.choice(['Specialist', 'Senior Specialist', 'Team Lead'], n, p=[.6, .3, .1]),
                           hire_year=rng.integers(2016, 2025, n)))
    df['staff_name'] = [f"{FIRST[rng.integers(0, 20)]} {LAST[rng.integers(0, 20)]}" for _ in range(n)]
    return df[['staff_id', 'staff_name', 'team', 'role', 'hire_year']]


def build_date_dim():
    d = pd.date_range('2023-01-01', '2026-12-31', freq='D')
    df = pd.DataFrame(dict(date_key=d.strftime('%Y%m%d').astype(int), full_date=d.date, year=d.year, quarter=d.quarter, month=d.month,
                           month_name=d.strftime('%B'), year_month=d.strftime('%Y-%m'), day_of_month=d.day,
                           day_of_week=d.dayofweek + 1, day_name=d.strftime('%A'), is_weekend=(d.dayofweek >= 5).astype(int),
                           month_start_date=d.to_period('M').start_time.date, month_end_date=d.to_period('M').end_time.date))
    return df


def build_patients_and_coverage(rng, plan_df, payer_df):
    n = R.N_PATIENTS
    pw = np.array([p['w'] for p in R.PAYERS]); pw = pw / pw.sum()
    pay_idx = rng.choice(len(R.PAYERS), n, p=pw)
    ptype = np.array([R.PAYERS[i]['type'] for i in pay_idx])
    age = np.where(ptype == 'Medicare', np.clip(rng.normal(74, 7, n), 65, 94),
          np.where(ptype == 'Medicaid', np.clip(rng.normal(38, 12, n), 19, 64),
          np.where(ptype == 'Commercial', np.clip(rng.normal(44, 12, n), 21, 64), np.clip(rng.normal(37, 12, n), 18, 64))))
    disabled = (ptype == 'Medicare') & (rng.random(n) < .08)
    age = np.where(disabled, rng.uniform(35, 64, n), age)
    ref = np.datetime64('2024-07-01')
    dob = ref - (age * 365.25).astype('int64').astype('timedelta64[D]') - rng.integers(0, 365, n).astype('timedelta64[D]')
    sex = np.where(rng.random(n) < np.where(ptype == 'Medicare', .56, .53), 'F', 'M')
    state = np.array(STATES)[rng.integers(0, len(STATES), n)]
    zipc = np.array([ZIP_PREFIX[s] + f'{z:03d}' for s, z in zip(state, rng.integers(0, 1000, n))])
    pat = pd.DataFrame(dict(patient_id=fmt_id('PAT', np.arange(1, n + 1), 6), date_of_birth=dob, sex=sex, state=state, zip_code=zipc,
                            preferred_language=rng.choice(['English', 'Spanish', 'Other'], n, p=[.86, .10, .04]),
                            primary_payer_type=ptype))
    # visit propensity (heavy-tailed) - used by encounter generator, not exported
    visit_w = rng.gamma(1.2, 1.0, n) * np.where(ptype == 'Medicare', 1.6, np.where(ptype == 'Medicaid', 1.1, np.where(ptype == 'Self-Pay', .45, .9)))

    # plans by payer
    plans_by_payer = {pid: plan_df[plan_df.payer_id == pid].plan_id.values for pid in plan_df.payer_id.unique()}
    payer_ids = np.array([f'PAY{i + 1:02d}' for i in range(len(R.PAYERS))])

    def pick_plan(pidx):
        return np.array([plans_by_payer[payer_ids[i]][rng.integers(0, len(plans_by_payer[payer_ids[i]]))] for i in pidx])

    plan1 = pick_plan(pay_idx)
    # coverage change for ~8% of non-Medicare patients
    chg = (ptype != 'Medicare') & (rng.random(n) < .08)
    sw_date = np.datetime64('2024-06-01') + rng.integers(0, 450, n).astype('timedelta64[D]')
    pay2 = pay_idx.copy()
    comm_idx = np.array([i for i, p in enumerate(R.PAYERS) if p['type'] == 'Commercial'])
    mcd_idx = np.array([i for i, p in enumerate(R.PAYERS) if p['type'] == 'Medicaid'])
    selfpay_idx = len(R.PAYERS) - 1
    for k in np.where(chg)[0]:
        t = ptype[k]
        if t == 'Commercial':
            opts = comm_idx[comm_idx != pay_idx[k]]
            pay2[k] = opts[rng.integers(0, len(opts))]
        elif t == 'Medicaid':
            pay2[k] = selfpay_idx if rng.random() < .5 else mcd_idx[mcd_idx != pay_idx[k]][rng.integers(0, 2)]
        else:
            pay2[k] = mcd_idx[rng.integers(0, len(mcd_idx))]
    plan2 = pick_plan(pay2)
    eff1 = R.SERVICE_START - rng.integers(30, 900, n).astype('timedelta64[D]')
    cov1 = pd.DataFrame(dict(patient_id=pat.patient_id, plan_id=plan1, payer_id=payer_ids[pay_idx], effective_date=eff1,
                             termination_date=np.where(chg, sw_date - np.timedelta64(1, 'D'), np.datetime64('NaT')),
                             coverage_rank=1))
    cov2 = pd.DataFrame(dict(patient_id=pat.patient_id[chg], plan_id=plan2[chg], payer_id=payer_ids[pay2[chg]], effective_date=sw_date[chg],
                             termination_date=np.datetime64('NaT'), coverage_rank=1))
    cov = pd.concat([cov1, cov2], ignore_index=True).sort_values(['patient_id', 'effective_date']).reset_index(drop=True)
    cov['coverage_id'] = fmt_id('COV', np.arange(1, len(cov) + 1), 6)
    ptype_cov = cov.payer_id.map(dict(zip(payer_df.payer_id, payer_df.payer_type)))
    is_self = ptype_cov == 'Self-Pay'
    cov['member_id'] = np.where(is_self, '', ['M' + f'{x:09d}' for x in rng.integers(0, 10 ** 9, len(cov))])
    cov['group_number'] = np.where(ptype_cov == 'Commercial', ['G' + f'{x:06d}' for x in rng.integers(0, 10 ** 6, len(cov))], '')
    cov['subscriber_relationship'] = np.where(is_self, 'Self', rng.choice(['Self', 'Spouse', 'Child', 'Other'], len(cov), p=[.78, .12, .08, .02]))
    cov['coverage_status'] = np.where(cov.termination_date.isna(), 'Active', 'Terminated')
    cov['insurance_info_captured_flag'] = 1
    cov = cov[['coverage_id', 'patient_id', 'plan_id', 'payer_id', 'member_id', 'group_number', 'subscriber_relationship',
               'coverage_rank', 'effective_date', 'termination_date', 'coverage_status', 'insurance_info_captured_flag']]
    return pat, cov, visit_w
