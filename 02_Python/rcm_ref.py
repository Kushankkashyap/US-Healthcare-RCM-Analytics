"""
rcm_ref.py - Reference / assumption data for the synthetic US Healthcare RCM dataset.

ALL payer behaviour parameters and denial / appeal probabilities in this file are SYNTHETIC
ENGINEERING ASSUMPTIONS. They are not industry statistics and not real payer data.
CPT(R) is a registered trademark of the AMA; descriptors here are abbreviated / paraphrased
and are used only to label synthetic records.
"""
import numpy as np

SEED = 20260101
SERVICE_START = np.datetime64('2024-01-01')
SERVICE_END = np.datetime64('2025-12-31')
CUTOFF = np.datetime64('2026-03-31')          # data extraction / AR runout cut-off

N_PATIENTS = 26000
N_ENCOUNTERS = 140000
N_PROVIDERS = 520
N_FACILITIES = 100

# ----------------------------------------------------------------------------------------
# Specialties
# ----------------------------------------------------------------------------------------
SPECIALTIES = [
    # code, name, taxonomy, encounter mix weight, default encounter type
    ('PC',   'Primary Care',            '207Q00000X', 0.27, 'Office Visit'),
    ('CARD', 'Cardiology',              '207RC0000X', 0.08, 'Office Visit'),
    ('ORTH', 'Orthopedics',             '207X00000X', 0.07, 'Office Visit'),
    ('RAD',  'Radiology',               '2085R0202X', 0.10, 'Imaging'),
    ('LAB',  'Laboratory',              '291U00000X', 0.12, 'Laboratory Test'),
    ('ED',   'Emergency Medicine',      '207P00000X', 0.08, 'Emergency Service'),
    ('PT',   'Physical Therapy',        '225100000X', 0.11, 'Physical Therapy'),
    ('DERM', 'Dermatology',             '207N00000X', 0.06, 'Office Visit'),
    ('GI',   'Gastroenterology',        '207RG0100X', 0.05, 'Office Visit'),
    ('BH',   'Behavioral Health',       '2084P0800X', 0.06, 'Office Visit'),
]
PROVIDERS_PER_SPEC = {'PC': 110, 'CARD': 45, 'ORTH': 50, 'RAD': 55, 'LAB': 25,
                      'ED': 60, 'PT': 70, 'DERM': 35, 'GI': 35, 'BH': 35}
# facility types each specialty can practise in
SPEC_FACILITY_TYPES = {
    'PC': ['Clinic', 'Hospital Outpatient'], 'CARD': ['Clinic', 'Hospital Outpatient'],
    'ORTH': ['Clinic', 'Hospital Outpatient'], 'DERM': ['Clinic'], 'GI': ['Clinic', 'Hospital Outpatient'],
    'BH': ['Clinic', 'Hospital Outpatient'], 'RAD': ['Imaging Center', 'Hospital Outpatient'],
    'LAB': ['Reference Laboratory', 'Hospital Outpatient'], 'ED': ['Hospital Outpatient'],
    'PT': ['PT Center', 'Hospital Outpatient'],
}
FACILITY_MIX = [('Hospital Outpatient', 20, 1.35), ('Clinic', 45, 1.00), ('Imaging Center', 15, 0.92),
                ('Reference Laboratory', 10, 0.85), ('PT Center', 10, 0.95)]

# ----------------------------------------------------------------------------------------
# Diagnoses: clinical categories -> ICD-10-CM codes
# ----------------------------------------------------------------------------------------
DX_DESC = {
    'Z00.00': 'Encounter for general adult medical examination without abnormal findings',
    'Z00.01': 'Encounter for general adult medical examination with abnormal findings',
    'Z23': 'Encounter for immunization',
    'Z13.1': 'Encounter for screening for diabetes mellitus',
    'Z13.220': 'Encounter for screening for lipoid disorders',
    'J06.9': 'Acute upper respiratory infection, unspecified',
    'J20.9': 'Acute bronchitis, unspecified',
    'J02.9': 'Acute pharyngitis, unspecified',
    'J18.9': 'Pneumonia, unspecified organism',
    'R05.9': 'Cough, unspecified',
    'J45.909': 'Unspecified asthma, uncomplicated',
    'J44.9': 'Chronic obstructive pulmonary disease, unspecified',
    'J45.20': 'Mild intermittent asthma, uncomplicated',
    'E11.9': 'Type 2 diabetes mellitus without complications',
    'E11.65': 'Type 2 diabetes mellitus with hyperglycemia',
    'E78.5': 'Hyperlipidemia, unspecified',
    'E66.9': 'Obesity, unspecified',
    'E03.9': 'Hypothyroidism, unspecified',
    'E55.9': 'Vitamin D deficiency, unspecified',
    'D64.9': 'Anemia, unspecified',
    'I10': 'Essential (primary) hypertension',
    'I50.9': 'Heart failure, unspecified',
    'I11.0': 'Hypertensive heart disease with heart failure',
    'I25.10': 'Atherosclerotic heart disease of native coronary artery without angina pectoris',
    'R07.9': 'Chest pain, unspecified',
    'R07.89': 'Other chest pain',
    'I20.9': 'Angina pectoris, unspecified',
    'I25.119': 'Atherosclerotic heart disease of native coronary artery with unspecified angina pectoris',
    'I48.91': 'Unspecified atrial fibrillation',
    'R00.0': 'Tachycardia, unspecified',
    'R00.2': 'Palpitations',
    'R55': 'Syncope and collapse',
    'M54.50': 'Low back pain, unspecified',
    'M54.2': 'Cervicalgia',
    'M51.26': 'Other intervertebral disc displacement, lumbar region',
    'M54.16': 'Radiculopathy, lumbar region',
    'M25.561': 'Pain in right knee',
    'M25.562': 'Pain in left knee',
    'M17.11': 'Unilateral primary osteoarthritis, right knee',
    'M17.12': 'Unilateral primary osteoarthritis, left knee',
    'S83.511A': 'Sprain of anterior cruciate ligament of right knee, initial encounter',
    'S83.512A': 'Sprain of anterior cruciate ligament of left knee, initial encounter',
    'M75.100': 'Unspecified rotator cuff tear or rupture of unspecified shoulder, not specified as traumatic',
    'M25.511': 'Pain in right shoulder',
    'M25.512': 'Pain in left shoulder',
    'M75.41': 'Impingement syndrome of right shoulder',
    'S52.501A': 'Unspecified fracture of the lower end of right radius, initial encounter, closed fracture',
    'S42.001A': 'Fracture of unspecified part of right clavicle, initial encounter, closed fracture',
    'S82.001A': 'Unspecified fracture of right patella, initial encounter, closed fracture',
    'S72.001A': 'Fracture of unspecified part of neck of right femur, initial encounter, closed fracture',
    'Z47.1': 'Aftercare following joint replacement surgery',
    'Z96.651': 'Presence of right artificial knee joint',
    'R26.89': 'Other abnormalities of gait and mobility',
    'M62.81': 'Muscle weakness (generalized)',
    'L70.0': 'Acne vulgaris',
    'L70.9': 'Acne, unspecified',
    'L57.0': 'Actinic keratosis',
    'D22.9': 'Melanocytic nevi, unspecified',
    'L82.1': 'Other seborrheic keratosis',
    'L72.0': 'Epidermal cyst',
    'B07.8': 'Other viral warts',
    'L30.9': 'Dermatitis, unspecified',
    'L20.9': 'Atopic dermatitis, unspecified',
    'L40.0': 'Psoriasis vulgaris',
    'C44.91': 'Basal cell carcinoma of skin, unspecified',
    'K21.9': 'Gastro-esophageal reflux disease without esophagitis',
    'K29.70': 'Gastritis, unspecified, without bleeding',
    'R10.13': 'Epigastric pain',
    'R10.9': 'Unspecified abdominal pain',
    'Z12.11': 'Encounter for screening for malignant neoplasm of colon',
    'Z86.010': 'Personal history of colonic polyps',
    'K63.5': 'Polyp of colon',
    'K57.30': 'Diverticulosis of large intestine without perforation or abscess without bleeding',
    'K92.1': 'Melena',
    'K92.2': 'Gastrointestinal hemorrhage, unspecified',
    'D50.9': 'Iron deficiency anemia, unspecified',
    'K58.9': 'Irritable bowel syndrome without diarrhea',
    'K59.00': 'Constipation, unspecified',
    'K52.9': 'Noninfective gastroenteritis and colitis, unspecified',
    'F32.9': 'Major depressive disorder, single episode, unspecified',
    'F33.1': 'Major depressive disorder, recurrent, moderate',
    'F41.1': 'Generalized anxiety disorder',
    'F41.9': 'Anxiety disorder, unspecified',
    'F43.23': 'Adjustment disorder with mixed anxiety and depressed mood',
    'F90.9': 'Attention-deficit hyperactivity disorder, unspecified type',
    'F31.9': 'Bipolar disorder, unspecified',
    'F43.10': 'Post-traumatic stress disorder, unspecified',
    'S93.401A': 'Sprain of unspecified ligament of right ankle, initial encounter',
    'N39.0': 'Urinary tract infection, site not specified',
    'A09': 'Infectious gastroenteritis and colitis, unspecified',
    'S01.01XA': 'Laceration without foreign body of scalp, initial encounter',
    'S61.411A': 'Laceration without foreign body of right hand, initial encounter',
    'K35.80': 'Unspecified acute appendicitis',
    'N20.0': 'Calculus of kidney',
    'I21.9': 'Acute myocardial infarction, unspecified',
    'S06.0X0A': 'Concussion without loss of consciousness, initial encounter',
    'R51.9': 'Headache, unspecified',
    'N30.00': 'Acute cystitis without hematuria',
    'R30.0': 'Dysuria',
    'Z12.31': 'Encounter for screening mammogram for malignant neoplasm of breast',
}
DX_CATS = {
    'PREV': ['Z00.00', 'Z00.01', 'Z23', 'Z13.1', 'Z13.220'],
    'RESP_ACUTE': ['J06.9', 'J20.9', 'J02.9', 'J18.9', 'R05.9'],
    'RESP_CHRONIC': ['J45.909', 'J44.9', 'J45.20'],
    'DIABETES': ['E11.9', 'E11.65'],
    'LIPID_OBES': ['E78.5', 'E66.9'],
    'THYROID': ['E03.9'],
    'NUTR_ANEMIA': ['E55.9', 'D64.9'],
    'HTN_HF': ['I10', 'I50.9', 'I11.0', 'I25.10'],
    'CHEST': ['R07.9', 'R07.89', 'I20.9', 'I25.119', 'I25.10'],
    'ARRH': ['I48.91', 'R00.0', 'R00.2', 'R55'],
    'BACK_PAIN': ['M54.50', 'M54.2'],
    'BACK_RADIC': ['M51.26', 'M54.16'],
    'KNEE_PAIN': ['M25.561', 'M25.562'],
    'KNEE_OA': ['M17.11', 'M17.12'],
    'KNEE_INJ': ['S83.511A', 'S83.512A'],
    'SHOULDER_PAIN': ['M25.511', 'M25.512', 'M75.41'],
    'SHOULDER_TEAR': ['M75.100'],
    'FRACT_RADIUS': ['S52.501A'], 'FRACT_CLAV': ['S42.001A'],
    'FRACT_PATELLA': ['S82.001A'], 'FRACT_FEMUR': ['S72.001A'],
    'POSTOP': ['Z47.1', 'Z96.651', 'R26.89', 'M62.81'],
    'DERM_ACNE': ['L70.0', 'L70.9'], 'DERM_AK': ['L57.0'],
    'DERM_BENIGN': ['D22.9', 'L82.1', 'L72.0', 'B07.8'],
    'DERM_INFLAM': ['L30.9', 'L20.9'], 'DERM_PSORIASIS': ['L40.0'], 'DERM_CANCER': ['C44.91'],
    'GI_REFLUX': ['K21.9', 'K29.70', 'R10.13', 'R10.9'],
    'GI_SCREEN': ['Z12.11', 'Z86.010', 'K63.5', 'K57.30'],
    'GI_BLEED': ['K92.1', 'K92.2', 'D50.9'],
    'GI_FUNC': ['K58.9', 'K59.00', 'K52.9'],
    'BH_DEP': ['F32.9', 'F33.1', 'F41.1', 'F41.9', 'F43.23'],
    'BH_OTHER': ['F90.9', 'F31.9', 'F43.10'],
    'ED_MINOR': ['S93.401A', 'J02.9', 'N39.0', 'A09'],
    'ED_LAC': ['S01.01XA', 'S61.411A'],
    'ED_CHEST': ['R07.9', 'I21.9', 'J18.9'],
    'ED_ABD': ['K35.80', 'N20.0'],
    'ED_HEAD': ['S06.0X0A', 'R51.9', 'R55'],
    'GU': ['N30.00', 'R30.0'],
    'SCREEN_BREAST': ['Z12.31'],
}
COMORBID_DX = ['I10', 'E11.9', 'E78.5', 'E66.9', 'K21.9', 'F41.9', 'J45.909', 'E03.9']
CHRONIC_DX = {'E11.9', 'E11.65', 'E78.5', 'E66.9', 'E03.9', 'I10', 'I50.9', 'I11.0', 'I25.10', 'I25.119', 'J45.909',
              'J44.9', 'J45.20', 'M17.11', 'M17.12', 'F32.9', 'F33.1', 'F41.1', 'F31.9', 'F43.10', 'F90.9', 'L40.0',
              'I48.91', 'K21.9', 'K58.9'}

# specialty -> [(category, weight)]
SPEC_CATS = {
    'PC': [('PREV', .20), ('RESP_ACUTE', .21), ('RESP_CHRONIC', .06), ('DIABETES', .14), ('LIPID_OBES', .06),
           ('THYROID', .03), ('NUTR_ANEMIA', .03), ('HTN_HF', .10), ('BACK_PAIN', .05), ('GU', .04), ('BH_DEP', .08)],
    'CARD': [('CHEST', .35), ('HTN_HF', .30), ('ARRH', .35)],
    'ORTH': [('KNEE_OA', .18), ('KNEE_PAIN', .14), ('KNEE_INJ', .10), ('SHOULDER_PAIN', .14), ('SHOULDER_TEAR', .06),
             ('BACK_PAIN', .12), ('BACK_RADIC', .08), ('FRACT_RADIUS', .06), ('FRACT_CLAV', .03),
             ('FRACT_PATELLA', .04), ('FRACT_FEMUR', .05)],
    'RAD': [('RESP_ACUTE', .08), ('CHEST', .08), ('BACK_PAIN', .12), ('BACK_RADIC', .08), ('KNEE_PAIN', .07),
            ('KNEE_INJ', .06), ('SHOULDER_PAIN', .06), ('SHOULDER_TEAR', .04), ('FRACT_RADIUS', .04),
            ('FRACT_CLAV', .02), ('FRACT_PATELLA', .03), ('FRACT_FEMUR', .03), ('ED_HEAD', .06), ('ED_ABD', .05),
            ('GI_BLEED', .02), ('SCREEN_BREAST', .16)],
    'LAB': [('PREV', .22), ('DIABETES', .20), ('LIPID_OBES', .12), ('THYROID', .08), ('NUTR_ANEMIA', .08),
            ('HTN_HF', .10), ('RESP_ACUTE', .10), ('GU', .05), ('ARRH', .05)],
    'ED': [('ED_MINOR', .34), ('ED_LAC', .14), ('ED_CHEST', .20), ('ED_ABD', .16), ('ED_HEAD', .16)],
    'PT': [('BACK_PAIN', .22), ('BACK_RADIC', .10), ('KNEE_PAIN', .12), ('KNEE_OA', .08), ('KNEE_INJ', .08),
           ('SHOULDER_PAIN', .12), ('SHOULDER_TEAR', .08), ('POSTOP', .20)],
    'DERM': [('DERM_ACNE', .20), ('DERM_AK', .16), ('DERM_BENIGN', .24), ('DERM_INFLAM', .22),
             ('DERM_PSORIASIS', .09), ('DERM_CANCER', .09)],
    'GI': [('GI_REFLUX', .30), ('GI_SCREEN', .35), ('GI_BLEED', .10), ('GI_FUNC', .25)],
    'BH': [('BH_DEP', .62), ('BH_OTHER', .38)],
}
# extra-line count distributions (probability of 0,1,2,3,4 additional lines)
SPEC_NEXTRA = {
    'PC': [.45, .30, .17, .08, 0], 'CARD': [.35, .40, .20, .05, 0], 'ORTH': [.30, .45, .20, .05, 0],
    'RAD': [.55, .35, .10, 0, 0], 'LAB': [.20, .35, .25, .15, .05], 'ED': [.12, .30, .33, .20, .05],
    'PT': [.10, .45, .35, .10, 0], 'DERM': [.30, .50, .20, 0, 0], 'GI': [.55, .35, .10, 0, 0], 'BH': [.80, .20, 0, 0, 0],
}
NON_EM_SPECS = {'LAB', 'RAD', 'PT'}
EM_CODES = {'99213', '99214', '99215', '99203', '99204', '99244', '99245', '99282', '99283', '99284', '99285'}

# ----------------------------------------------------------------------------------------
# Procedures
# (code, desc, specs, service_type, charge$, cats, role, pa_flag, modifier_rule, med_nec_risk, bundle_risk, weight, umin, umax)
#   role: P = primary E/M visit, B = may be the primary (stand-alone) service, A = add-on to a visit/primary
#   modifier_rule: '' none, 'GP' therapy, '26H' professional component when billed at hospital facility,
#                  '25C' E/M with same-day procedure, 'LR' laterality RT/LT
# ----------------------------------------------------------------------------------------
ALL_EM_SPECS = ('PC', 'CARD', 'ORTH', 'DERM', 'GI', 'BH')
PROCS = [
    ('99213', 'Office/outpatient visit, established patient, low-moderate complexity', ALL_EM_SPECS, 'Office Visit', 145, '*', 'P', 0, '25C', .004, 0, 3.0, 1, 1),
    ('99214', 'Office/outpatient visit, established patient, moderate complexity', ALL_EM_SPECS, 'Office Visit', 215, '*', 'P', 0, '25C', .006, 0, 3.5, 1, 1),
    ('99215', 'Office/outpatient visit, established patient, high complexity', ('PC', 'CARD', 'ORTH', 'GI', 'BH'), 'Office Visit', 305, '*', 'P', 0, '25C', .012, 0, .8, 1, 1),
    ('99203', 'Office/outpatient visit, new patient, low complexity', ALL_EM_SPECS, 'Office Visit', 190, '*', 'P', 0, '25C', .004, 0, 1.0, 1, 1),
    ('99204', 'Office/outpatient visit, new patient, moderate complexity', ALL_EM_SPECS, 'Office Visit', 285, '*', 'P', 0, '25C', .006, 0, 1.0, 1, 1),
    ('99244', 'Office consultation, moderate complexity', ('CARD', 'ORTH', 'GI', 'DERM'), 'Specialist Consultation', 340, '*', 'P', 0, '25C', .010, 0, 2.5, 1, 1),
    ('99245', 'Office consultation, high complexity', ('CARD', 'ORTH', 'GI'), 'Specialist Consultation', 470, '*', 'P', 0, '25C', .014, 0, 1.0, 1, 1),
    ('99395', 'Preventive visit, established patient, age 18-39', ('PC',), 'Office Visit', 250, ('PREV',), 'P', 0, '', 0, 0, 0, 1, 1),
    ('99396', 'Preventive visit, established patient, age 40-64', ('PC',), 'Office Visit', 290, ('PREV',), 'P', 0, '', 0, 0, 0, 1, 1),
    ('99397', 'Preventive visit, established patient, age 65+', ('PC',), 'Office Visit', 320, ('PREV',), 'P', 0, '', 0, 0, 0, 1, 1),
    ('90471', 'Immunization administration, first vaccine', ('PC',), 'Office Visit', 40, ('PREV',), 'A', 0, '', 0, .03, 1.0, 1, 1),
    ('90686', 'Influenza vaccine, quadrivalent, preservative free', ('PC',), 'Office Visit', 65, ('PREV',), 'A', 0, '', 0, .03, 1.0, 1, 1),
    ('96127', 'Brief emotional/behavioral assessment, scored and documented', ('PC', 'BH'), 'Diagnostic Test', 35, ('BH_DEP', 'PREV'), 'A', 0, '', 0, .02, 1.0, 1, 1),
    ('94010', 'Spirometry, including graphic record', ('PC',), 'Diagnostic Test', 90, ('RESP_CHRONIC',), 'A', 0, '', .012, .01, 1.2, 1, 1),
    ('93000', 'Electrocardiogram, routine 12-lead, with interpretation and report', ('PC', 'CARD'), 'Diagnostic Test', 85, ('HTN_HF', 'CHEST', 'ARRH'), 'A', 0, '', .01, .03, 2.0, 1, 1),
    ('81003', 'Urinalysis, automated, without microscopy', ('PC',), 'Laboratory Test', 20, ('GU',), 'A', 0, '', 0, .02, 1.5, 1, 1),
    # cardiology
    ('93306', 'Transthoracic echocardiography, complete, with Doppler', ('CARD',), 'Imaging', 520, ('HTN_HF', 'CHEST', 'ARRH'), 'A', 1, '', .05, .02, 1.3, 1, 1),
    ('93015', 'Cardiovascular stress test, with supervision, interpretation and report', ('CARD',), 'Diagnostic Test', 390, ('CHEST',), 'A', 1, '', .07, .02, 1.3, 1, 1),
    ('93224', 'External ECG monitoring up to 48 hours, recording and analysis', ('CARD',), 'Diagnostic Test', 350, ('ARRH',), 'A', 0, '', .03, .02, 1.3, 1, 1),
    ('78452', 'Myocardial perfusion imaging, SPECT, multiple studies', ('CARD',), 'Imaging', 1450, ('CHEST',), 'A', 1, '26H', .10, .02, .9, 1, 1),
    ('93458', 'Left heart catheterization with coronary angiography', ('CARD',), 'Surgical Procedure', 5200, ('CHEST',), 'B', 1, '', .09, 0, .9, 1, 1),
    ('92928', 'Percutaneous coronary stent placement, single vessel', ('CARD',), 'Surgical Procedure', 8500, ('CHEST',), 'B', 1, '', .08, 0, .6, 1, 1),
    ('85610', 'Prothrombin time (PT/INR)', ('CARD', 'LAB'), 'Laboratory Test', 20, ('ARRH',), 'B', 0, '', 0, .02, 1.5, 1, 1),
    ('83880', 'Natriuretic peptide (BNP)', ('CARD', 'LAB'), 'Laboratory Test', 70, ('HTN_HF',), 'B', 0, '', .01, .02, 1.0, 1, 1),
    # orthopedics
    ('20610', 'Arthrocentesis/injection, major joint, without ultrasound', ('ORTH',), 'Surgical Procedure', 220, ('KNEE_OA', 'KNEE_PAIN', 'SHOULDER_PAIN'), 'A', 0, 'LR', .03, .04, 3.0, 1, 1),
    ('29881', 'Knee arthroscopy with meniscectomy', ('ORTH',), 'Surgical Procedure', 6200, ('KNEE_INJ',), 'B', 1, 'LR', .08, 0, 1.5, 1, 1),
    ('27447', 'Total knee arthroplasty', ('ORTH',), 'Surgical Procedure', 28500, ('KNEE_OA',), 'B', 1, 'LR', .10, 0, 1.2, 1, 1),
    ('29827', 'Arthroscopic rotator cuff repair', ('ORTH',), 'Surgical Procedure', 9800, ('SHOULDER_TEAR',), 'B', 1, 'LR', .09, 0, 1.8, 1, 1),
    ('62323', 'Lumbar epidural steroid injection with imaging guidance', ('ORTH',), 'Surgical Procedure', 1100, ('BACK_RADIC',), 'B', 1, '', .10, .02, 1.5, 1, 1),
    ('25600', 'Closed treatment of distal radial fracture, without manipulation', ('ORTH',), 'Surgical Procedure', 780, ('FRACT_RADIUS',), 'A', 0, 'LR', .01, .03, 3.0, 1, 1),
    ('23500', 'Closed treatment of clavicular fracture, without manipulation', ('ORTH',), 'Surgical Procedure', 720, ('FRACT_CLAV',), 'A', 0, 'LR', .01, .03, 3.0, 1, 1),
    ('27520', 'Closed treatment of patellar fracture, without manipulation', ('ORTH',), 'Surgical Procedure', 860, ('FRACT_PATELLA',), 'A', 0, 'LR', .01, .03, 3.0, 1, 1),
    ('27235', 'Percutaneous skeletal fixation of femoral neck fracture', ('ORTH',), 'Surgical Procedure', 14500, ('FRACT_FEMUR',), 'B', 0, 'LR', .03, 0, 3.0, 1, 1),
    ('29075', 'Application of cast, elbow to finger (short arm)', ('ORTH',), 'Surgical Procedure', 210, ('FRACT_RADIUS',), 'A', 0, 'LR', 0, .04, 2.0, 1, 1),
    # physical therapy
    ('97161', 'Physical therapy evaluation, low complexity', ('PT',), 'Physical Therapy', 195, ('BACK_PAIN', 'BACK_RADIC', 'KNEE_PAIN', 'KNEE_OA', 'KNEE_INJ', 'SHOULDER_PAIN', 'SHOULDER_TEAR', 'POSTOP'), 'B', 0, 'GP', .01, 0, 0, 1, 1),
    ('97110', 'Therapeutic exercise, each 15 minutes', ('PT',), 'Physical Therapy', 62, '*', 'B', 0, 'GP', .01, .04, 4.0, 2, 4),
    ('97112', 'Neuromuscular re-education, each 15 minutes', ('PT',), 'Physical Therapy', 58, '*', 'B', 0, 'GP', .01, .04, 1.5, 1, 3),
    ('97140', 'Manual therapy techniques, each 15 minutes', ('PT',), 'Physical Therapy', 60, '*', 'B', 0, 'GP', .01, .05, 2.5, 1, 3),
    ('97530', 'Therapeutic activities, each 15 minutes', ('PT',), 'Physical Therapy', 64, '*', 'B', 0, 'GP', .01, .04, 1.5, 1, 3),
    ('97035', 'Ultrasound therapy, each 15 minutes', ('PT',), 'Physical Therapy', 38, '*', 'B', 0, 'GP', .01, .05, .8, 1, 2),
    # dermatology
    ('17000', 'Destruction of premalignant lesion, first lesion', ('DERM',), 'Surgical Procedure', 150, ('DERM_AK',), 'A', 0, '', .01, .02, 4.0, 1, 1),
    ('17110', 'Destruction of benign lesions, up to 14 lesions', ('DERM',), 'Surgical Procedure', 160, ('DERM_BENIGN',), 'A', 0, '', .01, .02, 4.0, 1, 1),
    ('11102', 'Tangential biopsy of skin, single lesion', ('DERM',), 'Surgical Procedure', 210, ('DERM_BENIGN', 'DERM_CANCER', 'DERM_INFLAM'), 'A', 0, '', .02, .03, 3.5, 1, 1),
    ('17311', 'Mohs micrographic surgery, first stage, head/neck', ('DERM',), 'Surgical Procedure', 1250, ('DERM_CANCER',), 'B', 1, '', .06, 0, 2.5, 1, 1),
    ('96910', 'Photochemotherapy with UV-A or UV-B light', ('DERM',), 'Surgical Procedure', 220, ('DERM_PSORIASIS',), 'B', 0, '', .02, 0, 2.5, 1, 1),
    ('88305', 'Surgical pathology, gross and microscopic examination', ('DERM', 'GI', 'LAB'), 'Laboratory Test', 130, ('DERM_BENIGN', 'DERM_CANCER', 'GI_SCREEN', 'GI_REFLUX'), 'A', 0, '', .015, .05, 1.2, 1, 1),
    # gastroenterology
    ('45378', 'Colonoscopy, diagnostic', ('GI',), 'Surgical Procedure', 2400, ('GI_SCREEN', 'GI_BLEED'), 'B', 1, '', .05, 0, 4.0, 1, 1),
    ('45380', 'Colonoscopy with biopsy, single or multiple', ('GI',), 'Surgical Procedure', 2800, ('GI_SCREEN', 'GI_BLEED', 'GI_FUNC'), 'B', 1, '', .06, 0, 3.0, 1, 1),
    ('45385', 'Colonoscopy with removal of lesion by snare technique', ('GI',), 'Surgical Procedure', 3300, ('GI_SCREEN',), 'B', 1, '', .06, 0, 2.0, 1, 1),
    ('43235', 'Upper GI endoscopy, diagnostic', ('GI',), 'Surgical Procedure', 1500, ('GI_REFLUX', 'GI_BLEED'), 'B', 1, '', .05, 0, 3.0, 1, 1),
    ('43239', 'Upper GI endoscopy with biopsy', ('GI',), 'Surgical Procedure', 1850, ('GI_REFLUX', 'GI_BLEED'), 'B', 1, '', .06, 0, 3.0, 1, 1),
    # behavioral health
    ('90791', 'Psychiatric diagnostic evaluation', ('BH',), 'Specialist Consultation', 310, ('BH_DEP', 'BH_OTHER'), 'B', 0, '', .03, 0, 1.5, 1, 1),
    ('90832', 'Psychotherapy, 30 minutes with patient', ('BH',), 'Office Visit', 125, ('BH_DEP', 'BH_OTHER'), 'B', 0, '', .01, 0, 3.0, 1, 1),
    ('90834', 'Psychotherapy, 45 minutes with patient', ('BH',), 'Office Visit', 170, ('BH_DEP', 'BH_OTHER'), 'B', 0, '', .01, 0, 4.0, 1, 1),
    ('90837', 'Psychotherapy, 60 minutes with patient', ('BH',), 'Office Visit', 230, ('BH_DEP', 'BH_OTHER'), 'B', 0, '', .02, 0, 2.5, 1, 1),
    ('90853', 'Group psychotherapy (other than of a multiple-family group)', ('BH',), 'Office Visit', 55, ('BH_DEP', 'BH_OTHER'), 'B', 0, '', .005, 0, 1.0, 1, 1),
    ('96130', 'Psychological testing evaluation, first hour', ('BH',), 'Diagnostic Test', 240, ('BH_OTHER',), 'A', 0, '', .05, .02, 1.0, 1, 1),
    # emergency
    ('99282', 'Emergency department visit, low-moderate severity', ('ED',), 'Emergency Service', 380, ('ED_MINOR',), 'P', 0, '', .005, 0, 1.0, 1, 1),
    ('99283', 'Emergency department visit, moderate severity', ('ED',), 'Emergency Service', 640, ('ED_MINOR', 'ED_LAC'), 'P', 0, '', .006, 0, 1.0, 1, 1),
    ('99284', 'Emergency department visit, high severity', ('ED',), 'Emergency Service', 1150, ('ED_CHEST', 'ED_ABD', 'ED_HEAD'), 'P', 0, '', .01, 0, 1.0, 1, 1),
    ('99285', 'Emergency department visit, high severity with immediate threat', ('ED',), 'Emergency Service', 1850, ('ED_CHEST', 'ED_ABD', 'ED_HEAD'), 'P', 0, '', .015, 0, .8, 1, 1),
    ('12002', 'Simple repair of superficial wounds, 2.5 cm or less', ('ED',), 'Emergency Service', 420, ('ED_LAC',), 'A', 0, '', .005, .03, 3.0, 1, 1),
    ('93005', 'Electrocardiogram, tracing only', ('ED',), 'Diagnostic Test', 60, ('ED_CHEST',), 'A', 0, '', .005, .04, 3.0, 1, 1),
    # imaging (also in office settings for orthopedics / ED)
    ('71046', 'Radiologic exam, chest, 2 views', ('RAD', 'ED', 'ORTH'), 'Imaging', 150, ('RESP_ACUTE', 'CHEST', 'ED_CHEST'), 'B', 0, '26H', .02, .04, 3.0, 1, 1),
    ('73562', 'Radiologic exam, knee, 3 views', ('RAD', 'ORTH'), 'Imaging', 140, ('KNEE_PAIN', 'KNEE_OA', 'KNEE_INJ', 'FRACT_PATELLA'), 'B', 0, '26H', .02, .04, 3.0, 1, 1),
    ('73721', 'MRI, lower extremity joint, without contrast (knee)', ('RAD',), 'Imaging', 1350, ('KNEE_INJ', 'KNEE_PAIN'), 'B', 1, '26H', .09, .02, 2.0, 1, 1),
    ('73221', 'MRI, upper extremity joint, without contrast (shoulder)', ('RAD',), 'Imaging', 1380, ('SHOULDER_TEAR', 'SHOULDER_PAIN'), 'B', 1, '26H', .09, .02, 2.0, 1, 1),
    ('72148', 'MRI, lumbar spine, without contrast', ('RAD',), 'Imaging', 1420, ('BACK_RADIC', 'BACK_PAIN'), 'B', 1, '26H', .11, .02, 3.0, 1, 1),
    ('72100', 'Radiologic exam, spine, lumbosacral, 2-3 views', ('RAD', 'ORTH'), 'Imaging', 165, ('BACK_PAIN', 'BACK_RADIC'), 'B', 0, '26H', .03, .03, 2.0, 1, 1),
    ('73110', 'Radiologic exam, wrist, minimum 3 views', ('RAD', 'ORTH'), 'Imaging', 125, ('FRACT_RADIUS',), 'B', 0, '26H', .01, .03, 3.0, 1, 1),
    ('73030', 'Radiologic exam, shoulder, minimum 2 views', ('RAD', 'ORTH'), 'Imaging', 130, ('FRACT_CLAV', 'SHOULDER_PAIN', 'SHOULDER_TEAR'), 'B', 0, '26H', .015, .03, 3.0, 1, 1),
    ('73502', 'Radiologic exam, hip, 2-3 views, unilateral', ('RAD', 'ORTH'), 'Imaging', 160, ('FRACT_FEMUR',), 'B', 0, '26H', .01, .03, 3.0, 1, 1),
    ('70450', 'CT head/brain without contrast', ('RAD', 'ED'), 'Imaging', 1180, ('ED_HEAD',), 'B', 1, '26H', .08, .02, 3.0, 1, 1),
    ('74177', 'CT abdomen and pelvis with contrast', ('RAD', 'ED'), 'Imaging', 1450, ('ED_ABD', 'GI_BLEED'), 'B', 1, '26H', .09, .02, 3.0, 1, 1),
    ('77067', 'Screening mammography, bilateral, including CAD', ('RAD',), 'Imaging', 380, ('SCREEN_BREAST',), 'B', 0, '26H', .005, .01, 3.0, 1, 1),
    # laboratory
    ('36415', 'Collection of venous blood by venipuncture', ('PC', 'LAB', 'ED'), 'Laboratory Test', 12, '*', 'A', 0, '', 0, .03, 3.0, 1, 1),
    ('85025', 'Blood count, complete (CBC), automated, with differential', ('PC', 'LAB', 'ED'), 'Laboratory Test', 38, ('NUTR_ANEMIA', 'GI_BLEED', 'ED_CHEST', 'ED_ABD', 'RESP_ACUTE', 'PREV'), 'B', 0, '', .003, .03, 3.0, 1, 1),
    ('80053', 'Comprehensive metabolic panel', ('PC', 'LAB', 'ED'), 'Laboratory Test', 55, ('DIABETES', 'HTN_HF', 'PREV', 'ED_CHEST', 'ED_ABD', 'LIPID_OBES'), 'B', 0, '', .003, .03, 4.0, 1, 1),
    ('80061', 'Lipid panel', ('PC', 'LAB'), 'Laboratory Test', 60, ('LIPID_OBES', 'DIABETES', 'HTN_HF', 'PREV'), 'B', 0, '', .004, .03, 3.0, 1, 1),
    ('83036', 'Hemoglobin A1c', ('PC', 'LAB'), 'Laboratory Test', 42, ('DIABETES', 'PREV'), 'B', 0, '', .003, .03, 4.0, 1, 1),
    ('84443', 'Thyroid stimulating hormone (TSH)', ('PC', 'LAB'), 'Laboratory Test', 50, ('THYROID',), 'B', 0, '', .003, .03, 4.0, 1, 1),
    ('82306', 'Vitamin D, 25-hydroxy', ('PC', 'LAB'), 'Laboratory Test', 95, ('NUTR_ANEMIA',), 'B', 0, '', .03, .03, 3.0, 1, 1),
    ('87086', 'Urine culture, quantitative colony count', ('PC', 'LAB', 'ED'), 'Laboratory Test', 48, ('GU', 'ED_MINOR'), 'B', 0, '', .004, .03, 3.0, 1, 1),
    ('87880', 'Infectious agent antigen detection, Streptococcus group A (rapid)', ('PC', 'LAB'), 'Laboratory Test', 40, ('RESP_ACUTE',), 'B', 0, '', .003, .03, 2.0, 1, 1),
    ('87804', 'Infectious agent antigen detection, influenza (rapid)', ('PC', 'LAB', 'ED'), 'Laboratory Test', 45, ('RESP_ACUTE', 'ED_MINOR'), 'B', 0, '', .003, .03, 2.0, 1, 1),
    ('84484', 'Troponin, quantitative', ('ED', 'LAB'), 'Laboratory Test', 45, ('ED_CHEST', 'CHEST'), 'B', 0, '', .004, .03, 3.0, 1, 1),
]
PA_EXEMPT_SERVICE_TYPES = {'Emergency Service'}      # emergency services never need prior auth

# ----------------------------------------------------------------------------------------
# Payers (SYNTHETIC assumptions)
# ----------------------------------------------------------------------------------------
# keys: name, type, ratio (allowed/billed), denial_factor, adj_days, pay_lag, tf_days, pa_policy,
#       appeal_success, appeal_window, appeal_days, ch_reject, behavior, pt_limit, seq(sequestration), pay_full
PAYERS = [
    dict(name='Medicare Part B (Simulated)', type='Medicare', ratio=.36, dfac=.75, adj=13, lag=2, tf=365, pa=.00, aps=.45, aw=120, ad=60, chr=.035, beh='Prompt', ptl=999, seq=1, full=.78, w=.12),
    dict(name='Humana Medicare Advantage (Simulated)', type='Medicare', ratio=.38, dfac=1.15, adj=17, lag=3, tf=180, pa=.80, aps=.38, aw=60, ad=45, chr=.050, beh='Standard', ptl=999, seq=1, full=.72, w=.10),
    dict(name='State Medicaid FFS (Simulated)', type='Medicaid', ratio=.27, dfac=1.05, adj=24, lag=4, tf=180, pa=.85, aps=.33, aw=90, ad=60, chr=.060, beh='Slow', ptl=12, seq=0, full=.55, w=.06),
    dict(name='Medicaid Managed Care Plan A (Simulated)', type='Medicaid', ratio=.28, dfac=1.20, adj=27, lag=4, tf=120, pa=.90, aps=.32, aw=60, ad=50, chr=.070, beh='Slow', ptl=12, seq=0, full=.55, w=.06),
    dict(name='Medicaid Managed Care Plan B (Simulated)', type='Medicaid', ratio=.29, dfac=1.10, adj=22, lag=3, tf=90, pa=.90, aps=.30, aw=60, ad=45, chr=.060, beh='Standard', ptl=15, seq=0, full=.55, w=.05),
    dict(name='Aetna (Simulated)', type='Commercial', ratio=.54, dfac=1.00, adj=18, lag=2, tf=180, pa=.90, aps=.40, aw=180, ad=35, chr=.045, beh='Standard', ptl=20, seq=0, full=.70, w=.11),
    dict(name='Cigna (Simulated)', type='Commercial', ratio=.52, dfac=.95, adj=20, lag=2, tf=90, pa=.85, aps=.42, aw=180, ad=40, chr=.040, beh='Standard', ptl=20, seq=0, full=.70, w=.10),
    dict(name='UnitedHealthcare (Simulated)', type='Commercial', ratio=.55, dfac=1.30, adj=19, lag=2, tf=90, pa=1.00, aps=.36, aw=180, ad=45, chr=.055, beh='Standard', ptl=20, seq=0, full=.70, w=.14),
    dict(name='Blue Cross Blue Shield (Simulated)', type='Commercial', ratio=.56, dfac=.90, adj=16, lag=2, tf=180, pa=.80, aps=.45, aw=180, ad=30, chr=.040, beh='Prompt', ptl=30, seq=0, full=.72, w=.12),
    dict(name='Regional Health Plan (Simulated)', type='Commercial', ratio=.50, dfac=1.10, adj=23, lag=3, tf=120, pa=.85, aps=.40, aw=90, ad=45, chr=.050, beh='Slow', ptl=20, seq=0, full=.68, w=.04),
    dict(name='Marketplace Plan Co (Simulated)', type='Commercial', ratio=.47, dfac=1.35, adj=21, lag=3, tf=90, pa=1.00, aps=.35, aw=90, ad=40, chr=.065, beh='Standard', ptl=20, seq=0, full=.62, w=.03),
    dict(name='Self-Pay (Patient Responsibility)', type='Self-Pay', ratio=.55, dfac=0, adj=0, lag=0, tf=0, pa=0, aps=0, aw=0, ad=0, chr=0, beh='Not Applicable', ptl=999, seq=0, full=.55, w=.07),
]
# plans: (plan_name, plan_type, copay_pcp, copay_spec, copay_er, coinsurance)
PLAN_TEMPLATES = {
    'Medicare': [('Part B Standard', 'Original Medicare', 0, 0, 0, .20), ('Part B + Medigap', 'Original Medicare', 0, 0, 0, .02)],
    'MA': [('MA HMO', 'HMO', 5, 35, 90, .10), ('MA PPO', 'PPO', 10, 45, 100, .15)],
    'Medicaid': [('Medicaid Standard', 'Medicaid', 0, 3, 0, 0.0), ('Medicaid Expansion', 'Medicaid', 0, 4, 0, 0.0)],
    'Commercial': [('HMO', 'HMO', 25, 45, 250, .10), ('PPO', 'PPO', 30, 55, 300, .20),
                   ('EPO', 'EPO', 25, 50, 300, .15), ('HDHP', 'HDHP', 0, 0, 0, .30)],
}

# ----------------------------------------------------------------------------------------
# Denial / adjustment code dictionary (CARC / RARC style, paraphrased)
# ----------------------------------------------------------------------------------------
# code, group, carc, category, description, rarc, root_cause, responsible, correctable, appealable, preventable, appeal_factor, generated
DENIAL_CODES = [
    ('CO-4', 'CO', '4', 'Coding / Billing', 'Procedure code inconsistent with modifier used, or required modifier missing', 'N519', 'Missing or invalid modifier', 'Coding', 1, 0, 1, 1.0, 1),
    ('CO-11', 'CO', '11', 'Coding / Billing', 'Diagnosis is inconsistent with the procedure', 'M76', 'Diagnosis-procedure mismatch', 'Coding', 1, 0, 1, 1.0, 1),
    ('CO-16', 'CO', '16', 'Front-End / Registration', 'Claim lacks information or has submission/billing error(s)', 'MA130', 'Missing or invalid claim data', 'Registration', 1, 0, 1, 1.0, 1),
    ('CO-18', 'CO', '18', 'Coding / Billing', 'Exact duplicate claim/service', 'N522', 'Duplicate submission', 'Billing', 0, 0, 1, 0.0, 0),
    ('CO-27', 'CO', '27', 'Eligibility', 'Expenses incurred after coverage terminated', 'N30', 'Eligibility not verified / coverage inactive', 'Registration', 1, 0, 1, 1.0, 1),
    ('CO-29', 'CO', '29', 'Timely Filing', 'The time limit for filing has expired', 'NONE', 'Late claim submission', 'Billing', 0, 1, 1, 0.12, 1),
    ('CO-50', 'CO', '50', 'Medical Necessity', 'Non-covered: not deemed a medical necessity by the payer', 'N115', 'Medical necessity not supported', 'Clinical Documentation', 0, 1, 1, 1.0, 1),
    ('CO-97', 'CO', '97', 'Coding / Billing', 'Benefit included in payment/allowance for another service already adjudicated', 'N20', 'Bundling / unbundling edit', 'Coding', 0, 1, 1, 0.9, 1),
    ('CO-119', 'CO', '119', 'Benefits / Coverage', 'Benefit maximum for this time period or occurrence has been reached', 'NONE', 'Visit / benefit limit exceeded', 'Payer Policy', 0, 1, 0, 0.35, 1),
    ('CO-197', 'CO', '197', 'Prior Authorization', 'Precertification/authorization/notification absent', 'N54', 'Prior authorization not obtained', 'Authorization Team', 0, 1, 1, 0.75, 1),
]
ADJUSTMENT_CODES = [
    ('CO-45', 'CO', '45', 'Contractual', 'Charge exceeds fee schedule / maximum allowable amount (contractual obligation)'),
    ('CO-253', 'CO', '253', 'Other', 'Sequestration - reduction in federal payment'),
    ('SP-DISC', 'SP', 'SPD', 'Contractual', 'Self-pay discount applied to chargemaster price (synthetic code)'),
    ('WO-BD', 'WO', 'BD', 'Write-off', 'Patient balance written off as bad debt after collection efforts (synthetic code)'),
    ('WO-SB', 'WO', 'SB', 'Write-off', 'Small patient balance written off (synthetic code)'),
    ('PR-3', 'PR', '3', 'Patient Responsibility', 'Co-payment amount'),
    ('PR-2', 'PR', '2', 'Patient Responsibility', 'Coinsurance amount'),
]


def npi_check_digit(first9: str) -> str:
    """Luhn check digit for a 10-digit NPI (prefix 80840 per CMS algorithm)."""
    s = '80840' + first9
    total, dbl = 0, True
    for ch in reversed(s):
        d = int(ch)
        if dbl:
            d *= 2
            if d > 9:
                d -= 9
        total += d
        dbl = not dbl
    return str((10 - total % 10) % 10)

# ----------------------------------------------------------------------------------------
# Generation-rate assumptions (SYNTHETIC - calibrated so mandatory volume minimums are met)
# ----------------------------------------------------------------------------------------
DX_MISMATCH_RATE = 0.012        # coder error: unrelated dx pointed to by a service line
MODIFIER_ERROR_RATE = 0.05      # required modifier omitted on a service line
PA_OBTAINED_RATE = 0.90         # share of PA-required claims with an approved authorization
ELIG_FAIL_RATE = 0.035          # first eligibility check not 'Active'
ELIG_RECHECK_SUCCESS = 0.70     # re-check after registration correction succeeds
FILING_DELAY_RATE = 0.014       # claims with unusually long coding / filing delay
SCRUB_FAIL_RATE = 0.085
BASE_CO16 = 0.018               # claim-level missing / invalid information (x payer denial factor)
DETECT = dict(CO4=0.80, CO11=0.85, CO197=0.90, CO27=0.85, CO29=0.97, CO119=0.90)
REDENY_RATE = 0.12              # corrected claim denied again
LEVEL2_RATE = 0.35              # share of upheld level-1 appeals escalated to level 2
SVC_FACTOR = {'Office Visit': 1.0, 'Specialist Consultation': 1.0, 'Diagnostic Test': 1.05, 'Imaging': .85,
              'Laboratory Test': 1.1, 'Emergency Service': .9, 'Surgical Procedure': .95, 'Physical Therapy': 1.05}
BRIDGE_SET = set()              # populated by generator: valid (procedure, diagnosis) pairs

MNR_MULT = 2.2                  # multiplier on procedure medical-necessity risk
APPEAL_RATE = 0.78              # share of appealable denials that are appealed
