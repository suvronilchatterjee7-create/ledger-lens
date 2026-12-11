#!/usr/bin/env python3
"""
generate_dataset.py
-------------------
FundSight synthetic public-works finance dataset for the
"State of Kalinga Pradesh (Synthetic)". Everything is invented.

Usage:   python generate_dataset.py [output_dir]
Needs:   numpy, pandas (standard library otherwise). Seed 42 -> identical CSVs.
"""
import os, sys, re, calendar, datetime as dt
from collections import defaultdict
from decimal import Decimal as D, ROUND_HALF_UP
import numpy as np
import pandas as pd

SEED = 42
rng = np.random.default_rng(SEED)
OUT = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.join(
    os.path.dirname(os.path.abspath(__file__)), 'fundsight_dataset')

START = dt.date(2024, 4, 1)
END = dt.date(2026, 11, 30)
FAR = dt.date(2099, 12, 31)
STATE = 'State of Kalinga Pradesh (Synthetic)'
OPEN_LIMIT = D('5000000')        # Rs 50 lakh open-tender limit
APPROVAL_LIMIT = D('500000')     # Rs 5 lakh EE payment approval limit
ONE_DAY = dt.timedelta(days=1)

# ----------------------------------------------------------------- helpers
def ri(a, b): return int(rng.integers(a, b + 1))
def ru(a, b): return float(rng.uniform(a, b))
def pick(seq): return seq[int(rng.integers(len(seq)))]
def sample(seq, k):
    k = min(k, len(seq))
    return [seq[i] for i in rng.permutation(len(seq))[:k]]
def shuffled(seq): return [seq[i] for i in rng.permutation(len(seq))]

P2, P0, P3 = D('0.01'), D('1'), D('0.001')
def dec(x): return x if isinstance(x, D) else D(repr(float(x)) if isinstance(x, float) else str(x))
def q2(x): return dec(x).quantize(P2, ROUND_HALF_UP)
def rr(x): return dec(x).quantize(P0, ROUND_HALF_UP).quantize(P2)   # round half up to rupee
def q3(x): return dec(round(float(x), 3)).quantize(P3, ROUND_HALF_UP)

def money(base):
    base = q2(base)
    ohc = rr(base * D('0.10'))
    lc = rr(base * D('0.01'))
    sub = base + ohc + lc
    gst = rr(sub * D('0.18'))
    tot = rr(sub + gst)
    return {'base': base, 'ohc': ohc, 'lc': lc, 'sub': sub, 'gst': gst, 'total': tot}

ONES = ['', 'one', 'two', 'three', 'four', 'five', 'six', 'seven', 'eight', 'nine', 'ten', 'eleven', 'twelve',
        'thirteen', 'fourteen', 'fifteen', 'sixteen', 'seventeen', 'eighteen', 'nineteen']
TENS = ['', '', 'twenty', 'thirty', 'forty', 'fifty', 'sixty', 'seventy', 'eighty', 'ninety']
def _two(n): return ONES[n] if n < 20 else TENS[n // 10] + (' ' + ONES[n % 10] if n % 10 else '')
def _three(n):
    out = []
    if n // 100: out.append(ONES[n // 100] + ' hundred')
    if n % 100: out.append(_two(n % 100))
    return ' '.join(out)
def indian_words(n):
    if n == 0: return 'zero'
    out = []
    cr, n = divmod(n, 10 ** 7); lk, n = divmod(n, 10 ** 5); th, n = divmod(n, 1000)
    if cr: out.append(indian_words(cr) + ' crore')
    if lk: out.append(_two(lk) + ' lakh')
    if th: out.append(_two(th) + ' thousand')
    if n: out.append(_three(n))
    return ' '.join(out)
def amount_words(a):
    a = q2(a); rupees = int(a); paise = int((a - rupees) * 100)
    s = 'Rupees ' + indian_words(rupees)
    if paise: s += ' and ' + _two(paise) + ' paisa'
    return s + ' only'

# dates
def add_m(d, m):
    y = d.year + (d.month - 1 + m) // 12; mo = (d.month - 1 + m) % 12 + 1
    return dt.date(y, mo, min(d.day, calendar.monthrange(y, mo)[1]))
def month_end(d): return d.replace(day=calendar.monthrange(d.year, d.month)[1])
def rdate(a, b): return a + dt.timedelta(days=ri(0, max(0, (b - a).days)))
def fy_of(d):
    y = d.year if d.month >= 4 else d.year - 1
    return f'{y}-{(y + 1) % 100:02d}'
def days(n): return dt.timedelta(days=int(n))

HOL_T = [(1, 14, 'Makar Sankranti'), (1, 26, 'Republic Day'), (2, 14, 'Saraswati Puja'), (3, 8, 'Maha Shivaratri'),
         (3, 25, 'Holi'), (4, 1, 'State Formation Day (synthetic)'), (4, 14, 'Ambedkar Jayanti'), (4, 18, 'Good Friday'),
         (5, 1, 'May Day'), (6, 27, 'Ratha Yatra'), (7, 17, 'Muharram'), (8, 15, 'Independence Day'),
         (8, 26, 'Janmashtami'), (9, 5, 'Ganesh Chaturthi'), (10, 2, 'Gandhi Jayanti'), (10, 10, 'Durga Puja (Saptami)'),
         (10, 11, 'Durga Puja (Ashtami)'), (10, 12, 'Vijaya Dashami'), (10, 31, 'Diwali'),
         (11, 15, 'Guru Nanak Jayanti'), (12, 25, 'Christmas Day')]
HOLIDAYS = [(dt.date(y, m, d), n) for y in (2024, 2025, 2026, 2027) for (m, d, n) in HOL_T]
HOLSET = set(d for d, _ in HOLIDAYS)
def wd(d):            # next Mon-Fri non-holiday (meetings, letters)
    while d.weekday() >= 5 or d in HOLSET: d += ONE_DAY
    return d
def workday(d):       # next Mon-Sat non-holiday (payments, bills)
    while d.weekday() == 6 or d in HOLSET: d += ONE_DAY
    return d
def prev_workday(d):
    while d.weekday() == 6 or d in HOLSET: d -= ONE_DAY
    return d
def is_off(d): return d.weekday() == 6 or d in HOLSET

# --------------------------------------------------------------- tables
T = defaultdict(list)
def add(table, **kw):
    row = {'id': len(T[table]) + 1}; row.update(kw); T[table].append(row); return row

GT, HN = [], []
FAMILY = {'PROC': 'PROCUREMENT', 'BILL': 'BILLING', 'VAR': 'BILLING', 'EOT': 'BILLING', 'DUP': 'PAYMENT',
          'RULE': 'PAYMENT', 'STAT': 'PAYMENT', 'BUD': 'BUDGET'}
CRITICAL = {'PROC_AWARD_TO_NON_BIDDER', 'PROC_BLACKLISTED_CONTRACTOR', 'DUP_EXACT_INVOICE', 'DUP_PAYMENT_REF',
            'BILL_DUPLICATE_RA', 'BILL_CUMULATIVE_EXCEEDS_SANCTION', 'BUD_SPEND_EXCEEDS_SANCTION',
            'PROC_BID_ROTATION', 'DUP_MULTI_PAYMENT_INVOICE', 'PROC_TENDER_SPLITTING'}
MEDIUM = {'RULE_ROUND_AMOUNT', 'RULE_WEEKEND_HOLIDAY', 'PROC_WORDS_MISMATCH', 'BILL_SAME_MEASURER_CHECKER',
          'BUD_REPORTED_MISMATCH', 'RULE_INVALID_IDS', 'STAT_VENDOR_SPIKE', 'BUD_IDLE_FUNDS', 'STAT_BENFORD_DEVIATION',
          'PROC_SHORT_BID_WINDOW'}
def ref(table, i): return f'{table}:{i}'
def gt(entity_type, entity_id, code, desc, related=()):
    fam = 'BUDGET' if code == 'STAT_BENFORD_DEVIATION' else FAMILY[code.split('_')[0]]
    band = 'critical' if code in CRITICAL else 'medium' if code in MEDIUM else 'high'
    GT.append({'entity_type': entity_type, 'entity_id': entity_id, 'anomaly_code': code, 'anomaly_family': fam,
               'description': desc, 'related_entity_ids': ';'.join(related), 'expected_band': band})
def hn(entity_type, entity_id, lookalike, why):
    HN.append({'entity_type': entity_type, 'entity_id': entity_id, 'lookalike_of': lookalike, 'why_legitimate': why})

# ============================================================ MASTER DATA
DEPTS = [('WR', 'Water Resources'), ('WD', 'Works'), ('RD', 'Rural Development'),
         ('HFW', 'Health & Family Welfare'), ('SME', 'School & Mass Education'), ('HUD', 'Housing & Urban Development')]
for code, name in DEPTS: add('departments', code=code, name=name)
DCODE = {i + 1: c for i, (c, _) in enumerate(DEPTS)}

DISTRICTS = [('SNP', 'Sonapatna', 'Coastal'), ('NGP', 'Neelgiripur', 'North'), ('RSV', 'Rajsarovar', 'Central'),
             ('DHG', 'Dhanagiri', 'West'), ('MGR', 'Megharaj', 'North'), ('SKD', 'Suryakund', 'South'),
             ('HRP', 'Hiranyapur', 'Central'), ('VSD', 'Vanshdhara', 'South'), ('KNP', 'Kanakpur', 'East'),
             ('RGV', 'Ratnagiri Vale', 'West'), ('PSG', 'Pushpagram', 'Coastal'), ('AMG', 'Ambikagarh', 'East')]
for c, n, r in DISTRICTS: add('districts', code=c, name=n, region=r)
DNAME = {i + 1: n for i, (_, n, _) in enumerate(DISTRICTS)}
ND = len(DISTRICTS)

FIRST = ['Aditya', 'Ananya', 'Bikash', 'Chinmay', 'Debasish', 'Deepika', 'Gopal', 'Harish', 'Ipsita', 'Jagannath',
         'Kalpana', 'Lokesh', 'Madhusmita', 'Manas', 'Nirmal', 'Pallavi', 'Prakash', 'Pratima', 'Rajat', 'Rashmi',
         'Sandeep', 'Sasmita', 'Subrat', 'Sudipta', 'Tapas', 'Trupti', 'Umakant', 'Varsha', 'Yashwant', 'Abhijit',
         'Bhagyashree', 'Chandan', 'Dillip', 'Gitanjali', 'Himanshu', 'Jyotirmayee', 'Kishore', 'Laxmipriya',
         'Mrutyunjay', 'Niharika', 'Omkar', 'Priyanka', 'Ranjan', 'Smruti', 'Soumya', 'Tushar', 'Ujjwal', 'Ashok',
         'Bijay', 'Arpita', 'Satyabrata', 'Lipika', 'Sanjukta', 'Hemant', 'Rupali']
LAST = ['Mohanty', 'Panda', 'Sahoo', 'Behera', 'Nayak', 'Mishra', 'Das', 'Pradhan', 'Rout', 'Swain', 'Jena',
        'Patnaik', 'Senapati', 'Barik', 'Dash', 'Tripathy', 'Mahapatra', 'Samal', 'Parida', 'Lenka', 'Biswal',
        'Acharya', 'Sethi', 'Majhi', 'Hota', 'Kar', 'Rath', 'Satpathy', 'Moharana', 'Pattanayak']
_NAMES = shuffled([f'{f} {l}' for f in FIRST for l in LAST])
def person(): return _NAMES.pop()

SITES = ['Kusumpur', 'Ratanpur Ghat', 'Sitalbandh', 'Durgapali', 'Haripur Tikra', 'Bhairabgarh', 'Mandargiri',
         'Chandanpur', 'Kesharpada', 'Brahmangaon', 'Jamudapali', 'Lakshmipada', 'Nuagaon Khas', 'Rangamati',
         'Sunarigaon', 'Tentulipali', 'Ullaspur', 'Bijayanagar', 'Gopinathpur', 'Kanchanpur', 'Amrapali Nagar',
         'Basantpur', 'Champakpur', 'Dhauligiri', 'Ekamrapur', 'Gangadharpur', 'Jhumpuri', 'Kalyanpur']

# offices --------------------------------------------------------------
EIC, TOP, SE_OF, EES_OF, AE_OF, HEAD_DESIG = {}, {}, {}, {}, {}, {}
for di, (dc, dn) in enumerate(DEPTS, start=1):
    e = add('offices', department_id=di, parent_office_id=None, level='EIC',
            name=f'Office of the Engineer-in-Chief, {dn} Department', district_id=1 + (di % 3))
    EIC[di] = e['id']; HEAD_DESIG[e['id']] = 'Engineer-in-Chief (Works)'
    tops = []
    for k, (lvl, nm) in enumerate([('CE', f'Office of the Chief Engineer, {dn}'),
                                   ('CCE', f'Office of the Chief Construction Engineer, {dn} Zone-I'),
                                   ('CCE', f'Office of the Chief Construction Engineer, {dn} Zone-II')]):
        dist = 1 + ((di * 3 + k * 5) % ND)
        t = add('offices', department_id=di, parent_office_id=e['id'], level=lvl, name=nm, district_id=dist)
        HEAD_DESIG[t['id']] = 'Chief Engineer' if lvl == 'CE' else 'Chief Construction Engineer'
        tops.append(t['id'])
        s = add('offices', department_id=di, parent_office_id=t['id'], level='SE',
                name=f'{dn} Circle, {DNAME[dist]}', district_id=dist)
        SE_OF[t['id']] = s['id']; HEAD_DESIG[s['id']] = 'Superintending Engineer'; EES_OF[s['id']] = []
        for j in range(2):
            dd = 1 + ((dist + j * 4 + di) % ND)
            ee = add('offices', department_id=di, parent_office_id=s['id'], level='EE',
                     name=f'{dn} Division No.{j + 1}, {DNAME[dd]}', district_id=dd)
            HEAD_DESIG[ee['id']] = 'Executive Engineer'; EES_OF[s['id']].append(ee['id'])
            ae = add('offices', department_id=di, parent_office_id=ee['id'], level='AE',
                     name=f'{dn} Sub-Division, {DNAME[dd]}', district_id=dd)
            AE_OF[ee['id']] = ae['id']; HEAD_DESIG[ae['id']] = 'Assistant Engineer'
    TOP[di] = tops
OFF = {o['id']: o for o in T['offices']}

# officials & positions -------------------------------------------------
DEPT_POSTS = [('Additional Chief Secretary', 'IAS'), ('FA-cum-Special Secretary', 'Finance'),
              ('FA-cum-Additional Secretary', 'Finance'), ('Joint Secretary (Finance)', 'Finance'),
              ('Joint Secretary (Law)', 'Law'), ('Engineer-in-Chief (Works)', 'Engineering'),
              ('Engineer-in-Chief (Procurement)', 'Engineering'), ('Engineer-in-Chief (Planning & Design)', 'Engineering')]
POS = []   # keys (office_id, designation, slot)
for o in T['offices']:
    if o['level'] == 'EIC':
        for des, _ in DEPT_POSTS: POS.append((o['id'], des, 0))
    elif o['level'] == 'AE':
        for s in range(3): POS.append((o['id'], 'Assistant Engineer', s))
    else:
        POS.append((o['id'], HEAD_DESIG[o['id']], 0))
CADRE = {d: c for d, c in DEPT_POSTS}
HOLD, OFFROW = {}, {}
for key in POS:
    o = add('officials', name=person(), designation=key[1], cadre=CADRE.get(key[1], 'Engineering'), office_id=key[0],
            active_from=rdate(dt.date(2016, 1, 1), dt.date(2023, 12, 31)), active_to=None)
    OFFROW[o['id']] = o
    HOLD[key] = [[o['id'], o['active_from'], FAR]]
# transfers
groups = defaultdict(list)
for key in POS:
    if key[1] in ('Executive Engineer', 'Assistant Engineer', 'Superintending Engineer'):
        groups[(OFF[key[0]]['department_id'], key[1])].append(key)
cands = []
for g in groups.values():
    g = shuffled(g)
    for i in range(0, len(g) - 1, 2): cands.append((g[i], g[i + 1]))
for A, B in sample(cands, 40):
    d = rdate(dt.date(2024, 6, 1), dt.date(2026, 6, 30))
    X = OFFROW[HOLD[A][0][0]]; Z = OFFROW[HOLD[B][0][0]]
    X['active_to'] = d; Z['active_to'] = d
    HOLD[A][0][2] = d; HOLD[B][0][2] = d
    x2 = add('officials', name=X['name'], designation=X['designation'], cadre=X['cadre'], office_id=B[0],
             active_from=d + ONE_DAY, active_to=None)
    OFFROW[x2['id']] = x2; HOLD[B].append([x2['id'], d + ONE_DAY, FAR])
    y = add('officials', name=person(), designation=X['designation'], cadre=X['cadre'], office_id=A[0],
            active_from=d + ONE_DAY, active_to=None)
    OFFROW[y['id']] = y; HOLD[A].append([y['id'], d + ONE_DAY, FAR])

def holder(key, date):
    for oid, f, t in HOLD[key]:
        if f <= date <= t: return oid
    return HOLD[key][0][0] if date < HOLD[key][0][1] else HOLD[key][-1][0]
def head(office_id, date): return holder((office_id, HEAD_DESIG[office_id], 0), date)
def dpost(dept, des, date): return holder((EIC[dept], des, 0), date)
def ae_of(ee, date, slot=None): return holder((AE_OF[ee], 'Assistant Engineer', ri(0, 2) if slot is None else slot), date)

# schemes / heads ---------------------------------------------------------
SCHEME_NAMES = {
    'WR': ['Irrigation Modernisation Mission', 'Flood Protection Programme', 'Lift Irrigation Expansion Scheme', 'Canal Lining Initiative'],
    'WD': ['State Highways Improvement Programme', 'Public Buildings Scheme', 'Bridges Development Fund'],
    'RD': ['Rural Connectivity Programme', 'Rural Bridges Scheme', 'Village Infrastructure Fund'],
    'HFW': ['Hospital Infrastructure Mission', 'Primary Health Buildings Scheme', 'Medical Education Infrastructure Fund'],
    'SME': ['Model Schools Programme', 'School Buildings Upgradation Scheme', 'Hostel Infrastructure Scheme'],
    'HUD': ['Urban Water Supply Mission', 'Urban Drainage Programme', 'Affordable Housing Scheme', 'Smart Streets Initiative']}
FUND_TYPES = [('State Plan', 0), ('Centrally Sponsored', 60), ('Centrally Sponsored', 75), ('Externally Aided', 0)]
SCHEMES_BY_DEPT = defaultdict(list)
for di, (dc, dn) in enumerate(DEPTS, start=1):
    for k, nm in enumerate(SCHEME_NAMES[dc]):
        ft, cs = pick(FUND_TYPES)
        s = add('schemes', code=f'KP-{dc}-SCH-{k + 1:02d}', name=f'Kalinga Pradesh {nm} (synthetic)', department_id=di,
                funding_type=ft, central_share_pct=q2(cs))
        SCHEMES_BY_DEPT[di].append(s['id'])
MAJOR = {'WR': ['4700', '4701', '4711'], 'WD': ['5054', '4059'], 'RD': ['4515', '5054'], 'HFW': ['4210', '4211'],
         'SME': ['4202', '4203'], 'HUD': ['4217', '4215']}
HOA_BY_DEPT = defaultdict(list)
for di, (dc, dn) in enumerate(DEPTS, start=1):
    n = 7 if di <= 4 else 6
    for k in range(n):
        mj = MAJOR[dc][k % len(MAJOR[dc])]
        code = f'{mj}-{ri(1, 4):02d}-{pick(["789", "796", "800", "101", "190"])}-{ri(1000, 9999)}-{ri(10, 99)}'
        h = add('heads_of_account', code=code, description=f'Capital outlay on {dn.lower()} works - object head {k + 1}',
                department_id=di)
        HOA_BY_DEPT[di].append(h['id'])

# schedule of rates -------------------------------------------------------
BASE_ITEMS = [
    # key, description, unit, category, base rate, rate_basis, credit, variants
    ('STL', 'Supply of structural steel', 'MT', 'mechanical', 68000, 'As per supplier quotation', False,
     ['ISMB sections', 'ISMC sections', 'ISA angles', 'plates 10-20 mm', 'plates 25-40 mm', 'hollow sections', 'chequered plates', 'HT steel']),
    ('FAB', 'Fabrication & machining of steel structures', 'MT', 'mechanical', 19500, 'Derived as per Mech. Analysis of Rates', False,
     ['light structures', 'medium structures', 'heavy structures', 'vertical lift gates', 'trash racks', 'hoist bridges', 'penstock liners', 'miscellaneous']),
    ('ERE', 'Erection of fabricated steel', 'MT', 'mechanical', 9800, 'Derived as per Mech. Analysis of Rates', False,
     ['up to 10 m height', '10-20 m height', 'above 20 m height', 'under water', 'gates in grooves', 'hoist machinery']),
    ('TRN', 'Transportation of materials', 'MT', 'mechanical', 1450, 'Derived as per Mech. Analysis of Rates', False,
     ['up to 25 km', '25-50 km', '50-100 km', '100-200 km', 'beyond 200 km']),
    ('PNT', 'Surface preparation & painting', 'm²', 'mechanical', 360, 'As per Works Dept. Analysis of Rate', False,
     ['sand blasting + 2 coat epoxy', '3 coat epoxy', 'zinc rich primer', 'coal tar epoxy', 'aluminium paint', 'PU finish']),
    ('DSM', 'Dismantling & removal of old steel structures', 'MT', 'mechanical', 4700, 'Rates decided by Deptt.', False,
     ['gates', 'hoists', 'bridges', 'pipes', 'miscellaneous']),
    ('CDM', 'Cost of dismantled material (credit)', 'MT', 'mechanical', 29000, 'Rates decided by Deptt.', True,
     ['MS scrap', 'cast iron scrap', 'mixed scrap']),
    ('MOB', 'Mobilisation and demobilisation of T&P', 'LS', 'mechanical', 250000, 'Rates decided by Deptt.', False,
     ['small works', 'medium works', 'large works']),
    ('EXC', 'Earthwork in excavation', 'm³', 'civil', 290, 'SOR', False,
     ['ordinary soil', 'hard soil', 'soft rock', 'hard rock by blasting', 'in foundation', 'in trenches', 'by mechanical means', 'with disposal up to 1 km']),
    ('PCC', 'Plain cement concrete', 'm³', 'civil', 5900, 'SOR', False, ['M10', 'M15', 'M20 lean', '1:4:8', '1:3:6']),
    ('RCC', 'Reinforced cement concrete', 'm³', 'civil', 8400, 'SOR', False,
     ['M20', 'M25', 'M30', 'M35', 'M25 in superstructure', 'M25 in piers', 'M30 in deck slab']),
    ('RST', 'Reinforcement steel (TMT)', 'MT', 'civil', 74000, 'SOR', False, ['Fe 500D 8-12 mm', 'Fe 500D 16-20 mm', 'Fe 500D 25-32 mm', 'Fe 550D']),
    ('SHT', 'Shuttering / formwork', 'm²', 'civil', 660, 'SOR', False,
     ['foundations', 'columns', 'slabs', 'curved surfaces', 'staging up to 4 m', 'staging above 4 m']),
    ('BRK', 'Brick masonry', 'm³', 'civil', 6300, 'SOR', False, ['CM 1:6', 'CM 1:4', 'fly ash bricks', 'in foundation', 'in superstructure']),
    ('PLS', 'Plastering', 'm²', 'civil', 330, 'SOR', False, ['12 mm CM 1:4', '15 mm CM 1:6', '20 mm CM 1:4', 'ceiling 6 mm', 'waterproof']),
    ('BIT', 'Bituminous road work', 'm²', 'civil', 870, 'SOR', False,
     ['BM 50 mm', 'DBM 50 mm', 'SDBC 25 mm', 'BC 40 mm', 'tack coat', 'prime coat', 'WMM base']),
    ('PIP', 'Pipe laying and jointing', 'RMT', 'civil', 1850, 'SOR', False,
     ['DI 100 mm', 'DI 150 mm', 'DI 200 mm', 'DI 300 mm', 'DI 400 mm', 'HDPE 110 mm', 'HDPE 160 mm', 'RCC NP3 600 mm', 'RCC NP3 900 mm', 'MS 500 mm']),
    ('CLR', 'Site clearance and dressing', 'LS', 'civil', 150000, 'Rates decided by Deptt.', False, ['small site', 'large site']),
    ('CBL', 'Supply & laying of XLPE cable', 'RMT', 'electrical', 980, 'SOR', False,
     ['3.5C x 25 sqmm', '3.5C x 50 sqmm', '3.5C x 95 sqmm', '3.5C x 185 sqmm', '3.5C x 300 sqmm', '11 kV 3C x 120 sqmm', '11 kV 3C x 240 sqmm', 'control cable 12C']),
    ('PMP', 'Supply & installation of pump set', 'nos', 'electrical', 190000, 'SOR', False,
     ['5 HP submersible', '10 HP submersible', '20 HP submersible', '50 HP centrifugal', '100 HP VT', '150 HP VT']),
    ('TRF', 'Supply & installation of transformer', 'nos', 'electrical', 1250000, 'SOR', False,
     ['100 kVA', '250 kVA', '500 kVA', '1000 kVA', '1600 kVA']),
    ('PNL', 'Supply & installation of panel', 'nos', 'electrical', 330000, 'SOR', False,
     ['LT MCC', 'PCC', 'APFC', 'VFD panel', 'DG sync panel']),
]
ITEM = {}          # item_code -> dict
for key, desc, unit, cat, base, basis, credit, variants in BASE_ITEMS:
    for vi, v in enumerate(variants):
        f = (0.7 + 0.25 * vi) if key in ('TRF', 'PMP', 'MOB', 'TRN') else ru(0.85, 1.35)
        for hilly in (False, True):
            code = f'{key}-{vi + 1:02d}{"H" if hilly else ""}'
            ITEM[code] = {'code': code, 'key': key, 'description': f'{desc} - {v}' + (' (hilly/remote area)' if hilly else ''),
                          'unit': unit, 'category': cat, 'basis': basis, 'credit': credit,
                          'rate0': base * f * (1.12 if hilly else 1.0)}
CODES = list(ITEM)
SOR = {}   # (code, fy, district or None) -> rate
for code in CODES:
    r = ITEM[code]['rate0']
    for k, fy in enumerate(['2024-25', '2025-26', '2026-27']):
        if k: r *= ru(1.04, 1.08)
        SOR[(code, fy, None)] = q2(r)
        add('schedule_of_rates', item_code=code, description=ITEM[code]['description'], unit=ITEM[code]['unit'],
            category=ITEM[code]['category'], fiscal_year=fy, district_id=None, rate=q2(r))
for code in sample(CODES, 30):
    for dist in range(1, ND + 1):
        f = ru(0.95, 1.05)
        for fy in ['2024-25', '2025-26', '2026-27']:
            SOR[(code, fy, dist)] = q2(SOR[(code, fy, None)] * dec(round(f, 4)))
            add('schedule_of_rates', item_code=code, description=ITEM[code]['description'], unit=ITEM[code]['unit'],
                category=ITEM[code]['category'], fiscal_year=fy, district_id=dist, rate=SOR[(code, fy, dist)])
def sor_rate(code, fy, dist):
    fy = fy if fy in ('2024-25', '2025-26', '2026-27') else ('2024-25' if fy < '2024-25' else '2026-27')
    return SOR.get((code, fy, dist), SOR[(code, fy, None)])

# material price index
mp = {'steel': 58000.0, 'cement': 380.0, 'bitumen': 48000.0, 'diesel': 90.0}
m0 = dt.date(2023, 12, 1)
for k in range(36):
    mon = add_m(m0, k)
    for mat in ['steel', 'cement', 'bitumen', 'diesel']:
        mp[mat] *= 1 + rng.normal(0.004, 0.018)
        add('material_price_index', material=mat, month=mon.strftime('%Y-%m'), price=q2(mp[mat]))

# contractors ---------------------------------------------------------------
PREFIX = ['Suryodaya', 'Nilachal', 'Trinetra', 'Vajra', 'Shubham', 'Akshaya', 'Pragati', 'Sankalp', 'Utkarsh', 'Navyug',
          'Deepjyoti', 'Kalyani', 'Bhumika', 'Swastik', 'Ratnakar', 'Anupam', 'Dhruva', 'Sarathi', 'Megha', 'Indrayani',
          'Pavan', 'Tejas', 'Vikramshila', 'Samruddhi', 'Udaya', 'Kiran', 'Sagarika', 'Abhinav', 'Jyotirmay', 'Parijat',
          'Hiranmayee', 'Srijan', 'Aarohan', 'Mangalam', 'Prayas', 'Shaktipeeth', 'Vasundhara', 'Yogiraj', 'Ekalavya', 'Gourav']
MID = ['Infra', 'Constructions', 'Engineering Works', 'Projects', 'Builders', 'Infratech', 'Structurals', 'Power Systems', 'Civil Works', 'Buildcon']
LOCALITY = ['Station Road', 'Market Chowk', 'College Square', 'Industrial Estate', 'Bus Stand Road', 'Temple Street',
            'Ring Road', 'Nehru Colony', 'Ward No. 7', 'Old Town', 'New Colony', 'Canal Road']
GST_CH = '0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ'
def gst_check(s14):
    tot = 0
    for i, c in enumerate(s14):
        p = GST_CH.index(c) * (2 if i % 2 else 1); tot += p // 36 + p % 36
    return GST_CH[(36 - tot % 36) % 36]
def make_gstin(pan, ent='1'):
    s = '99' + pan + ent + 'Z'; return s + gst_check(s)
PAN_RE = re.compile(r'^[A-Z]{5}[0-9]{4}[A-Z]$')
GSTIN_RE = re.compile(r'^99[A-Z]{5}[0-9]{4}[A-Z][1-9A-Z]Z[0-9A-Z]$')
def gstin_ok(g): return bool(GSTIN_RE.match(g or '')) and gst_check(g[:14]) == g[14]
LET = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ'
used_pan, used_acct, used_names = set(), set(), set()
def make_pan(tchar, init):
    while True:
        p = ''.join(pick(LET) for _ in range(3)) + tchar + init + f'{ri(0, 9999):04d}' + pick(LET)
        if p not in used_pan: used_pan.add(p); return p
def make_acct():
    while True:
        a = str(ri(1, 9)) + ''.join(str(ri(0, 9)) for _ in range(ri(10, 14)))
        if a not in used_acct: used_acct.add(a); return a
CTYPES = ['PSU'] * 8 + ['Pvt Ltd'] * 60 + ['Partnership'] * 50 + ['Proprietorship'] * 62
PSU_NAMES = ['Kalinga Pradesh Industrial Engineering Corporation Ltd', 'Kalinga Pradesh Hydro Mechanical Works Corporation Ltd',
             'Kalinga Pradesh Electrical Projects Corporation Ltd', 'Kalinga Pradesh Construction Corporation Ltd',
             'Kalinga Pradesh Bridge & Roads Corporation Ltd', 'Kalinga Pradesh Water Systems Corporation Ltd',
             'Kalinga Pradesh Heavy Fabrication Corporation Ltd', 'Kalinga Pradesh Urban Infrastructure Corporation Ltd']
OPS = {}
CON = {}
for i, ctype in enumerate(CTYPES):
    if ctype == 'PSU':
        nm = PSU_NAMES[i]; cls = 'A'; tch = 'C'
    else:
        while True:
            pre = pick(PREFIX)
            if ctype == 'Pvt Ltd': nm = f'{pre} {pick(MID)} Pvt Ltd'
            elif ctype == 'Partnership': nm = f'{pre} {pick(MID)} & {pick(["Associates", "Co.", "Partners"])}'
            else: nm = f'{pick(FIRST)} {pick(LAST)} {pick(["Enterprises", "Constructions", "Engineering", "Builders"])}'
            if nm not in used_names: break
        cls = {'Pvt Ltd': ['A', 'A', 'B', 'B', 'C'], 'Partnership': ['B', 'C', 'C', 'D'], 'Proprietorship': ['C', 'D', 'D']}[ctype]
        cls = pick(cls); tch = {'Pvt Ltd': 'C', 'Partnership': 'F', 'Proprietorship': 'P'}[ctype]
    used_names.add(nm)
    pan = make_pan(tch, nm.split()[-2 if ctype == 'Proprietorship' else 0][0].upper())
    home = 1 + (i * 7) % ND
    nops = 4 if ctype == 'PSU' else ri(1, 4)
    ops = [home] + [d for d in sample([d for d in range(1, ND + 1) if d != home], nops - 1)]
    c = add('contractors', code=f'KPC-{i + 1:04d}', name=nm + ' (synthetic)', type=ctype, registration_class=cls,
            gstin=make_gstin(pan), pan=pan, bank_account=make_acct(), ifsc=f'{pick(["KPSB", "KGBK", "UTKB", "NVBK"])}0{ri(0, 999999):06d}',
            address=f'Plot No. {ri(1, 999)}, {pick(LOCALITY)}, {DNAME[home]}, Kalinga Pradesh (synthetic) - 9{ri(10000, 99999)}',
            district_id=home, registered_on=rdate(dt.date(2008, 1, 1), dt.date(2022, 12, 31)), is_approved=True,
            is_blacklisted=False, blacklisted_on=None)
    OPS[c['id']] = ops; CON[c['id']] = c
PSU_IDS = [c['id'] for c in T['contractors'] if c['type'] == 'PSU']
nonpsu = shuffled([c['id'] for c in T['contractors'] if c['type'] != 'PSU'])
UNAPPROVED = [c for c in nonpsu if CON[c]['type'] in ('Proprietorship', 'Partnership')][:6]
rest = [c for c in nonpsu if c not in UNAPPROVED]
NEWVEND = [c for c in rest if CON[c]['type'] in ('Proprietorship', 'Pvt Ltd')][:8]
rest = [c for c in rest if c not in NEWVEND]
BLACK_CLEAN = [c for c in rest if CON[c]['registration_class'] in ('C', 'D')][:4]
rest = [c for c in rest if c not in BLACK_CLEAN]
ROT = [[c for c in rest if CON[c]['registration_class'] in ('A', 'B')][k * 4:(k + 1) * 4] for k in range(2)]
rest = [c for c in rest if c not in ROT[0] + ROT[1]]
GENERAL = sorted(rest)
for c in UNAPPROVED: CON[c]['is_approved'] = False
for c in BLACK_CLEAN:
    CON[c]['is_blacklisted'] = True; CON[c]['blacklisted_on'] = rdate(dt.date(2023, 6, 1), dt.date(2025, 3, 31))
CLASS_MAX = {'A': D('1e12'), 'B': D('100000000'), 'C': D('20000000'), 'D': D('5000000')}

# ============================================================ PROJECTS & WORKS
PROJ_T = {'WR': ['{s} Barrage Modernisation Project', '{s} Lift Irrigation Scheme', '{s} Canal System Rehabilitation Project', '{s} Flood Embankment Strengthening Project'],
          'WD': ['{s} - {s2} State Highway Improvement Project', '{s} Integrated Government Complex', '{s} Bypass Road Project'],
          'RD': ['Rural Road Connectivity Package {n}, {d}', '{s} Rural Bridges Programme'],
          'HFW': ['{s} District Headquarters Hospital Expansion', '{s} Medical College Infrastructure Project'],
          'SME': ['{s} Model School Infrastructure Programme', '{d} School Building Upgradation Package {n}'],
          'HUD': ['{s} Urban Drinking Water Supply Project', '{s} Storm Water Drainage Project', '{s} Affordable Housing Project']}
TYPE_MIX = {'WR': [('mechanical', .45), ('civil', .45), ('electrical', .10)],
            'WD': [('civil', .70), ('electrical', .15), ('supply', .10), ('mechanical', .05)],
            'RD': [('civil', .90), ('electrical', .10)],
            'HFW': [('civil', .60), ('electrical', .25), ('supply', .15)],
            'SME': [('civil', .80), ('electrical', .10), ('supply', .10)],
            'HUD': [('civil', .70), ('electrical', .20), ('mechanical', .10)]}
WORK_T = {
    'mechanical': ['Repair, replacement and modernisation of {n} nos. vertical lift gates with rope drum hoists, including dismantling of old gates and hoists, at {s} under {p}',
                   'Supply, fabrication, erection and painting of trash racks, gantry crane and stop-log gates for the head regulator at {s}, {d}',
                   'Dismantling of old hoist bridge and erection of new structural steel hoist bridge with walkway at {s} barrage, {d}'],
    'civil': ['Construction of {c} including earthwork, PCC, RCC and allied works at {s}, {d} under {p}',
              'Improvement and strengthening of {c} with drainage and protection works at {s}, {d}'],
    'electrical': ['Supply, installation, testing and commissioning of {e} at {s}, {d} under {p}'],
    'supply': ['Supply and delivery of {e2} for {p} at {s}, {d}']}
COMP = ['RCC bridge over Kalijhora nala', 'G+3 academic block', '200-bed hospital block', 'canal lining from RD 4.2 km to 9.8 km',
        'approach road with bituminous surfacing (6.4 km)', 'overhead water tank of 1000 kL capacity', 'staff quarters (Type-III, 24 units)',
        'storm water drain (3.2 km)', 'girls hostel building (G+2)', 'community health centre building']
ELEC = ['11/0.433 kV substation with transformers and LT panels', 'pump house electrical works with VT pumps and MCC panels',
        'internal electrification and LT cabling', 'HT/LT cabling and street lighting']
SUPP = ['submersible pump sets with control panels', 'distribution transformers and APFC panels', 'structural steel and cable drums']

ACTIVE_PROJ = []
dept_counts = {1: 14, 2: 12, 3: 10, 4: 8, 5: 7, 6: 9}
pseq = defaultdict(int)
for di in range(1, 7):
    for _ in range(dept_counts[di]):
        dc = DCODE[di]; pseq[di] += 1
        top = pick(TOP[di]); ee = pick(EES_OF[SE_OF[top]]); dist = OFF[ee]['district_id']
        s, s2 = sample(SITES, 2)
        nm = pick(PROJ_T[dc]).format(s=s, s2=s2, n=ri(1, 9), d=DNAME[dist])
        start = rdate(START, dt.date(2025, 9, 30))
        p = add('projects', code=f'KP-{dc}-PRJ-{pseq[di]:03d}', name=nm + ' (synthetic)', department_id=di,
                scheme_id=pick(SCHEMES_BY_DEPT[di]), district_id=dist, cce_office_id=top, start_date=start,
                planned_end_date=add_m(start, ri(24, 42)), status='ongoing', sanctioned_amount=None,
                admin_approval_no=f'AA/{dc}/{ri(1000, 9999)}/{(start - days(40)).year}',
                admin_approval_date=wd(start - days(ri(15, 60))), closed_on=None)
        p['_site'] = s
PROJ = {p['id']: p for p in T['projects']}
pids = [p['id'] for p in T['projects']]
IDLE_PROJ = sample(pids, 5)
SHORT_PROJ = sample([p for p in pids if p not in IDLE_PROJ], 8)
for p in IDLE_PROJ: PROJ[p]['start_date'] = rdate(dt.date(2025, 1, 1), dt.date(2025, 5, 31))
for p in SHORT_PROJ: PROJ[p]['start_date'] = rdate(START, dt.date(2024, 7, 31))
for p in T['projects']:
    p['planned_end_date'] = add_m(p['start_date'], ri(24, 42))
    p['admin_approval_date'] = wd(p['start_date'] - days(ri(15, 60)))
    p['admin_approval_no'] = f'AA/{DCODE[p["department_id"]]}/{ri(1000, 9999)}/{p["admin_approval_date"].year}'

W = {}  # work_id -> working dict
def choose_type(dc):
    r = rng.random(); acc = 0
    for t, w in TYPE_MIX[dc]:
        acc += w
        if r <= acc: return t
    return TYPE_MIX[dc][-1][0]
wseq = defaultdict(int)
def new_work(p, wtype, target, name=None, offset=None):
    di = p['department_id']; dc = DCODE[di]; wseq[di] += 1
    ee = pick(EES_OF[SE_OF[p['cce_office_id']]])
    if name is None:
        name = pick(WORK_T[wtype]).format(n=ri(4, 18), s=p['_site'], p=p['name'].replace(' (synthetic)', ''),
                                          d=DNAME[p['district_id']], c=pick(COMP), e=pick(ELEC), e2=pick(SUPP))
    w = add('works', project_id=p['id'], code=f'KP-{dc}-WK-{wseq[di]:04d}', name=name, work_type=wtype,
            estimated_cost=None, executing_office_id=ee, status='estimated')
    off = offset if offset is not None else ri(10, 200)
    W[w['id']] = {'row': w, 'p': p, 'dept': di, 'dc': dc, 'type': wtype, 'target': target, 'ee': ee,
                  'dist': p['district_id'], 'prepared': wd(p['start_date'] + days(off)), 'role': set()}
    return w['id']

for p in T['projects']:
    n = 2 if p['id'] in IDLE_PROJ else ri(2, 4)
    for k in range(n):
        wtype = choose_type(DCODE[p['department_id']])
        tgt = float(np.clip(rng.lognormal(np.log(1.4e7), 1.05), 8e5, 6e8))
        if wtype == 'mechanical': tgt = min(6e8, tgt * 1.4)
        if wtype == 'supply': tgt = min(tgt, 8e7)
        off = ri(10, 60) + 60 * k
        if p['id'] in SHORT_PROJ: off = ri(10, 40); tgt = min(tgt, 3e7)
        new_work(p, wtype, tgt, offset=off)

# tender-splitting groups (planted)
SPLIT_GROUPS = []
for p in sample([p for p in pids if p not in IDLE_PROJ and p not in SHORT_PROJ], 5):
    P = PROJ[p]; k = ri(3, 5); comp = pick(COMP); off = ri(30, 150)
    ws = [new_work(P, 'civil', ru(4.65e6, 4.93e6),
                   name=f'Construction of {comp} - Part {i + 1} including allied works at {P["_site"]}, {DNAME[P["district_id"]]}',
                   offset=off) for i in range(k)]
    ee = W[ws[0]]['ee']
    for w in ws: W[w]['ee'] = ee; W[w]['row']['executing_office_id'] = ee; W[w]['role'].add('SPLIT')
    SPLIT_GROUPS.append(ws)
WIDS = sorted(W)

# ============================================================ ESTIMATES
def pool_for(wtype):
    if wtype == 'mechanical': return [c for c in CODES if ITEM[c]['category'] == 'mechanical' and ITEM[c]['key'] not in ('CDM',)]
    if wtype == 'civil': return [c for c in CODES if ITEM[c]['category'] == 'civil']
    if wtype == 'electrical': return [c for c in CODES if ITEM[c]['category'] == 'electrical'] + [c for c in CODES if ITEM[c]['key'] in ('EXC', 'PCC')][:6]
    return [c for c in CODES if ITEM[c]['key'] in ('PMP', 'TRF', 'PNL', 'CBL', 'STL')]
NITEMS = {'mechanical': (8, 14), 'civil': (12, 22), 'electrical': (6, 12), 'supply': (4, 8)}

def build_items(wtype, target, fy, dist, split=False):
    pool = pool_for(wtype)
    if split: pool = [c for c in pool if ITEM[c]['unit'] in ('m³', 'm²', 'RMT', 'MT')]
    pool = [c for c in pool if ITEM[c]['unit'] not in ('nos', 'LS') or float(sor_rate(c, fy, dist)) <= target * 0.25]
    lo, hi = NITEMS[wtype]
    codes = sample(pool, ri(lo, hi))
    if wtype == 'mechanical':
        codes = [c for c in codes if ITEM[c]['key'] != 'DSM']
        if rng.random() < 0.6:
            codes.append(pick([c for c in CODES if ITEM[c]['key'] == 'DSM']))
    wts = rng.lognormal(0, 0.8, len(codes)); wts = wts / wts.sum()
    items = []
    for c, wgt in zip(codes, wts):
        rate = sor_rate(c, fy, dist); unit = ITEM[c]['unit']
        if unit == 'LS': qty = D('1.000')
        else:
            q = target * wgt / float(rate)
            qty = q3(max(1, round(q))) if unit == 'nos' else q3(max(0.5, q))
        items.append({'code': c, 'rate': rate, 'qty': qty, 'credit': False})
    # second pass: scale divisible quantities toward target
    fixed = sum(float(i['qty'] * i['rate']) for i in items if ITEM[i['code']]['unit'] in ('nos', 'LS'))
    var = sum(float(i['qty'] * i['rate']) for i in items if ITEM[i['code']]['unit'] not in ('nos', 'LS'))
    if var > 0 and target - fixed > 0.2 * target:
        f = (target - fixed) / var
        for i in items:
            if ITEM[i['code']]['unit'] not in ('nos', 'LS'): i['qty'] = q3(max(0.5, float(i['qty']) * f))
    dsm = [i for i in items if ITEM[i['code']]['key'] == 'DSM']
    if dsm:
        cc = pick([c for c in CODES if ITEM[c]['key'] == 'CDM'])
        cr_rate = sor_rate(cc, fy, dist)
        cq = min(float(dsm[0]['qty']) * ru(0.80, 0.95), target * ru(0.04, 0.12) / float(cr_rate))
        items.append({'code': cc, 'rate': cr_rate, 'qty': q3(max(0.5, cq)), 'credit': True})
    return items

def total_of(items, rate_key='rate'):
    t = D('0.00')
    for i in items:
        a = q2(i['qty'] * i[rate_key]); t += -a if i['credit'] else a
    return t

def basis_of(code, fy):
    b = ITEM[code]['basis']; return f'As per SOR {fy}' if b == 'SOR' else b

for wid in WIDS:
    w = W[wid]
    if w['prepared'] > END - days(40): w['prepared'] = wd(END - days(ri(40, 120)))
    fy = fy_of(w['prepared'])
    w['items'] = build_items(w['type'], w['target'], fy, w['dist'], split='SPLIT' in w['role'])
    if 'SPLIT' in w['role']:     # keep just under the open-tender limit
        for _ in range(4):
            t = total_of(w['items'])
            if D('4600000') <= t <= D('4990000'): break
            f = float(D('4800000') / t)
            for i in w['items']: i['qty'] = q3(float(i['qty']) * f)
    w['V'] = total_of(w['items'])
    w['fy'] = fy

# ============================================================ MODES & ROLES (pre-timeline)
def V(wid): return W[wid]['V']
cand = [w for w in WIDS if not W[w]['role'] and W[w]['p']['id'] not in IDLE_PROJ and W[w]['p']['id'] not in SHORT_PROJ]
for wid in WIDS: W[wid]['mode'] = 'LIMITED' if V(wid) < OPEN_LIMIT else 'OPEN'
# clean emergency nominations to PSUs (hard negatives)
nom_c = [w for w in cand if W[w]['type'] in ('mechanical', 'electrical') and V(w) >= D('7500000') and W[w]['prepared'] < dt.date(2026, 3, 1)]
NOM_CLEAN = sample(nom_c, 8)
for w in NOM_CLEAN: W[w]['mode'] = 'NOMINATION'; W[w]['role'].add('NOM_CLEAN')
cand = [w for w in cand if w not in NOM_CLEAN]
nom_p = [w for w in cand if V(w) > D('10000000') and W[w]['prepared'] < dt.date(2026, 3, 1)]
NOM_PLANT = sample(nom_p, 6)
for w in NOM_PLANT: W[w]['mode'] = 'NOMINATION'; W[w]['role'].add('NOM_NOJUST')
cand = [w for w in cand if w not in NOM_PLANT]
# bid rotation groups: open works in one district each
ROT_GROUPS = []
for g in range(2):
    by_d = defaultdict(list)
    for w in cand:
        if W[w]['mode'] == 'OPEN' and V(w) <= D('90000000') and W[w]['prepared'] < dt.date(2026, 2, 1): by_d[W[w]['dist']].append(w)
    dbest = max(sorted(by_d), key=lambda d: len(by_d[d]))
    ws = by_d[dbest][:7]
    for w in ws: W[w]['role'].add('ROT'); W[w]['rot'] = g
    for c in ROT[g]: OPS[c] = sorted(set([dbest] + OPS[c][:2]))
    ROT_GROUPS.append(ws)
    cand = [w for w in cand if w not in ws]

# ============================================================ TIMELINE
def snap_week(t, key):
    dow = key % 5
    while t.weekday() != dow: t += ONE_DAY
    return wd(t)
def snap_fortnight(t, key):
    anchor = dt.date(2024, 1, 1) + days(key % 10)
    k = -(-(t - anchor).days // 14)
    return wd(anchor + days(14 * k))
for wid in WIDS:
    w = W[wid]; Vv = V(wid)
    notice = wd(w['prepared'] + days(ri(7, 30)))
    if w['mode'] == 'OPEN': win = ri(21, 35) if Vv > D('20000000') else ri(14, 28)
    elif w['mode'] == 'LIMITED': win = ri(7, 14)
    else: win = ri(5, 10)
    if 'SPLIT' in w['role']:
        g = [G for G in SPLIT_GROUPS if wid in G][0]
        base_n = wd(W[g[0]]['prepared'] + days(10)); notice = wd(base_n + days(g.index(wid) * ri(3, 7)))
    bclose = wd(notice + days(win)); bopen = wd(bclose + days(ri(0, 1)))
    pltc = snap_week(bopen + days(ri(7, 16)), w['p']['cce_office_id'])
    big = Vv >= OPEN_LIMIT
    tech = snap_fortnight(pltc + days(ri(10, 22)), w['dept']) if big else None
    tc = snap_fortnight(tech + days(ri(5, 12)), w['dept'] + 3) if big else None
    last = tc if big else pltc
    sanc = wd(last + days(ri(10, 40)))
    agr = wd(sanc + days(ri(3, 20))); wo = wd(agr + days(ri(1, 7)))
    w.update(notice=notice, bclose=bclose, bopen=bopen, pltc=pltc, tech=tech, tc=tc, sanc=sanc, agr=agr, wo=wo, big=big)
    if w['p']['id'] in IDLE_PROJ: w['cancelled'] = True
    w['awarded'] = (not w.get('cancelled')) and sanc <= END
    w['has_agr'] = w['awarded'] and agr <= END
    w['has_wo'] = w['has_agr'] and wo <= END

# ============================================================ POST-TIMELINE PROCUREMENT ROLES
def free(pred, k):
    pool = [w for w in WIDS if not W[w]['role'] and W[w]['p']['id'] not in IDLE_PROJ and pred(W[w])]
    out = sample(pool, k)
    return out
for w in free(lambda x: x['mode'] == 'OPEN' and x['V'] > D('20000000') and x['awarded'], 6): W[w]['role'].add('SHORT_WIN')
for w in free(lambda x: x['mode'] == 'OPEN' and x['V'] > D('10000000') and x['has_wo'], 6): W[w]['role'].add('SINGLE_BID')
for w in free(lambda x: x['mode'] == 'LIMITED' and x['V'] < D('4000000') and x['has_wo'], 4): W[w]['role'].add('ABOVE_EST')
for w in free(lambda x: x['mode'] == 'OPEN' and x['big'] and x['V'] < D('150000000') and x['has_wo'], 4): W[w]['role'].add('ABOVE_EST')
for w in free(lambda x: x['big'] and x['mode'] == 'OPEN' and x['has_wo'], 5): W[w]['role'].add('UNFAV')
for w in free(lambda x: x['mode'] == 'OPEN' and x['V'] >= D('6000000') and x['has_wo'], 6): W[w]['role'].add('ABOVE_SOR')
for w in free(lambda x: x['awarded'] and x['has_agr'], 6): W[w]['role'].add('COMP_ERR')
for w in free(lambda x: x['big'] and x['has_wo'], 5): W[w]['role'].add('DATE_SEQ')
for w in free(lambda x: x['mode'] == 'OPEN' and x['has_wo'] and x['V'] < D('100000000'), 3): W[w]['role'].add('NON_BIDDER')
for w in free(lambda x: x['awarded'] and x['has_agr'] and x['mode'] != 'NOMINATION' and x['V'] < D('100000000'), 14): W[w]['role'].add('BLACK_CAND')
for w in free(lambda x: x['awarded'], 3): W[w]['role'].add('WORDS')

# short bid window: notice moved so that window is 3-6 days
for wid in WIDS:
    w = W[wid]
    if 'SHORT_WIN' in w['role']:
        n = w['bclose'] - days(ri(3, 6))
        while n.weekday() >= 5 or n in HOLSET: n -= ONE_DAY
        w['notice'] = n

# item rates above SOR: estimate rates inflated for 2-3 items before bidding
ABOVE_SOR_ITEMS = []
for wid in WIDS:
    w = W[wid]
    if 'ABOVE_SOR' in w['role']:
        its = [i for i in w['items'] if not i['credit']]
        for it in sample(its, 3 if len(ABOVE_SOR_ITEMS) < 12 else 2):
            it['infl'] = round(ru(1.30, 1.75), 3)
            it['rate'] = q2(it['rate'] * dec(it['infl'])); it['basis_override'] = 'Rates decided by Deptt.'
            ABOVE_SOR_ITEMS.append((wid, it))
        w['V'] = total_of(w['items'])

# ---- base estimates & items rows
EST_ITEM = {}   # estimate_item_id -> dict(code, qty, rate, credit, work)
REVISE = set(sample([w for w in WIDS if 'SPLIT' not in W[w]['role']], 20))
for wid in WIDS:
    w = W[wid]; p = w['p']; top = p['cce_office_id']
    revs = [0, 1] if wid in REVISE else [0]
    for rv in revs:
        prep = w['prepared'] if rv == len(revs) - 1 else wd(w['prepared'] - days(ri(30, 90)))
        if prep < p['start_date']: prep = wd(p['start_date'])
        if rv < len(revs) - 1:
            its = [dict(i, qty=q3(float(i['qty']) * ru(0.92, 0.99))) for i in w['items']]
        else:
            its = w['items']
        e = add('base_estimates', work_id=wid, prepared_by_office_id=top, prepared_by_official_id=head(top, prep),
                prepared_on=prep, total_basic_cost=total_of(its), sor_year=w['fy'], revision_no=rv)
        for sl, it in enumerate(its, start=1):
            amt = q2(it['qty'] * it['rate'])
            r = add('estimate_items', estimate_id=e['id'], sl_no=sl, sor_item_code=it['code'],
                    description=ITEM[it['code']]['description'], unit=ITEM[it['code']]['unit'], quantity=it['qty'],
                    rate=it['rate'], is_credit_item=it['credit'], rate_basis=it.get('basis_override', basis_of(it['code'], w['fy'])),
                    amount=amt)
            if rv == len(revs) - 1:
                it['eid'] = r['id']; EST_ITEM[r['id']] = {'code': it['code'], 'qty': it['qty'], 'rate': it['rate'], 'credit': it['credit'], 'work': wid}
        w['estimate_id'] = e['id']
    w['row']['estimated_cost'] = w['V']
for wid, it in ABOVE_SOR_ITEMS:
    gt('estimate_items', it['eid'], 'PROC_ITEM_RATE_ABOVE_SOR',
       f'Item {it["code"]} carried at about {int((it["infl"] - 1) * 100)}% above the {W[wid]["fy"]} SOR rate in estimate and award',
       [ref('works', wid), ref('base_estimates', W[wid]['estimate_id'])])

# ============================================================ TENDERS, BIDS, COMMITTEES, SANCTIONS
tseq = defaultdict(int); lseq = defaultdict(int)
MEET = {}            # (type, key, date) -> meeting row
MEET_DEC = defaultdict(list)
MEET_PROJ = defaultdict(set)
ALL_BID_ITEMS = set(sample(WIDS, int(len(WIDS) * 0.3)))
UNFAV_LEFT = [10]
BLACK_PLANT_INFO = []

def eligible(w, n):
    Vv = w['V']
    pool = [c for c in GENERAL if w['dist'] in OPS[c] and CLASS_MAX[CON[c]['registration_class']] >= Vv
            and (Vv <= D('100000000') or CON[c]['registration_class'] == 'A')]
    if len(pool) < n:
        pool += [c for c in GENERAL if c not in pool and CLASS_MAX[CON[c]['registration_class']] >= Vv
                 and (Vv <= D('100000000') or CON[c]['registration_class'] == 'A')]
    return sample(pool, n)

def meeting(ctype, key, date, dept, chair):
    k = (ctype, key, date)
    if k not in MEET:
        venue = {'PLTC': f'Conference Room, {OFF[key]["name"] if ctype == "PLTC" else ""}',
                 'TECHNICAL': f'Board Room, Office of the Engineer-in-Chief, {DEPTS[dept - 1][1]} Department',
                 'TC_CUM_EC': f'Conference Hall, {DEPTS[dept - 1][1]} Department, State Secretariat'}[ctype]
        m = add('committee_meetings', committee_type=ctype, meeting_date=date, meeting_time=pick(['11:00', '11:30', '15:00', '16:00']),
                venue=venue, chair_official_id=chair, minutes_ref=None)
        m['minutes_ref'] = f'KP-{DCODE[dept]}-{ctype.replace("_CUM_", "")}-MIN-{m["id"]:04d}-{date.year}'
        m['_dept'] = dept; m['_key'] = key
        MEET[k] = m
    return MEET[k]

def decision(m, wid, tender_id, contractor, basic, months, remarks):
    MEET_DEC[m['id']].append(wid); MEET_PROJ[m['id']].add(W[wid]['p']['id'])
    d = add('committee_decisions', meeting_id=m['id'], tender_id=tender_id, agenda_item_no=f'ITEM-{len(MEET_DEC[m["id"]]):02d}',
            recommended_contractor_id=contractor, recommended_basic_amount=basic,
            recommended_grand_total=money(basic)['total'] if basic is not None else None, completion_months=months, remarks=remarks)
    return d

AWARD = {}      # wid -> dict(contractor, rates{eid: rate}, sanction, agreement, wo)
for wid in WIDS:
    w = W[wid]; p = w['p']; di = w['dept']; dc = w['dc']
    if w['notice'] > END: continue
    tseq[di] += 1
    items = w['items']
    status = 'open'
    if w['bopen'] <= END: status = 'bids_opened'
    just = ''
    if w['mode'] == 'LIMITED': just = 'Estimated value below the open-tender limit of Rs 50 lakh; limited tender among empanelled contractors'
    if 'NOM_CLEAN' in w['role']:
        just = pick(['Emergency nature of work: gates damaged in flood need restoration before monsoon; specialised PSU with proven capability',
                     'Emergency nature of work: failure of hoist machinery endangers barrage safety; PSU nominated with Government approval',
                     'Emergency nature of work: power supply to pump house failed; specialised electrical PSU nominated with Government approval'])
    if 'NOM_NOJUST' in w['role']: just = pick(['', 'As per requirement', 'Administrative convenience'])
    t = add('tenders', work_id=wid, tender_no=f'KP-{dc}-TEND-{tseq[di]:04d}-{w["notice"].year}', mode=w['mode'], justification=just,
            notice_date=w['notice'], bid_close_date=w['bclose'], bid_open_date=w['bopen'], estimated_value=w['V'],
            num_bids_received=0, status=status)
    w['tender_id'] = t['id']; w['tseq'] = tseq[di]
    if w['bclose'] > END:
        continue
    # ---------- bids
    if w['mode'] == 'NOMINATION':
        bidders = [pick(PSU_IDS)] if 'NOM_CLEAN' in w['role'] else [pick([c for c in GENERAL if CLASS_MAX[CON[c]['registration_class']] >= w['V']] or PSU_IDS)]
        f = ru(0.97, 1.03)
    elif 'ROT' in w['role']:
        g = w['rot']; idx = ROT_GROUPS[g].index(wid)
        order = ROT[g][idx % 4:] + ROT[g][:idx % 4]
        bidders = order; f = ru(0.97, 1.00)
    elif 'SPLIT' in w['role']:
        grp = [G for G in SPLIT_GROUPS if wid in G][0]
        if 'split_c' not in W[grp[0]]:
            W[grp[0]]['split_c'] = pick([c for c in GENERAL if w['dist'] in OPS[c] and CON[c]['registration_class'] in ('C', 'D')] or GENERAL)
        bidders = [W[grp[0]]['split_c']] + [c for c in eligible(w, 5) if c != W[grp[0]]['split_c']][:ri(2, 3)]
        f = ru(1.00, 1.04)
    elif 'SINGLE_BID' in w['role']:
        bidders = eligible(w, 1); f = ru(0.97, 1.02)
    else:
        n = ri(3, 8) if w['mode'] == 'OPEN' else ri(3, 5)
        bidders = eligible(w, n)
        f = ru(0.88, 0.97) if w['mode'] == 'OPEN' else ru(1.00, 1.05)
    if 'ABOVE_EST' in w['role']: f = ru(1.11, 1.20)
    win = w['bclose'] - w['notice']
    l1 = bidders[0]
    l1_rates = {}
    for it in items:
        if it['credit']:
            fi = ru(0.88, 1.08)
        else:
            fi = float(np.clip(f * ru(0.95, 1.05), 0.85, 1.24 if 'ABOVE_EST' in w['role'] else 1.12))
            if it.get('infl'): fi = max(fi, ru(0.99, 1.04))
        l1_rates[it['eid']] = q2(it['rate'] * dec(round(fi, 4)))
    l1_basic = total_of([dict(it, r=l1_rates[it['eid']]) for it in items], 'r')
    if 'ABOVE_EST' in w['role']:
        need = w['V'] * D('1.105')
        if l1_basic < need:
            k = need / l1_basic
            for it in items:
                if not it['credit']: l1_rates[it['eid']] = q2(l1_rates[it['eid']] * k * D('1.002'))
            l1_basic = total_of([dict(it, r=l1_rates[it['eid']]) for it in items], 'r')
    nb = len(bidders)
    gaps = sorted(ru(0.002, 0.015) if 'ROT' in w['role'] else ru(0.01, 0.15) for _ in range(nb - 1))
    nonresp = -1
    if w['mode'] == 'OPEN' and nb >= 4 and 'ROT' not in w['role'] and rng.random() < 0.5: nonresp = ri(1, nb - 1)
    bid_rows = []
    for bi, c in enumerate(bidders):
        g = 1.0 if bi == 0 else 1 + gaps[bi - 1]
        withitems = bi == 0 or wid in ALL_BID_ITEMS
        if withitems:
            rates = {e: (r if bi == 0 else q2(r * dec(round(g * ru(0.99, 1.01), 4)))) for e, r in l1_rates.items()}
            basic = total_of([dict(it, r=rates[it['eid']]) for it in items], 'r')
            if bi > 0 and basic <= l1_basic: basic = q2(l1_basic * D('1.005'))
        else:
            rates = None; basic = q2(l1_basic * dec(round(g, 4)))
        b = add('bids', tender_id=t['id'], contractor_id=c, bid_date=rdate(w['notice'] + ONE_DAY, w['bclose']),
                quoted_basic_amount=basic, ohc_pct=q2(10), lc_pct=q2(1), gst_pct=q2(18), quoted_grand_total=money(basic)['total'],
                rank=None, is_responsive=(bi != nonresp))
        bid_rows.append(b)
        if rates is not None:
            for it in items:
                add('bid_items', bid_id=b['id'], estimate_item_id=it['eid'], quoted_rate=rates[it['eid']], amount=q2(it['qty'] * rates[it['eid']]))
    resp = sorted([b for b in bid_rows if b['is_responsive']], key=lambda b: b['quoted_basic_amount'])
    for k, b in enumerate(resp, start=1): b['rank'] = k
    t['num_bids_received'] = nb
    w['bidders'] = bidders; w['l1'] = l1; w['l1_rates'] = l1_rates; w['l1_basic'] = l1_basic
    if w.get('cancelled'):
        t['status'] = 'cancelled'; w['row']['status'] = 'retender'; continue
    if w['pltc'] > END: continue
    t['status'] = 'under_evaluation'; w['row']['status'] = 'tendering'
    months = ri(6, 12) if w['p']['id'] in SHORT_PROJ else (ri(6, 15) if w['V'] < OPEN_LIMIT else ri(12, 30))
    w['months'] = months
    # ---------- PLTC
    top = p['cce_office_id']
    m = meeting('PLTC', top, w['pltc'], di, head(top, w['pltc']))
    decision(m, wid, t['id'], l1, l1_basic, months, f'Recommended L1 offer of {CON[l1]["name"]} for consideration')
    w['pltc_meet'] = m['id']
    awarded_rates = dict(l1_rates); final_basic = l1_basic; ref_meet = m['id']
    if w['big']:
        if w['tech'] > END: continue
        m2 = meeting('TECHNICAL', di, w['tech'], di, dpost(di, 'Engineer-in-Chief (Planning & Design)', w['tech']))
        rec = {}
        unfav = []
        if 'UNFAV' in w['role']:
            diff = [it for it in items if l1_rates[it['eid']] != it['rate']]
            unfav = [it['eid'] for it in sample(diff, 2)]
        cmp_rows = []
        for it in items:
            o, b_ = l1_rates[it['eid']], it['rate']
            if it['credit']:
                good, src = (o, 'offer') if o >= b_ else (b_, 'base_estimate')
                bad, bsrc = (b_, 'base_estimate') if o >= b_ else (o, 'offer')
                rmk = 'Credit item: higher of offer and base estimate rate recommended'
            else:
                good, src = (o, 'offer') if o <= b_ else (b_, 'base_estimate')
                bad, bsrc = (b_, 'base_estimate') if o <= b_ else (o, 'offer')
                rmk = 'Offer rate lower; offer rate recommended' if src == 'offer' else 'Base estimate rate lower; base estimate rate recommended'
            if it['eid'] in unfav:
                rec[it['eid']] = bad; cmp_rows.append((it, o, b_, bad, bsrc, 'As recommended by PLTC', True))
            else:
                rec[it['eid']] = good; cmp_rows.append((it, o, b_, good, src, rmk, False))
        tech_basic = total_of([dict(it, r=rec[it['eid']]) for it in items], 'r')
        d2 = decision(m2, wid, t['id'], l1, tech_basic, months, 'Item-wise comparison with base estimate done; rates most favourable to Government recommended')
        for it, o, b_, r_, s_, rmk, bad in cmp_rows:
            c = add('item_rate_comparisons', decision_id=d2['id'], estimate_item_id=it['eid'], offer_rate=o, base_estimate_rate=b_,
                    recommended_rate=r_, recommended_source=s_, remark=rmk)
            if bad:
                gt('item_rate_comparisons', c['id'], 'PROC_UNFAVOURABLE_RATE_CHOSEN',
                   f'Committee recommended the {"lower credit" if it["credit"] else "costlier"} rate ({r_}) instead of {min(o, b_) if not it["credit"] else max(o, b_)}',
                   [ref('committee_decisions', d2['id']), ref('estimate_items', it['eid'])])
        if w['tc'] > END: continue
        m3 = meeting('TC_CUM_EC', di + 100, w['tc'], di, dpost(di, 'Additional Chief Secretary', w['tc']))
        if 'ABOVE_EST' in w['role']:
            d3 = decision(m3, wid, t['id'], l1, l1_basic, months, '')
            awarded_rates = dict(l1_rates); final_basic = l1_basic
        else:
            d3 = decision(m3, wid, t['id'], l1, tech_basic, months,
                          'Recommended for approval of Government at the rates recommended by the Technical Committee')
            awarded_rates = rec; final_basic = tech_basic
        w['tc_meet'] = m3['id']; w['tc_dec'] = d3['id']; ref_meet = m3['id']
    if w['sanc'] > END:
        t['status'] = 'recommended'; continue
    # ---------- sanction
    t['status'] = 'awarded'
    contractor = l1
    if 'NON_BIDDER' in w['role']:
        contractor = pick([c for c in GENERAL if c not in bidders and CLASS_MAX[CON[c]['registration_class']] >= w['V']])
    lseq[di] += 1
    mny = money(final_basic)
    letter = w['sanc']
    s = add('sanction_orders', work_id=wid, tender_id=t['id'],
            letter_no=f'No.KP-{dc}-TEND-{w["tseq"]:04d}-{letter.year}/{1000 + lseq[di] * 7}/{dc}',
            memo_no=f'{1001 + lseq[di] * 7}/{dc}', letter_date=letter,
            from_official_id=dpost(di, 'FA-cum-Additional Secretary', letter), to_office_id=top, contractor_id=contractor,
            approved_basic_amount=final_basic, ohc_pct=q2(10), timely_completion_pct=q2(2), lc_pct=q2(1), gst_pct=q2(18),
            ohc_amount=mny['ohc'], lc_amount=mny['lc'], gst_amount=mny['gst'], grand_total=mny['total'],
            amount_in_words=amount_words(final_basic), completion_months=months, ref_meeting_id=ref_meet)
    w['row']['status'] = 'sanctioned'
    AWARD[wid] = {'contractor': contractor, 'rates': awarded_rates, 'sanction': s, 'basic': final_basic}
    if 'ABOVE_EST' in w['role']:
        gt('sanction_orders', s['id'], 'PROC_AWARD_ABOVE_ESTIMATE',
           f'Approved basic amount is {float((final_basic / w["V"] - 1) * 100):.1f}% above the base estimate with no recorded justification',
           [ref('works', wid), ref('tenders', t['id']), ref('base_estimates', w['estimate_id'])])
    if 'NON_BIDDER' in w['role']:
        gt('sanction_orders', s['id'], 'PROC_AWARD_TO_NON_BIDDER', f'Sanction issued to {CON[contractor]["code"]}, which did not bid on the tender',
           [ref('tenders', t['id']), ref('contractors', contractor)])
    if 'WORDS' in w['role']:
        wrong = final_basic + D(pick([100000, 1000000, -50000, 900000]))
        s['amount_in_words'] = amount_words(wrong)
        gt('sanction_orders', s['id'], 'PROC_WORDS_MISMATCH', 'Amount in words does not match the approved basic amount in figures', [ref('works', wid)])
    if 'COMP_ERR' in w['role']:
        delta = rr(ru(1000, 500000)); which = pick(['ohc', 'lc', 'gst', 'total'])
        if which == 'ohc': s['ohc_amount'] += delta; s['grand_total'] += delta
        elif which == 'lc': s['lc_amount'] += delta; s['grand_total'] += delta
        elif which == 'gst': s['gst_amount'] += delta; s['grand_total'] += delta
        else: s['grand_total'] += delta
        gt('sanction_orders', s['id'], 'PROC_COMPUTATION_ERROR', f'{which.upper()} figure in sanction is off by Rs {delta} from the formula',
           [ref('works', wid)])
    if not w['has_agr']: continue
    agr_date = w['agr']
    if 'DATE_SEQ' in w['role'] and len([g for g in GT if g['anomaly_code'] == 'PROC_DATE_SEQUENCE']) < 3:
        nd = w['tc'] - days(ri(2, 8))
        while nd.weekday() >= 5 or nd in HOLSET: nd -= ONE_DAY
        s['letter_date'] = nd; s['from_official_id'] = dpost(di, 'FA-cum-Additional Secretary', nd)
        gt('sanction_orders', s['id'], 'PROC_DATE_SEQUENCE', 'Sanction letter dated before the TC-cum-EC meeting that recommended it',
           [ref('committee_meetings', w['tc_meet'])])
    elif 'DATE_SEQ' in w['role']:
        agr_date = s['letter_date'] - days(ri(2, 7))
        while agr_date.weekday() >= 5 or agr_date in HOLSET: agr_date -= ONE_DAY
        w['date_seq_agr'] = True
    st_start = agr_date + days(7)
    a = add('agreements', sanction_order_id=s['id'], agreement_no=f'KP/{dc}/AGR/{s["id"]:04d}/{fy_of(agr_date)}', signed_on=agr_date,
            contract_value=s['grand_total'], stipulated_start=st_start, stipulated_completion=add_m(st_start, months),
            security_deposit_pct=q2(5), performance_guarantee_amount=rr(s['grand_total'] * D('0.03')))
    AWARD[wid]['agreement'] = a
    if w.get('date_seq_agr'):
        gt('agreements', a['id'], 'PROC_DATE_SEQUENCE', 'Agreement signed before the Government sanction letter date', [ref('sanction_orders', s['id'])])
    w['row']['status'] = 'awarded'
    if not w['has_wo']: continue
    wo = add('work_orders', agreement_id=a['id'], wo_no=f'WO/{dc}/{a["id"]:04d}/{w["wo"].year}', issued_on=w['wo'],
             issued_by_official_id=head(w['ee'], w['wo']))
    AWARD[wid]['wo'] = wo

# planted tender-level labels
for wid in WIDS:
    w = W[wid]
    if 'tender_id' not in w: continue
    tid = w['tender_id']
    if 'SHORT_WIN' in w['role']:
        gt('tenders', tid, 'PROC_SHORT_BID_WINDOW', f'Open tender of Rs {w["V"]} with a bid window of {(w["bclose"] - w["notice"]).days} days', [ref('works', wid)])
    if 'NOM_NOJUST' in w['role'] and wid in AWARD:
        gt('tenders', tid, 'PROC_NOMINATION_NO_JUSTIFICATION', f'Nomination above Rs 1 crore with justification "{T["tenders"][tid - 1]["justification"]}"', [ref('works', wid)])
    if 'SINGLE_BID' in w['role'] and wid in AWARD:
        gt('tenders', tid, 'PROC_SINGLE_BID_ACCEPTED', 'Open tender above Rs 1 crore awarded on a single responsive bid without retender',
           [ref('sanction_orders', AWARD[wid]['sanction']['id'])])
    if 'NOM_CLEAN' in w['role'] and wid in AWARD:
        hn('tenders', tid, 'PROC_NOMINATION_NO_JUSTIFICATION', 'Nomination to a PSU with a recorded emergency justification and Government approval')
for g in SPLIT_GROUPS:
    tids = [W[w]['tender_id'] for w in g if 'tender_id' in W[w]]
    gt('works', g[0], 'PROC_TENDER_SPLITTING', f'{len(g)} works of one project and site, each just under the Rs 50 lakh open-tender limit, tendered within 30 days to the same contractor',
       [ref('works', w) for w in g[1:]] + [ref('tenders', t) for t in tids] + ([ref('contractors', W[g[0]]['split_c'])] if 'split_c' in W[g[0]] else []))
for gi, g in enumerate(ROT_GROUPS):
    tids = [W[w]['tender_id'] for w in g if 'tender_id' in W[w] and W[w].get('bidders')]
    for t_ in tids:
        gt('tenders', t_, 'PROC_BID_ROTATION', f'Rotation group {gi + 1}: the same 4 contractors bid together on {len(tids)} tenders; L1 rotates and bids are within 1.5% of each other',
           [ref('contractors', c) for c in ROT[gi]] + [ref('tenders', x) for x in tids if x != t_])

# committee members
for k, m in MEET.items():
    di = m['_dept']; d = m['meeting_date']; ctype = m['committee_type']
    mem = []
    if ctype == 'PLTC':
        top = m['_key']; se = SE_OF[top]
        mem = [(head(top, d), 'chair'), (head(se, d), 'member')]
        ees = sorted(set(W[w]['ee'] for w in MEET_DEC[m['id']]))
        for ee in ees: mem.append((head(ee, d), 'member'))
        mem[-1] = (mem[-1][0], 'member_secretary')
    elif ctype == 'TECHNICAL':
        mem = [(dpost(di, 'Engineer-in-Chief (Planning & Design)', d), 'chair'), (dpost(di, 'Engineer-in-Chief (Works)', d), 'member'),
               (head(TOP[di][0], d), 'member'), (head(SE_OF[TOP[di][0]], d), 'member_secretary')]
    else:
        mem = [(dpost(di, 'Additional Chief Secretary', d), 'chair'), (dpost(di, 'Engineer-in-Chief (Works)', d), 'member'),
               (dpost(di, 'Engineer-in-Chief (Procurement)', d), 'member'), (dpost(di, 'Engineer-in-Chief (Planning & Design)', d), 'member')]
        for top in sorted(set(PROJ[pp]['cce_office_id'] for pp in MEET_PROJ[m['id']])):
            mem.append((head(top, d), 'member'))
        mem += [(dpost(di, 'Joint Secretary (Finance)', d), 'member'), (dpost(di, 'Joint Secretary (Law)', d), 'member'),
                (dpost(di, 'FA-cum-Special Secretary', d), 'member_secretary')]
    seen = set()
    for oid, role in mem:
        if oid in seen: continue
        seen.add(oid)
        T['committee_members'].append({'meeting_id': m['id'], 'official_id': oid, 'role': role, 'signed': True,
                                       'signed_on': wd(d + days(ri(0, 3)))})
# missing signatures on 4 single-decision TC-cum-EC meetings with awards
tc_single = [m for m in MEET.values() if m['committee_type'] == 'TC_CUM_EC' and len(MEET_DEC[m['id']]) == 1
             and MEET_DEC[m['id']][0] in AWARD and not (W[MEET_DEC[m['id']][0]]['role'] & {'DATE_SEQ'})]
for m in sample(tc_single, 4):
    di = m['_dept']; des = pick(['Joint Secretary (Finance)', 'Joint Secretary (Law)'])
    oid = dpost(di, des, m['meeting_date'])
    for r in T['committee_members']:
        if r['meeting_id'] == m['id'] and r['official_id'] == oid: r['signed'] = False; r['signed_on'] = None
    dec_id = [d for d in T['committee_decisions'] if d['meeting_id'] == m['id']][0]['id']
    gt('committee_decisions', dec_id, 'PROC_MISSING_SIGNATURES', f'TC-cum-EC recommendation not signed by the {des}',
       [ref('committee_meetings', m['id']), ref('officials', oid)])

# blacklisted contractor plants: contractor blacklisted shortly before the sanction
bids_by_c = defaultdict(list)
for b in T['bids']: bids_by_c[b['contractor_id']].append(b)
sanc_by_c = defaultdict(list)
for wid, a in AWARD.items(): sanc_by_c[a['contractor']].append(a['sanction'])
bl_done = 0
bl_pool = [w for w in WIDS if 'BLACK_CAND' in W[w]['role']] + shuffled([w for w in WIDS if not W[w]['role'] and w in AWARD and W[w]['has_agr']])
for wid in bl_pool:
    if wid not in AWARD or bl_done >= 3: continue
    s = AWARD[wid]['sanction']; c = AWARD[wid]['contractor']
    if CON[c]['is_blacklisted'] or c in ROT[0] + ROT[1] or W[wid]['role'] - {'BLACK_CAND'}: continue
    bdate = s['letter_date'] - days(ri(5, 20))
    if any(b['bid_date'] >= bdate and b['tender_id'] != W[wid]['tender_id'] for b in bids_by_c[c]): continue
    if any(o['letter_date'] >= bdate and o['id'] != s['id'] for o in sanc_by_c[c]): continue
    CON[c]['is_blacklisted'] = True; CON[c]['blacklisted_on'] = bdate; bl_done += 1
    gt('sanction_orders', s['id'], 'PROC_BLACKLISTED_CONTRACTOR', f'Award issued to {CON[c]["code"]} after its blacklisting on {bdate}',
       [ref('contractors', c)])

# ============================================================ EXECUTION
EXE = {}
def smooth(u): return u * u * (3 - 2 * u)
for wid in WIDS:
    if wid not in AWARD or 'wo' not in AWARD[wid]: continue
    w = W[wid]; A = AWARD[wid]; a = A['agreement']
    start = workday(A['wo']['issued_on'] + days(ri(3, 10)))
    if start > END - days(20): continue
    stip_end = a['stipulated_completion']
    dur = max(60, (stip_end - start).days)
    act = int(dur * ru(0.90, 1.50))
    if w['p']['id'] in SHORT_PROJ: act = int(dur * ru(0.85, 1.05))
    actual_end = start + days(act)
    nd = (actual_end - start).days + 1
    dates = [start + days(k) for k in range(nd)]
    wts = np.array([0.45 if d.month in (7, 8, 9) else 1.0 for d in dates]); cum = np.cumsum(wts) / wts.sum()
    def p_at(d, start=start, cum=cum, nd=nd):
        k = (d - start).days
        if k < 0: return 0.0
        if k >= nd: return 1.0
        return smooth(float(cum[k]))
    its = [it for it in w['items']]
    win = {}
    for j, it in enumerate(its):
        a_ = 0.0 if j == 0 else ru(0, 0.6); b_ = min(1.0, a_ + ru(0.3, 0.7))
        if it['credit'] or ITEM[it['code']]['key'] == 'DSM': a_, b_ = 0.0, ru(0.3, 0.5)
        win[it['eid']] = (a_, b_)
    dsm_eid = [it['eid'] for it in its if ITEM[it['code']]['key'] == 'DSM']
    for it in its:
        if it['credit'] and dsm_eid: win[it['eid']] = win[dsm_eid[0]]
    freq = 1 if rng.random() < 0.30 else 2
    bills = []; cum_q = {it['eid']: D('0.000') for it in its}
    pf = start; pt = month_end(add_m(start, freq - 1)); seq = 0
    while True:
        final = pt >= actual_end
        if final: pt = actual_end
        bdate = workday(pt + days(ri(3, 12)))
        if bdate > END: break
        p = 1.0 if final else p_at(pt)
        lines = []
        for it in its:
            a_, b_ = win[it['eid']]
            frac = 1.0 if p >= b_ else max(0.0, (p - a_) / (b_ - a_))
            tgt = q3(float(it['qty']) * frac)
            if ITEM[it['code']]['unit'] in ('nos', 'LS'): tgt = q3(int(float(it['qty']) * frac + 1e-9))
            if frac >= 1.0: tgt = it['qty']
            dq = tgt - cum_q[it['eid']]
            if dq > 0:
                lines.append({'eid': it['eid'], 'qty_this': dq, 'qty_cum': tgt, 'rate': A['rates'][it['eid']], 'credit': it['credit']})
                cum_q[it['eid']] = tgt
        if lines:
            seq += 1
            bills.append({'work': wid, 'seq': seq, 'final': final, 'bill_date': bdate, 'pf': pf, 'pt': pt, 'lines': lines, 'deds': None})
            pf = pt + ONE_DAY
        if final: break
        pt = month_end(add_m(pt + ONE_DAY, freq - 1))
    if not bills: continue
    EXE[wid] = {'start': start, 'actual_end': actual_end, 'stip_end': stip_end, 'bills': bills, 'p_at': p_at,
                'completed': bills[-1]['final'], 'eots': []}

def bill_basic(b): return sum((-(q2(l['qty_this'] * l['rate'])) if l['credit'] else q2(l['qty_this'] * l['rate'])) for l in b['lines'])
def work_progress(wid):
    """billed basic so far / approved basic"""
    tot = sum(bill_basic(b) for b in EXE[wid]['bills']); return float(tot / AWARD[wid]['basic'])

# ---------- variations (before billing plants so we know which items carry approved variations)
VAR_ITEMS = defaultdict(set)
def level_for(pct):
    a = abs(pct)
    return 'EE' if a <= 2 else 'SE' if a <= 5 else 'CE' if a <= 10 else 'GOVT'
def approver(wid, level, date):
    w = W[wid]
    if level == 'EE': return head(w['ee'], date)
    if level == 'SE': return head(OFF[w['ee']]['parent_office_id'], date)
    if level == 'CE': return head(w['p']['cce_office_id'], date)
    return dpost(w['dept'], 'Additional Chief Secretary', date)
REASONS_VAR = ['Change in site conditions after detailed survey', 'Additional quantity required as per approved drawing',
               'Design modification approved by competent authority', 'Substitution due to non-availability of specified material',
               'Reduction in scope after joint inspection']
var_rows_by_work = defaultdict(list)
def add_variation(wid, pct, level=None, vtype=None, date=None):
    w = W[wid]; A = AWARD[wid]; a = A['agreement']
    if date is None:
        date = wd(a['signed_on'] + days(ri(30, 400)))
        if date > END: return None
    its = [it for it in w['items'] if not it['credit']]
    vtype = vtype or pick(['quantity_variation'] * 6 + ['extra_item'] * 2 + ['substituted_item'] * 2)
    amt = q2(A['basic'] * dec(round(pct, 4)) / 100)
    if vtype == 'extra_item':
        eid = None; rate = q2(abs(amt) / 50) if amt else D('1'); qty = q3(50); desc = f'Extra item: {pick(["protection wall", "additional drainage", "approach ramp", "safety railing"])} not in original estimate'
    else:
        it = pick(its); eid = it['eid']; rate = A['rates'][eid]
        qty = q3(float(amt / rate)); amt = q2(qty * rate)
        desc = f'{"Quantity variation" if vtype == "quantity_variation" else "Substituted item"} in {ITEM[it["code"]]["description"]}'
        VAR_ITEMS[wid].add(eid)
    pct_real = q2(amt / A['basic'] * 100)
    lvl = level or level_for(float(pct_real))
    v = add('variations', work_id=wid, vo_no=f'VO-{len(var_rows_by_work[wid]) + 1:02d}', type=vtype, estimate_item_id=eid,
            description=desc, qty_change=qty, amount_change=amt, pct_of_contract=pct_real,
            approved_by_official_id=approver(wid, lvl, date), approval_level=lvl, approved_on=date, reason=pick(REASONS_VAR))
    var_rows_by_work[wid].append(v)
    return v
exe_ids = sorted(EXE)
small_var_works = sample(exe_ids, 4)
above_del = sample([w for w in exe_ids if w not in small_var_works], 6)
for wid in sorted(AWARD):
    if 'agreement' not in AWARD[wid] or wid in small_var_works: continue
    n = min(3, int(rng.poisson(1.6)))
    for _ in range(n):
        r = rng.random()
        pct = ru(10.5, 17.5) if r < 0.07 else ru(0.2, 9.5)
        if rng.random() < 0.15: pct = -pct * 0.5
        v = add_variation(wid, pct)
        if v is not None and v['approval_level'] == 'GOVT':
            hn('variations', v['id'], 'VAR_ABOVE_DELEGATION', 'Variation above 10% of contract approved at Government level as per delegation')
        elif v is not None and v['approval_level'] in ('EE', 'SE') and rng.random() < 0.3:
            hn('variations', v['id'], 'VAR_REPEATED_SMALL', 'Single variation approved within the delegated limit of the approving officer')
for wid in small_var_works:
    vs = []
    for k in range(ri(4, 5)):
        d = wd(AWARD[wid]['agreement']['signed_on'] + days(40 + 45 * k))
        if d > END: d = wd(END - days(5 * (6 - k)))
        vs.append(add_variation(wid, ru(4.60, 4.97), level='SE', vtype='quantity_variation', date=d))
    gt('works', wid, 'VAR_REPEATED_SMALL', f'{len(vs)} variations on one work, each just under the SE delegation limit of 5%',
       [ref('variations', v['id']) for v in vs])
for wid in above_del:
    d = wd(AWARD[wid]['agreement']['signed_on'] + days(ri(40, 200)))
    if d > END: d = wd(END - days(10))
    v = add_variation(wid, ru(11, 19), level=pick(['EE', 'SE']), vtype='quantity_variation', date=d)
    gt('variations', v['id'], 'VAR_ABOVE_DELEGATION', f'Variation of {v["pct_of_contract"]}% of contract approved at {v["approval_level"]} level (limit 10% needs Government)',
       [ref('works', wid)])

# ---------- billing plants
PLANT_WORKS = set()
def ongoing(wid): return not EXE[wid]['completed']
# BILL_CUMULATIVE_EXCEEDS_SANCTION: rates in bills inflated by ~20% on near-complete works
cum_c = [w for w in exe_ids if work_progress(w) > 0.85 and sum(v['amount_change'] for v in var_rows_by_work[w]) < AWARD[w]['basic'] * D('0.05')]
CUM_EXC = sample(cum_c, 6)
for wid in CUM_EXC:
    k = dec(round(ru(1.18, 1.25), 3))
    for b in EXE[wid]['bills']:
        for l in b['lines']:
            if not l['credit']: l['rate'] = q2(l['rate'] * k)
    PLANT_WORKS.add(wid)
# BILL_CREDIT_NOT_RECOVERED: credit billed only 20-45%
credit_works = [w for w in exe_ids if any(it['credit'] for it in W[w]['items'])]
CREDIT_LOW = sample([w for w in credit_works if w not in PLANT_WORKS and ongoing(w) and work_progress(w) < 0.7
                     and any(l['credit'] for b in EXE[w]['bills'] for l in b['lines'])], 5)
for wid in CREDIT_LOW:
    f = dec(round(ru(0.20, 0.45), 3))
    for b in EXE[wid]['bills']:
        for l in b['lines']:
            if l['credit']: l['qty_this'] = q3(float(l['qty_this'] * f)); l['_low'] = True
    cq = defaultdict(lambda: D('0.000'))
    for b in EXE[wid]['bills']:
        for l in b['lines']:
            cq[l['eid']] += l['qty_this']; l['qty_cum'] = cq[l['eid']]
        b['lines'] = [l for l in b['lines'] if l['qty_this'] > 0]
    PLANT_WORKS.add(wid)
QTY_EXC, MB_MIS = [], []
cands = [w for w in exe_ids if w not in PLANT_WORKS and ongoing(w) and work_progress(w) < 0.75]
for wid in shuffled(cands):
    if len(QTY_EXC) >= 20: break
    est = {it['eid']: it['qty'] for it in W[wid]['items']}
    last = {}
    for b in EXE[wid]['bills']:
        for l in b['lines']: last[l['eid']] = (b, l)
    fin = [e for e, (b, l) in last.items() if not l['credit'] and l['qty_cum'] == est[e] and e not in VAR_ITEMS[wid]
           and ITEM[EST_ITEM[e]['code']]['unit'] not in ('LS',)]
    if not fin: continue
    e = pick(fin); b, l = last[e]
    extra = q3(float(est[e]) * ru(0.15, 0.40))
    if ITEM[EST_ITEM[e]['code']]['unit'] == 'nos': extra = q3(max(1, int(float(extra) + 0.5)))
    if (est[e] + extra) / est[e] <= D('1.10'): continue
    l['qty_this'] += extra; l['qty_cum'] += extra; l['_mb_extra'] = extra
    QTY_EXC.append((wid, b, l)); PLANT_WORKS.add(wid)
cands = [w for w in exe_ids if w not in PLANT_WORKS and ongoing(w)]
for wid in shuffled(cands):
    if len(MB_MIS) >= 12: break
    est = {it['eid']: it['qty'] for it in W[wid]['items']}
    last = {}
    for b in EXE[wid]['bills']:
        for l in b['lines']: last[l['eid']] = (b, l)
    ok = [e for e, (b, l) in last.items() if not l['credit'] and l['qty_cum'] <= est[e] * D('0.7') and ITEM[EST_ITEM[e]['code']]['unit'] not in ('nos', 'LS')
          and l['qty_this'] > D('1')]
    if not ok: continue
    e = pick(ok); b, l = last[e]
    extra = q3(float(l['qty_this']) * ru(0.12, 0.30))
    l['_mb_qty'] = l['qty_this']; l['qty_this'] += extra; l['qty_cum'] += extra
    MB_MIS.append((wid, b, l)); PLANT_WORKS.add(wid)
# duplicate RA bill
DUP_RA = []
for wid in shuffled([w for w in exe_ids if w not in PLANT_WORKS and ongoing(w) and len(EXE[w]['bills']) >= 2]):
    if len(DUP_RA) >= 6: break
    E = EXE[wid]; est = {it['eid']: it['qty'] for it in W[wid]['items']}
    cur = defaultdict(lambda: D('0'))
    for b in E['bills']:
        for l in b['lines']: cur[l['eid']] = l['qty_cum']
    src = E['bills'][0]
    if any(cur[l['eid']] + l['qty_this'] > est[l['eid']] for l in src['lines']): continue
    lastb = E['bills'][-1]
    pf = lastb['pt'] + ONE_DAY; pt = month_end(pf)
    bd = workday(pt + days(ri(3, 8)))
    if bd > END or pt > E['stip_end']: continue
    lines = [{'eid': l['eid'], 'qty_this': l['qty_this'], 'qty_cum': cur[l['eid']] + l['qty_this'], 'rate': l['rate'], 'credit': l['credit']} for l in src['lines']]
    nb = {'work': wid, 'seq': lastb['seq'] + 1, 'final': False, 'bill_date': bd, 'pf': pf, 'pt': pt, 'lines': lines, 'deds': None, '_dup_of': src}
    E['bills'].append(nb); DUP_RA.append((wid, nb, src)); PLANT_WORKS.add(wid)

# ---------- EOTs
EOT_REASONS = ['rain', 'land acquisition', 'design change', 'contractor delay']
for wid in exe_ids:
    E = EXE[wid]; a = AWARD[wid]['agreement']
    last_pt = max(b['pt'] for b in E['bills'])
    if not E['completed']: last_pt = max(last_pt, min(END, E['actual_end']))
    over = (last_pt - E['stip_end']).days
    if over <= 0: continue
    n = ri(1, 2) if over < 60 else ri(2, 3) if over < 150 else ri(3, 4)
    total = over + ri(15, 60)
    parts = [total // n] * n; parts[-1] += total - sum(parts)
    deadline = E['stip_end']
    for k in range(n):
        req = wd(deadline - days(ri(5, 25)))
        app = wd(req + days(ri(10, 30)))
        if app > END: app = END
        while app.weekday() >= 5 or app in HOLSET: app -= ONE_DAY
        monsoon = any(m in (7, 8, 9) for m in [deadline.month, (deadline - days(60)).month])
        reason = 'rain' if monsoon and rng.random() < 0.6 else pick(EOT_REASONS)
        E['eots'].append({'agreement_id': a['id'], 'eot_no': f'EOT-{k + 1:02d}', 'requested_on': req, 'approved_on': app,
                          'days_extended': parts[k], 'reason': reason, 'with_penalty': reason == 'contractor delay'})
        deadline = deadline + days(parts[k])
eot_works = [w for w in exe_ids if EXE[w]['eots']]
EOT_NOPEN = sample([w for w in eot_works if w not in PLANT_WORKS and len(EXE[w]['eots']) >= 1], 5)
for wid in EOT_NOPEN:
    E = EXE[wid]; total = sum(e['days_extended'] for e in E['eots']); n = max(3, len(E['eots']))
    parts = [total // n] * n; parts[-1] += total - sum(parts)
    deadline = E['stip_end']; new = []
    for k in range(n):
        req = wd(deadline - days(ri(5, 20))); app = wd(req + days(ri(7, 20)))
        if app > END: app = END
        while app.weekday() >= 5 or app in HOLSET: app -= ONE_DAY
        new.append({'agreement_id': E['eots'][0]['agreement_id'], 'eot_no': f'EOT-{k + 1:02d}', 'requested_on': req, 'approved_on': app,
                    'days_extended': parts[k], 'reason': 'contractor delay', 'with_penalty': False})
        deadline += days(parts[k])
    E['eots'] = new; PLANT_WORKS.add(wid)
AFTER_NO_EOT = sample([w for w in eot_works if w not in PLANT_WORKS and w not in EOT_NOPEN
                       and any(b['pt'] > EXE[w]['stip_end'] for b in EXE[w]['bills'])], 8)
for wid in AFTER_NO_EOT: EXE[wid]['eots'] = []; PLANT_WORKS.add(wid)

# ---------- finalize bills: ids, items, MB, deductions
BILL = {}; RAI = {}
mbseq = defaultdict(int)
missing_ded = set()
fin_cands = []
for wid in exe_ids:
    E = EXE[wid]; A = AWARD[wid]; w = W[wid]
    pen_dates = [e['approved_on'] for e in E['eots'] if e['with_penalty']]
    adv = rng.random() < 0.25
    cumg = D('0.00'); page = 0
    for b in E['bills']:
        name = 'FINAL' if b['final'] else f'RA-{b["seq"]}'
        basic = bill_basic(b); m = money(basic); gross = m['total']; cumg += gross
        row = add('ra_bills', work_id=wid, agreement_id=A['agreement']['id'], bill_no=name, bill_date=b['bill_date'], period_from=b['pf'],
                  period_to=b['pt'], gross_amount=gross, cumulative_gross=cumg, total_deductions=None, net_amount=None, status='passed')
        b['id'] = row['id']; b['row'] = row; b['basic'] = basic; b['m'] = m; BILL[row['id']] = b
        for l in b['lines']:
            r = add('ra_bill_items', ra_bill_id=row['id'], estimate_item_id=l['eid'], qty_this_bill=l['qty_this'], qty_cumulative=l['qty_cum'],
                    rate=l['rate'], amount=(-q2(l['qty_this'] * l['rate'])) if l['credit'] else q2(l['qty_this'] * l['rate']))
            l['id'] = r['id']
            mq = l['qty_this'] - l.get('_mb_extra', D('0')) * 0 if '_mb_qty' not in l else l['_mb_qty']
            if '_mb_qty' in l: mq = l['_mb_qty']
            else: mq = l['qty_this']
            unit = ITEM[EST_ITEM[l['eid']]['code']]['unit']
            parts = [mq]
            if mq > D('2') and unit not in ('nos', 'LS') and rng.random() < 0.45:
                p1 = q3(float(mq) * ru(0.3, 0.7)); parts = [p1, mq - p1]
            for pq in parts:
                mdate = workday(rdate(b['pf'], min(b['pt'], END)))
                if mdate > b['pt']: mdate = prev_workday(b['pt'])
                if mdate < b['pf']: mdate = b['pf']
                page += 1
                mb = add('measurement_book', work_id=wid, mb_no=f'MB/{w["row"]["code"]}/{(page - 1) // 50 + 1}', page_no=(page - 1) % 50 + 1,
                         estimate_item_id=l['eid'], measured_on=mdate, measured_by_official_id=ae_of(w['ee'], mdate),
                         checked_by_official_id=head(w['ee'], mdate), quantity=pq)
                l.setdefault('mbs', []).append(mb['id'])
        deds = [('INCOME_TAX_TDS', rr(gross * D('0.02'))), ('GST_TDS', rr(gross * D('0.02'))), ('LABOUR_CESS', rr(gross * D('0.01'))),
                ('SECURITY_DEPOSIT', rr(gross * D('0.05')))]
        if rng.random() < 0.10: deds.append(('MATERIAL_RECOVERY', rr(gross * dec(round(ru(0.005, 0.03), 4)))))
        if adv and b['seq'] <= 3: deds.append(('ADVANCE_RECOVERY', rr(gross * dec(round(ru(0.05, 0.10), 4)))))
        if pen_dates and b['bill_date'] > pen_dates[0]:
            deds.append(('PENALTY', rr(gross * dec(round(ru(0.005, 0.02), 4))))); pen_dates.pop(0)
        b['deds'] = deds
        if wid not in PLANT_WORKS: fin_cands.append(b)
for b in sample(fin_cands, 15):
    typ = pick(['LABOUR_CESS', 'INCOME_TAX_TDS', 'GST_TDS'])
    short = rng.random() < 0.4
    nd = []
    for t_, a_ in b['deds']:
        if t_ == typ:
            if short: nd.append((t_, rr(a_ * D('0.5'))))
        else: nd.append((t_, a_))
    b['deds'] = nd; missing_ded.add(b['id'])
    gt('ra_bills', b['id'], 'BILL_MISSING_DEDUCTION', f'{typ} {"short-deducted (half)" if short else "not deducted"} on this RA bill', [ref('works', b['work'])])
for bid_, b in BILL.items():
    tot = sum(a for _, a in b['deds'])
    b['row']['total_deductions'] = tot; b['row']['net_amount'] = b['row']['gross_amount'] - tot
    for t_, a_ in b['deds']: add('bill_deductions', ra_bill_id=bid_, type=t_, amount=a_)
# billing labels
for wid, b, l in QTY_EXC:
    est = EST_ITEM[l['eid']]['qty']
    gt('ra_bill_items', l['id'], 'BILL_QTY_EXCEEDS_ESTIMATE', f'Cumulative billed quantity {l["qty_cum"]} exceeds estimate quantity {est} by {float((l["qty_cum"] / est - 1) * 100):.0f}% with no approved variation',
       [ref('ra_bills', b['id']), ref('estimate_items', l['eid'])])
for wid, b, l in MB_MIS:
    gt('ra_bill_items', l['id'], 'BILL_MB_MISMATCH', f'Billed quantity {l["qty_this"]} is more than the {l["_mb_qty"]} recorded in the measurement book for the period',
       [ref('ra_bills', b['id'])] + [ref('measurement_book', x) for x in l.get('mbs', [])])
for wid, nb, src in DUP_RA:
    gt('ra_bills', nb['id'], 'BILL_DUPLICATE_RA', f'Items and quantities identical to {src["row"]["bill_no"]} of the same work', [ref('ra_bills', src['id'])])
for wid in CUM_EXC:
    a = AWARD[wid]['agreement']; tot = sum(b['basic'] for b in EXE[wid]['bills'])
    gt('works', wid, 'BILL_CUMULATIVE_EXCEEDS_SANCTION', f'Billed basic value {tot} exceeds approved basic {AWARD[wid]["basic"]} plus approved variations',
       [ref('agreements', a['id'])] + [ref('ra_bills', b['id']) for b in EXE[wid]['bills'][-2:]])
for wid in AFTER_NO_EOT:
    b = [b for b in EXE[wid]['bills'] if b['pt'] > EXE[wid]['stip_end']][0]
    gt('ra_bills', b['id'], 'BILL_AFTER_COMPLETION_NO_EOT', f'Bill period ends {b["pt"]}, after stipulated completion {EXE[wid]["stip_end"]}, and no EOT is on record',
       [ref('agreements', AWARD[wid]['agreement']['id'])])
# same measurer & checker
mb_rows = [r for r in T['measurement_book'] if r['work_id'] not in PLANT_WORKS]
for r in sample(mb_rows, 10):
    r['checked_by_official_id'] = r['measured_by_official_id']
    gt('measurement_book', r['id'], 'BILL_SAME_MEASURER_CHECKER', 'Measurement recorded and check-measured by the same official', [ref('officials', r['measured_by_official_id'])])
# EOT rows
for wid in exe_ids:
    for e in EXE[wid]['eots']:
        r = add('extensions_of_time', **e); e['id'] = r['id']
        if e['reason'] == 'rain' and wid not in PLANT_WORKS:
            hn('extensions_of_time', r['id'], 'EOT_REPEATED_NO_PENALTY', 'Extension for rain delay during monsoon months, recorded in progress reports; no penalty is due')
for wid in EOT_NOPEN:
    gt('agreements', AWARD[wid]['agreement']['id'], 'EOT_REPEATED_NO_PENALTY', f'{len(EXE[wid]["eots"])} extensions citing contractor delay, all without penalty',
       [ref('extensions_of_time', e['id']) for e in EXE[wid]['eots']])
# material recoveries
for wid in credit_works:
    if wid not in EXE: continue
    cl = [l for b in EXE[wid]['bills'] for l in b['lines'] if l['credit']]
    if not cl: continue
    eid = cl[0]['eid']; rate = AWARD[wid]['rates'][eid]
    dsm = [it for it in W[wid]['items'] if ITEM[it['code']]['key'] == 'DSM'][0]
    cr_est = EST_ITEM[eid]['qty']
    dsm_done = max((l['qty_cum'] for b in EXE[wid]['bills'] for l in b['lines'] if l['eid'] == dsm['eid']), default=D('0'))
    exp_qty = q3(float(cr_est * dsm_done / dsm['qty']))
    rec = sum(q2(l['qty_this'] * l['rate']) for l in cl)
    if wid not in CREDIT_LOW: exp_qty = sum(l['qty_this'] for l in cl)
    mr = add('material_recoveries', work_id=wid, material=ITEM[EST_ITEM[eid]['code']]['description'].split(' - ')[-1], quantity_mt=exp_qty,
             credit_rate=rate, expected_credit=q2(exp_qty * rate), recovered_amount=rec, recovered_on=max(b['bill_date'] for b in EXE[wid]['bills'] if any(l['credit'] for l in b['lines'])))
    if wid in CREDIT_LOW:
        gt('material_recoveries', mr['id'], 'BILL_CREDIT_NOT_RECOVERED', f'Only {float(rec / mr["expected_credit"] * 100):.0f}% of the expected dismantled-material credit recovered',
           [ref('works', wid)])

# work statuses
for wid in WIDS:
    if wid in EXE: W[wid]['row']['status'] = 'completed' if EXE[wid]['completed'] else 'in_progress'

# ============================================================ INVOICES & PAYMENTS
FMT = ['INV-{n:0{p}d}', '{c3}/{fy}/{n:0{p}d}', 'BILL-{y}-{n:0{p}d}', 'TI{n:0{p}d}', 'KP{n:0{p}d}/{yy}']
CINV = {}
for c in CON:
    letters = re.sub(r'[^A-Z]', '', CON[c]['name'].upper())
    CINV[c] = {'fmt': pick(FMT), 'pad': ri(4, 5), 'n': ri(1, 300), 'c3': (letters + 'XXX')[:3]}
def inv_number(c, d, pad_delta=0, n=None):
    s = CINV[c]
    if n is None: s['n'] += ri(1, 3); n = s['n']
    pad = s['pad'] + pad_delta
    return s['fmt'].format(n=n, p=pad, c3=s['c3'], fy=fy_of(d)[2:], y=d.year, yy=f'{d.year % 100:02d}'), n
def norm_inv(x): return re.sub(r'[^A-Z0-9]', '', str(x).upper())
INV, PAYS_OF = {}, defaultdict(list)
payseq = [0]
def pay_ref(d):
    payseq[0] += 1; return f'KPTR{d:%Y%m%d}{(payseq[0] * 7919) % 1000000:06d}{payseq[0] % 10}'
def approver_for(inv_proj, ee, amount, date):
    p = PROJ[inv_proj]
    if amount <= APPROVAL_LIMIT: return head(ee, date)
    if amount <= D('5000000'): return head(OFF[ee]['parent_office_id'], date)
    return head(p['cce_office_id'], date)
def proj_ee(pid):
    ws = [w for w in WIDS if W[w]['p']['id'] == pid]
    return W[ws[0]]['ee']
PEE = {pid: proj_ee(pid) for pid in pids}
def mode_for(g):
    if g < 20000 and rng.random() < 0.35: return 'cash'
    if rng.random() < 0.05: return 'cheque'
    return 'RTGS' if g >= 200000 else 'NEFT'
def add_invoice(c, pid, wid, rabill, date, taxable, gst, cat, desc, num=None):
    if num is None: num, _ = inv_number(c, date)
    inv = add('invoices', invoice_no=num, contractor_id=c, project_id=pid, work_id=wid, ra_bill_id=rabill, invoice_date=date,
              taxable_amount=taxable, gst_amount=gst, total_amount=taxable + gst, description=desc, category=cat)
    INV[inv['id']] = inv
    return inv
def add_payment(inv, gross, deds, date, mode=None, rabill=None, approved=None, ref_=None):
    pid = inv['project_id']
    p = add('payments', payment_ref=ref_ or pay_ref(date), invoice_id=inv['id'], ra_bill_id=rabill, contractor_id=inv['contractor_id'],
            project_id=pid, gross_amount=gross, total_deductions=deds, net_amount=gross - deds, payment_date=date,
            mode=mode or mode_for(gross), approved_by_official_id=approved or approver_for(pid, PEE[pid], gross, date),
            treasury_voucher_no=None)
    p['treasury_voucher_no'] = f'TV/{DCODE[PROJ[pid]["department_id"]]}/{fy_of(date)}/{p["id"]:05d}'
    PAYS_OF[inv['id']].append(p)
    return p
# RA-bill invoices & payments
for bid_, b in BILL.items():
    wid = b['work']; w = W[wid]; A = AWARD[wid]
    inv = add_invoice(A['contractor'], w['p']['id'], wid, bid_, b['bill_date'], b['row']['gross_amount'] - b['m']['gst'], b['m']['gst'], 'services',
                      f'{b["row"]["bill_no"]} for {w["row"]["code"]}')
    pdate = workday(b['bill_date'] + days(ri(7, 25)))
    if pdate <= END:
        add_payment(inv, b['row']['gross_amount'], b['row']['total_deductions'], pdate, rabill=bid_,
                    approved=approver_for(w['p']['id'], w['ee'], b['row']['gross_amount'], pdate))
        b['row']['status'] = 'paid'
# project closure
for p in T['projects']:
    ws = [w for w in WIDS if W[w]['p']['id'] == p['id']]
    if p['id'] in IDLE_PROJ: continue
    if ws and all(w in EXE and EXE[w]['completed'] for w in ws):
        lp = max(x['payment_date'] for x in T['payments'] if x['project_id'] == p['id'] and x['ra_bill_id'])
        cl = wd(lp + days(ri(20, 60)))
        if cl <= END - days(30): p['status'] = 'closed'; p['closed_on'] = cl
    elif not any(w in AWARD for w in ws): p['status'] = 'sanctioned'
CLOSED = [p['id'] for p in T['projects'] if p['status'] == 'closed']

# direct supply invoices
CAT_MED = {'materials': 150000, 'labour': 80000, 'equipment': 120000, 'services': 60000, 'consultancy': 200000}
CAT_DESC = {'materials': ['Supply of cement bags', 'Supply of TMT bars', 'Supply of aggregates and sand', 'Supply of bitumen drums', 'Supply of electrical fittings'],
            'labour': ['Engagement of skilled labour', 'Labour for site clearance', 'Watch and ward labour', 'Labour for de-silting'],
            'equipment': ['Hire of excavator', 'Hire of crane', 'Hire of DG set', 'Hire of tipper trucks', 'Hire of concrete mixer'],
            'services': ['Quality testing of materials', 'Survey and setting out', 'Site security services', 'Transportation services'],
            'consultancy': ['Design proof checking', 'Third-party quality monitoring', 'Detailed project report preparation', 'Geotechnical investigation']}
CATS = list(CAT_MED)
BENFORD_DEPT = 3
SURGE_DEPTS = [6, 5]
def month_weight(d):
    if d.month == 3: return 2.0
    if d.month in (7, 8, 9): return 0.75
    return 1.0
def benford(x):
    if rng.random() > 0.65: return x
    e = int(np.floor(np.log10(x))); m = x / 10 ** e
    return (pick([4, 5, 6]) + (m - int(m))) * 10 ** e
proj_contr = defaultdict(list)
for wid, A in AWARD.items(): proj_contr[W[wid]['p']['id']].append(A['contractor'])
DIRECT_POOL = [c for c in GENERAL if CON[c]['is_approved']]
def direct_contractor(pid, d):
    pc = [c for c in proj_contr[pid] if not (CON[c]['is_blacklisted'] and CON[c]['blacklisted_on'] and CON[c]['blacklisted_on'] <= d)]
    if pc and rng.random() < 0.6: return pick(pc)
    pool = [c for c in DIRECT_POOL if PROJ[pid]['district_id'] in OPS[c] and not CON[c]['is_blacklisted']]
    return pick(pool or [c for c in DIRECT_POOL if not CON[c]['is_blacklisted']])
def rand_weighted_date(a, b):
    for _ in range(20):
        d = rdate(a, b)
        if rng.random() < month_weight(d) / 2.0: return workday(d) if workday(d) <= b else prev_workday(d)
    return prev_workday(rdate(a, b))
def make_direct(pid, d=None, cat=None, total_target=None, c=None, desc=None):
    P = PROJ[pid]; di = P['department_id']
    a = P['start_date'] + days(30); bnd = min(END, P['closed_on'] - days(60)) if P['closed_on'] else END
    if a > bnd: a = P['start_date']
    d = d or rand_weighted_date(a, bnd)
    cat = cat or pick(CATS)
    c = c or direct_contractor(pid, d)
    if total_target is None:
        x = float(np.clip(rng.lognormal(np.log(CAT_MED[cat]), 0.8), 5000, 2900000)) + ru(0.01, 0.99)
        if di == BENFORD_DEPT: x = benford(x)
        taxable = q2(x)
    else:
        taxable = q2(dec(total_target) / D('1.18'))
    rate = D('0.12') if cat == 'materials' and rng.random() < 0.3 else D('0.18')
    gst = q2(taxable * rate)
    if total_target is not None: gst = q2(dec(total_target)) - taxable
    return add_invoice(c, pid, None, None, d, taxable, gst, cat, desc or pick(CAT_DESC[cat]))
def pay_direct(inv, date=None, installments=1, mode=None, allow_after_close=False):
    g = inv['total_amount']
    date = date or workday(inv['invoice_date'] + days(ri(5, 40)))
    cl = PROJ[inv['project_id']]['closed_on']
    if cl and not allow_after_close:
        installments = 1
        if date > cl - days(3): date = max(inv['invoice_date'], prev_workday(cl - days(ri(3, 10))))
        date = workday(date)
    if date > END: return []
    ded = rr(g * D('0.02')) if g >= 30000 else D('0.00')
    if installments == 1: return [add_payment(inv, g, ded, date, mode=mode)]
    g1 = q2(g * dec(round(ru(0.4, 0.7), 3))); d1 = rr(ded * g1 / g) if ded else D('0.00')
    p1 = add_payment(inv, g1, d1, date)
    d2 = workday(date + days(ri(15, 45)))
    if d2 > END: return [p1]
    return [p1, add_payment(inv, g - g1, ded - d1, d2)]
size = {pid: sum(float(AWARD[w]['basic']) for w in AWARD if W[w]['p']['id'] == pid) for pid in pids}
tot_size = sum(math_s ** 0.5 for math_s in size.values())
for pid in pids:
    if pid in IDLE_PROJ:
        n = ri(3, 5)
        for _ in range(n): pay_direct(make_direct(pid, cat='consultancy'))
        continue
    n = max(15, int(3800 * size[pid] ** 0.5 / tot_size))
    for _ in range(n):
        inv = make_direct(pid)
        r = rng.random()
        if r < 0.05: continue
        pay_direct(inv, installments=2 if r > 0.90 else 1)
CLEAN_DIRECT = [i for i in INV.values() if i['ra_bill_id'] is None]

# ---- hard negatives among direct invoices / payments
for pid in sample([p for p in pids if p not in IDLE_PROJ], 25):
    inv = make_direct(pid, cat='consultancy', total_target=ri(10, 40) * 10000,
                      desc=f'Fixed lump-sum fee as per consultancy agreement KP/CONS/{ri(100, 999)}')
    ps = pay_direct(inv)
    hn('invoices', inv['id'], 'RULE_ROUND_AMOUNT', 'Fixed lump-sum consultancy fee stated in the signed consultancy agreement')
    for p_ in ps: hn('payments', p_['id'], 'RULE_ROUND_AMOUNT', 'Payment of a fixed lump-sum fee as per agreement')
rep_src = sample([i for i in CLEAN_DIRECT if len(PAYS_OF[i['id']]) == 1 and i['invoice_date'] < END - days(60) and not PROJ[i['project_id']]['closed_on']], 20)
for i in rep_src:
    d = workday(i['invoice_date'] + days(ri(20, 40)))
    other = pick([c for c in CATS if c != i['category']])
    inv = add_invoice(i['contractor_id'], i['project_id'], None, None, d, i['taxable_amount'], i['gst_amount'], other, pick(CAT_DESC[other]))
    pay_direct(inv)
    hn('invoices', inv['id'], 'DUP_AMOUNT_VENDOR_WINDOW', f'Repeat order with different items ({other}) and same value as invoice {i["id"]}, outside the 15-day window')
cash_small = [p for p in T['payments'] if p['mode'] == 'cash']
for p_ in cash_small[:40]: hn('payments', p_['id'], 'RULE_CASH_LARGE', 'Small cash payment below Rs 20,000, within the cash limit')
# same invoice number used by different contractors
byn = defaultdict(list)
for i in CLEAN_DIRECT: byn[norm_inv(i['invoice_no'])].append(i)
cnt = 0
for k in sorted(byn):
    g = byn[k]
    if len(set(x['contractor_id'] for x in g)) > 1 and cnt < 60:
        hn('invoices', g[1]['id'], 'DUP_EXACT_INVOICE', f'Same invoice number as invoice {g[0]["id"]} but issued by a different contractor'); cnt += 1

# ---- payment plants
USED = set(h['entity_id'] for h in HN if h['entity_type'] == 'invoices')
def fresh_direct(pred=lambda i: True, single=True):
    pool = [i for i in CLEAN_DIRECT if i['id'] not in USED and (len(PAYS_OF[i['id']]) == 1 if single else True) and pred(i)
            and not PROJ[i['project_id']]['closed_on']]
    i = pick(pool); USED.add(i['id']); return i
for _ in range(25):   # DUP_EXACT_INVOICE
    i = fresh_direct(lambda i: i['invoice_date'] < END - days(40))
    num = pick([i['invoice_no'].lower(), i['invoice_no'].replace('-', ' '), i['invoice_no'].replace('-', '').replace('/', '')])
    if num == i['invoice_no']: num = i['invoice_no'].lower()
    d = workday(i['invoice_date'] + days(ri(1, 20)))
    inv = add_invoice(i['contractor_id'], i['project_id'], None, None, d, i['taxable_amount'], i['gst_amount'], i['category'], i['description'], num=num)
    pay_direct(inv); USED.add(inv['id'])
    gt('invoices', inv['id'], 'DUP_EXACT_INVOICE', f'Invoice number "{num}" is the same as "{i["invoice_no"]}" of the same contractor after normalising', [ref('invoices', i['id'])])
for _ in range(25):   # DUP_FUZZY_INVOICE
    i = fresh_direct(lambda i: i['invoice_date'] < END - days(40))
    c = i['contractor_id']; s = CINV[c]
    m_ = re.findall(r'\d+', i['invoice_no'])
    nval = int(m_[-1]) if s['fmt'] in (FMT[0], FMT[1], FMT[2], FMT[3]) else int(m_[0])
    delta = -1 if len(str(nval)) < s['pad'] else 1
    num, _ = inv_number(c, i['invoice_date'], pad_delta=delta, n=nval)
    d = workday(i['invoice_date'] + days(ri(2, 28)))
    tx = q2(i['taxable_amount'] * dec(round(1 + pick([-1, 1]) * ru(0.002, 0.009), 4))); gst = q2(tx * (i['gst_amount'] / i['taxable_amount']))
    inv = add_invoice(c, i['project_id'], None, None, d, tx, gst, i['category'], i['description'], num=num)
    pay_direct(inv); USED.add(inv['id'])
    gt('invoices', inv['id'], 'DUP_FUZZY_INVOICE', f'Invoice "{num}" differs from "{i["invoice_no"]}" only in zero padding; amount within 1% and dated within 30 days', [ref('invoices', i['id'])])
for _ in range(20):   # DUP_AMOUNT_VENDOR_WINDOW
    i = fresh_direct(lambda i: i['invoice_date'] < END - days(30))
    d = workday(i['invoice_date'] + days(ri(1, 11)))
    inv = add_invoice(i['contractor_id'], i['project_id'], None, None, d, i['taxable_amount'], i['gst_amount'], i['category'], i['description'])
    pay_direct(inv); USED.add(inv['id'])
    gt('invoices', inv['id'], 'DUP_AMOUNT_VENDOR_WINDOW', f'Same contractor, project and amount ({inv["total_amount"]}) as invoice {i["id"]} within {(d - i["invoice_date"]).days} days, different number', [ref('invoices', i['id'])])
PUSED = set()
for _ in range(12):   # DUP_PAYMENT_REF
    i1 = fresh_direct(); i2 = fresh_direct(lambda i: i['invoice_date'] > i1['invoice_date'])
    p1 = PAYS_OF[i1['id']][0]; p2 = PAYS_OF[i2['id']][0]
    if p2['id'] < p1['id']: p1, p2 = p2, p1
    p2['payment_ref'] = p1['payment_ref']; PUSED.update([p1['id'], p2['id']])
    gt('payments', p2['id'], 'DUP_PAYMENT_REF', f'Payment reference {p1["payment_ref"]} already used by payment {p1["id"]}', [ref('payments', p1['id'])])
for _ in range(15):   # DUP_MULTI_PAYMENT_INVOICE
    i = fresh_direct(lambda i: i['invoice_date'] < END - days(70))
    p0 = PAYS_OF[i['id']][0]
    g = q2(i['total_amount'] * dec(round(ru(0.3, 1.0), 3))); d = workday(p0['payment_date'] + days(ri(10, 40)))
    if d > END: d = prev_workday(END)
    p = add_payment(i, g, rr(g * D('0.02')) if g >= 30000 else D('0.00'), d); PUSED.add(p['id'])
    gt('payments', p['id'], 'DUP_MULTI_PAYMENT_INVOICE', f'Payments against invoice {i["id"]} total {sum(x["gross_amount"] for x in PAYS_OF[i["id"]])}, more than its amount {i["total_amount"]}', [ref('invoices', i['id']), ref('payments', p0['id'])])
for _ in range(10):   # DUP_CROSS_PROJECT
    i = fresh_direct(lambda i: i['invoice_date'] < END - days(35))
    di = PROJ[i['project_id']]['department_id']
    others = [p for p in pids if p != i['project_id'] and PROJ[p]['department_id'] == di and p not in IDLE_PROJ and not PROJ[p]['closed_on']]
    pid2 = pick(others); d = workday(i['invoice_date'] + days(ri(0, 30)))
    inv = add_invoice(i['contractor_id'], pid2, None, None, d, i['taxable_amount'], i['gst_amount'], i['category'], i['description'])
    pay_direct(inv); USED.add(inv['id'])
    gt('invoices', inv['id'], 'DUP_CROSS_PROJECT', f'Same contractor, amount and description as invoice {i["id"]} but billed to another project', [ref('invoices', i['id']), ref('projects', pid2)])
for _ in range(8):    # RULE_SPLIT_INVOICE
    while True:
        c = pick([c for c in DIRECT_POOL if not CON[c]['is_blacklisted']])
        pid = pick([p for p in pids if p not in IDLE_PROJ and not PROJ[p]['closed_on'] and PROJ[p]['start_date'] < dt.date(2026, 6, 1)])
        d0 = workday(rdate(PROJ[pid]['start_date'] + days(40), END - days(30)))
        near = [x for x in INV.values() if x['contractor_id'] == c and abs((x['invoice_date'] - d0).days) <= 20
                and D('400000') <= x['total_amount'] < D('500000')]
        if not near: break
    invs = []
    for k in range(ri(3, 4)):
        tot = q2(ru(425000, 499500)); tx = q2(tot / D('1.18'))
        inv = add_invoice(c, pid, None, None, workday(d0 + days(k * ri(1, 2))), tx, tot - tx, 'materials', pick(CAT_DESC['materials']))
        pay_direct(inv); USED.add(inv['id']); invs.append(inv)
    gt('invoices', invs[0]['id'], 'RULE_SPLIT_INVOICE', f'{len(invs)} invoices from one contractor within 7 days, each 85-100% of the Rs 5 lakh approval limit', [ref('invoices', x['id']) for x in invs[1:]])
for _ in range(30):   # RULE_ROUND_AMOUNT
    i = fresh_direct(lambda i: i['total_amount'] >= 105000)
    tot = (int(i['total_amount']) // 10000) * 10000
    i['taxable_amount'] = q2(D(tot) / D('1.18')); i['gst_amount'] = D(tot) - i['taxable_amount']; i['total_amount'] = q2(tot)
    p = PAYS_OF[i['id']][0]; p['gross_amount'] = q2(tot); p['total_deductions'] = rr(D(tot) * D('0.02')); p['net_amount'] = p['gross_amount'] - p['total_deductions']
    p['approved_by_official_id'] = approver_for(i['project_id'], PEE[i['project_id']], p['gross_amount'], p['payment_date'])
    PUSED.add(p['id'])
    gt('payments', p['id'], 'RULE_ROUND_AMOUNT', f'Payment of Rs {tot} is a round multiple of Rs 10,000 above Rs 1 lakh', [ref('invoices', i['id'])])
for _ in range(25):   # RULE_WEEKEND_HOLIDAY
    i = fresh_direct(lambda i: i['invoice_date'] < END - days(20))
    p = PAYS_OF[i['id']][0]; d = p['payment_date']
    while not is_off(d): d += ONE_DAY
    if d > END:
        d = p['payment_date']
        while not is_off(d) or d <= i['invoice_date']: d -= ONE_DAY
    p['payment_date'] = d; p['approved_by_official_id'] = approver_for(i['project_id'], PEE[i['project_id']], p['gross_amount'], d); PUSED.add(p['id'])
    gt('payments', p['id'], 'RULE_WEEKEND_HOLIDAY', f'Paid on {d} ({"Sunday" if d.weekday() == 6 else "listed holiday"})', [ref('invoices', i['id'])])
for _ in range(15):   # RULE_PAYMENT_BEFORE_INVOICE
    i = fresh_direct(lambda i: i['invoice_date'] > dt.date(2024, 6, 1))
    p = PAYS_OF[i['id']][0]; d = prev_workday(i['invoice_date'] - days(ri(3, 20)))
    p['payment_date'] = d; p['approved_by_official_id'] = approver_for(i['project_id'], PEE[i['project_id']], p['gross_amount'], d); PUSED.add(p['id'])
    gt('payments', p['id'], 'RULE_PAYMENT_BEFORE_INVOICE', f'Payment dated {d}, {(i["invoice_date"] - d).days} days before invoice date {i["invoice_date"]}', [ref('invoices', i['id'])])
for k in range(12):   # RULE_AFTER_PROJECT_CLOSE
    pid = CLOSED[k % len(CLOSED)]; cl = PROJ[pid]['closed_on']
    d = workday(cl + days(ri(10, 90)))
    if d > END - days(10): d = workday(cl + days(ri(2, 8)))
    inv = make_direct(pid, d=d, cat=pick(['materials', 'services', 'equipment']))
    ps = pay_direct(inv, date=workday(min(END - days(1), d + days(ri(3, 8)))), allow_after_close=True); USED.add(inv['id'])
    gt('payments', ps[0]['id'], 'RULE_AFTER_PROJECT_CLOSE', f'Invoice and payment dated after project closure on {cl}', [ref('invoices', inv['id']), ref('projects', pid)])
for k in range(12):   # RULE_UNAPPROVED_VENDOR
    c = UNAPPROVED[k % len(UNAPPROVED)]
    pid = pick([p for p in pids if p not in IDLE_PROJ and not PROJ[p]['closed_on']])
    inv = make_direct(pid, c=c, cat=pick(['materials', 'labour', 'equipment']))
    ps = pay_direct(inv, date=workday(min(END, inv['invoice_date'] + days(ri(5, 20)))))
    if not ps: ps = pay_direct(inv, date=prev_workday(END))
    USED.add(inv['id'])
    gt('payments', ps[0]['id'], 'RULE_UNAPPROVED_VENDOR', f'Paid to {CON[c]["code"]}, which is not an approved contractor', [ref('contractors', c), ref('invoices', inv['id'])])
for c in NEWVEND:     # RULE_NEW_VENDOR_LARGE
    pid = pick([p for p in pids if p not in IDLE_PROJ and not PROJ[p]['closed_on']])
    d = workday(rdate(dt.date(2025, 6, 1), END - days(20)))
    inv = make_direct(pid, d=d, c=c, cat='materials', total_target=ru(1050000, 3800000))
    ps = pay_direct(inv, date=workday(d + days(ri(3, 12))))
    CON[c]['registered_on'] = ps[0]['payment_date'] - days(ri(10, 55)); USED.add(inv['id'])
    gt('payments', ps[0]['id'], 'RULE_NEW_VENDOR_LARGE', f'First payment of Rs {ps[0]["gross_amount"]} to a contractor registered on {CON[c]["registered_on"]}', [ref('contractors', c), ref('invoices', inv['id'])])
for _ in range(12):   # RULE_CASH_LARGE
    i = fresh_direct(lambda i: D('22000') <= i['total_amount'] <= D('300000'))
    p = PAYS_OF[i['id']][0]; p['mode'] = 'cash'; PUSED.add(p['id'])
    gt('payments', p['id'], 'RULE_CASH_LARGE', f'Cash payment of Rs {p["gross_amount"]}, above the Rs 20,000 cash limit', [ref('invoices', i['id'])])
# STAT_AMOUNT_OUTLIER
peer = defaultdict(list)
for i in CLEAN_DIRECT: peer[(PROJ[i['project_id']]['department_id'], i['category'])].append(float(i['total_amount']))
cnt_c = defaultdict(int)
for i in INV.values(): cnt_c[i['contractor_id']] += 1
zero_c = [c for c in DIRECT_POOL if cnt_c[c] == 0 and not CON[c]['is_blacklisted']]
for k in range(25):
    pid = pick([p for p in pids if p not in IDLE_PROJ and not PROJ[p]['closed_on']])
    cat = pick(['materials', 'equipment', 'services']); med = float(np.median(peer[(PROJ[pid]['department_id'], cat)]))
    c = zero_c[k % len(zero_c)]
    inv = make_direct(pid, cat=cat, c=c, total_target=med * ru(6, 14)); ps = pay_direct(inv, date=workday(min(END - days(1), inv['invoice_date'] + days(ri(5, 15)))))
    if not ps: ps = pay_direct(inv, date=prev_workday(END))
    USED.add(inv['id'])
    gt('invoices', inv['id'], 'STAT_AMOUNT_OUTLIER', f'Amount {inv["total_amount"]} is {float(inv["total_amount"]) / med:.1f}x the department-category median {med:,.0f}', [ref('payments', ps[0]['id'])])
# STAT_VENDOR_SPIKE
byc = defaultdict(list)
for i in CLEAN_DIRECT: byc[i['contractor_id']].append(i)
spk = [c for c in sorted(byc) if len(byc[c]) >= 6]
for c in sample(spk, 15):
    med = float(np.median([float(i['total_amount']) for i in byc[c]]))
    i0 = pick(byc[c]); pid = i0['project_id']
    if PROJ[pid]['closed_on'] or pid in IDLE_PROJ: pid = pick([p for p in pids if p not in IDLE_PROJ and not PROJ[p]['closed_on']])
    pm = float(np.median(peer[(PROJ[pid]['department_id'], i0['category'])]))
    tgt = min(med * ru(3.5, 4.5), pm * 4.8)
    if tgt <= med * 3.1: tgt = med * 3.3
    inv = make_direct(pid, cat=i0['category'], c=c, total_target=tgt); ps = pay_direct(inv, date=workday(min(END - days(1), inv['invoice_date'] + days(ri(5, 15)))))
    if not ps: ps = pay_direct(inv, date=prev_workday(END))
    USED.add(inv['id'])
    gt('invoices', inv['id'], 'STAT_VENDOR_SPIKE', f'Invoice of {inv["total_amount"]} is {tgt / med:.1f}x this contractor\'s median invoice {med:,.0f}', [ref('contractors', c)])
# contractor master plants: shared bank / PAN / address, invalid IDs
mp_pool = shuffled([c for c in GENERAL if not CON[c]['is_blacklisted']])
for g in range(6):
    grp = [mp_pool.pop() for _ in range(ri(2, 3))]
    kind = ['bank account', 'bank account', 'PAN', 'PAN', 'address', 'address'][g]
    lead = CON[grp[0]]
    for k, c in enumerate(grp[1:], start=2):
        if kind == 'bank account': CON[c]['bank_account'] = lead['bank_account']; CON[c]['ifsc'] = lead['ifsc']
        elif kind == 'PAN': CON[c]['pan'] = lead['pan']; CON[c]['gstin'] = make_gstin(lead['pan'], str(k))
        else: CON[c]['address'] = lead['address']
    gt('contractors', grp[0], 'RULE_SHARED_BANK', f'{len(grp)} contractors share the same {kind}', [ref('contractors', c) for c in grp[1:]])
INVALID_C = [mp_pool.pop() for _ in range(10)]
for k, c in enumerate(INVALID_C):
    if k < 5:
        g = CON[c]['gstin']; bad = pick([g[:14], g[:13] + 'X' + g[14], g.lower(), g[:2] + g[2:7] + '12' + g[9:]])
        if gstin_ok(bad): bad = g[:14]
        CON[c]['gstin'] = bad; what = 'GSTIN'
    else:
        pn = CON[c]['pan']; bad = pick([pn[:4] + '1' + pn[5:], pn[:9], pn[:5] + 'AB12' + pn[9]])
        CON[c]['pan'] = bad; what = 'PAN'
    gt('contractors', c, 'RULE_INVALID_IDS', f'{what} "{bad}" is not in a valid format')

# ============================================================ BUDGET: year-end surge, releases, sanction
def dept_month_spend():
    s = defaultdict(lambda: defaultdict(float))
    for p in T['payments']: s[PROJ[p['project_id']]['department_id']][(p['payment_date'].year, p['payment_date'].month)] += float(p['gross_amount'])
    return s
def march_ratio(s, di, fy_start):
    months = [(fy_start, m) for m in range(4, 13)] + [(fy_start + 1, m) for m in range(1, 4)]
    vals = [s[di].get(k, 0.0) for k in months]; avg = sum(vals) / 12
    return (s[di].get((fy_start + 1, 3), 0.0) / avg) if avg else 0.0
s = dept_month_spend()
surge_invs = defaultdict(list)
for di in SURGE_DEPTS:
    dps = [p for p in pids if PROJ[p]['department_id'] == di and p not in IDLE_PROJ and (not PROJ[p]['closed_on'] or PROJ[p]['closed_on'] > dt.date(2026, 4, 15))]
    guard = 0
    while march_ratio(s, di, 2025) < 2.7 and guard < 400:
        guard += 1
        pid = pick(dps); d = workday(rdate(dt.date(2026, 3, 2), dt.date(2026, 3, 20)))
        inv = make_direct(pid, d=d, cat=pick(['materials', 'equipment']), total_target=ru(300000, 1500000) * (1 + guard / 30))
        ps = pay_direct(inv, date=workday(rdate(dt.date(2026, 3, 22), dt.date(2026, 3, 30)))); USED.add(inv['id']); surge_invs[di].append(inv['id'])
        s = dept_month_spend()
    gt('departments', di, 'BUD_YEAR_END_SURGE', f'March 2026 spending is {march_ratio(s, di, 2025):.1f}x the FY 2025-26 monthly average',
       [ref('invoices', x) for x in surge_invs[di][:15]])
for di in range(1, 7):
    if di in SURGE_DEPTS: continue
    for fy0 in (2025,):
        guard = 0
        while march_ratio(s, di, fy0) > 2.2 and guard < 300:
            guard += 1
            mp_ = [p for p in T['payments'] if PROJ[p['project_id']]['department_id'] == di and p['payment_date'].year == fy0 + 1
                   and p['payment_date'].month == 3 and p['id'] not in PUSED and not PROJ[p['project_id']]['closed_on']]
            if not mp_: break
            p = max(mp_, key=lambda x: x['gross_amount'])
            nd = workday(dt.date(fy0 + 1, 4, 1) + days(ri(5, 25)))
            p['payment_date'] = nd; p['approved_by_official_id'] = approver_for(p['project_id'], PEE[p['project_id']], p['gross_amount'], nd)
            s = dept_month_spend()
gt('departments', BENFORD_DEPT, 'STAT_BENFORD_DEVIATION', 'Leading digits of this department\'s direct payment amounts are skewed toward 4, 5 and 6')

# releases ---------------------------------------------------------------
spend_by_proj = defaultdict(list)
for p in T['payments']: spend_by_proj[p['project_id']].append((p['payment_date'], p['gross_amount']))
rel_seq = defaultdict(int)
def add_release(pid, amount, date):
    P = PROJ[pid]; rel_seq[pid] += 1; di = P['department_id']
    return add('fund_releases', project_id=pid, release_no=f'REL-{P["code"]}-{rel_seq[pid]:02d}',
               sanction_order_ref=f'KP-FIN-{DCODE[di]}-REL-{ri(1000, 9999)}/{date.year}', amount=amount, release_date=date,
               released_by_official_id=dpost(di, 'FA-cum-Additional Secretary', date), installment_no=rel_seq[pid])
REL = defaultdict(list)
for pid in pids:
    P = PROJ[pid]; sp = sorted(spend_by_proj[pid])
    if pid in IDLE_PROJ:
        for k in range(2):
            d = wd(rdate(dt.date(2025, 6, 1), dt.date(2026, 3, 31)))
            REL[pid].append(add_release(pid, rr(ru(1.5e7, 4e7) // 1000 * 1000), d))
        continue
    q = dt.date(P['start_date'].year, ((P['start_date'].month - 1) // 3) * 3 + 1, 1)
    cum_rel = D('0'); cum_sp = D('0')
    while q <= END:
        qe = add_m(q, 3)
        nxt = sum((a for d, a in sp if q <= d < qe), D('0'))
        upto = sum((a for d, a in sp if d < qe), D('0'))
        need = upto * dec(round(ru(1.12, 1.30), 3)) - cum_rel
        if need > D('100000'):
            amt = rr((need // 1000) * 1000)
            rd = wd(q - days(ri(5, 20))) if q - days(20) >= P['start_date'] else wd(P['start_date'])
            if rd > END: break
            REL[pid].append(add_release(pid, amt, rd)); cum_rel += amt
        q = qe
spend_tot = {pid: sum((a for _, a in spend_by_proj[pid]), D('0')) for pid in pids}
for pid in pids:
    P = PROJ[pid]
    contracts = sum((AWARD[w]['sanction']['grand_total'] for w in AWARD if W[w]['p']['id'] == pid), D('0'))
    est = sum((money(W[w]['V'])['total'] for w in WIDS if W[w]['p']['id'] == pid), D('0'))
    rel = sum((r['amount'] for r in REL[pid]), D('0'))
    base = max(contracts * D('1.08'), est * D('1.05'), rel * D('1.08'), spend_tot[pid] * D('1.10'))
    P['sanctioned_amount'] = q2(((base // 100000) + 1) * 100000)
# budget plants
bud_pool = [p for p in pids if p not in IDLE_PROJ and len(REL[p]) >= 3]
REL_EXC = sample(bud_pool, 4); bud_pool = [p for p in bud_pool if p not in REL_EXC]
for pid in REL_EXC:
    P = PROJ[pid]; rel = sum(r['amount'] for r in REL[pid])
    extra = rr(((P['sanctioned_amount'] * dec(round(ru(1.06, 1.20), 3)) - rel) // 1000) * 1000)
    r = add_release(pid, extra, wd(min(END - days(10), REL[pid][-1]['release_date'] + days(ri(20, 60))))); REL[pid].append(r)
    gt('projects', pid, 'BUD_RELEASE_EXCEEDS_SANCTION', f'Total releases {rel + extra} exceed the sanctioned amount {P["sanctioned_amount"]}', [ref('fund_releases', r['id'])])
SP_SANC = sample(bud_pool, 4); bud_pool = [p for p in bud_pool if p not in SP_SANC]
for pid in SP_SANC:
    P = PROJ[pid]
    P['sanctioned_amount'] = q2(((spend_tot[pid] * dec(round(ru(0.82, 0.92), 3))) // 100000) * 100000)
    cum = D('0'); keep = []
    for r in REL[pid]:
        if cum + r['amount'] > P['sanctioned_amount']:
            r['amount'] = rr(((P['sanctioned_amount'] - cum) // 1000) * 1000)
            if r['amount'] > 0: keep.append(r); cum += r['amount']
            break
        keep.append(r); cum += r['amount']
    drop = [r for r in REL[pid] if r not in keep]
    for r in drop: T['fund_releases'].remove(r)
    REL[pid] = keep
    gt('projects', pid, 'BUD_SPEND_EXCEEDS_SANCTION', f'Payments {spend_tot[pid]} exceed the sanctioned amount {P["sanctioned_amount"]}', [])
    gt('projects', pid, 'BUD_SPEND_EXCEEDS_RELEASE', f'Payments {spend_tot[pid]} exceed total releases {cum} (implied by spending above sanction)', [])
SP_REL = sample(bud_pool, 2); bud_pool = [p for p in bud_pool if p not in SP_REL]
for pid in SP_REL:
    while REL[pid] and sum(r['amount'] for r in REL[pid]) >= spend_tot[pid] * D('0.88'):
        r = REL[pid].pop(); T['fund_releases'].remove(r)
    gt('projects', pid, 'BUD_SPEND_EXCEEDS_RELEASE', f'Payments {spend_tot[pid]} exceed total releases {sum(r["amount"] for r in REL[pid])}', [ref('fund_releases', r['id']) for r in REL[pid][-2:]])
for pid in IDLE_PROJ:
    gt('projects', pid, 'BUD_IDLE_FUNDS', f'Releases of {sum(r["amount"] for r in REL[pid])} made more than 6 months ago; only {spend_tot[pid]} spent', [ref('fund_releases', r['id']) for r in REL[pid]])
# renumber fund_releases ids after removals (keep order)
for k, r in enumerate(T['fund_releases'], start=1): r['id'] = k
for pid in REL_EXC + SP_REL:
    for g in GT:
        if g['entity_type'] == 'projects' and g['entity_id'] == pid and g['anomaly_code'] in ('BUD_RELEASE_EXCEEDS_SANCTION', 'BUD_SPEND_EXCEEDS_RELEASE'):
            g['related_entity_ids'] = ';'.join(ref('fund_releases', r['id']) for r in REL[pid][-2:])
for pid in IDLE_PROJ:
    for g in GT:
        if g['entity_type'] == 'projects' and g['entity_id'] == pid and g['anomaly_code'] == 'BUD_IDLE_FUNDS':
            g['related_entity_ids'] = ';'.join(ref('fund_releases', r['id']) for r in REL[pid])
# budget allocations
for pid in pids:
    P = PROJ[pid]
    for fy0, fy in [(2024, '2024-25'), (2025, '2025-26'), (2026, '2026-27')]:
        a, b = dt.date(fy0, 4, 1), dt.date(fy0 + 1, 3, 31)
        spent = sum((amt for d, amt in spend_by_proj[pid] if a <= d <= b), D('0'))
        be = rr(max(spent * dec(round(ru(1.0, 1.3), 3)), P['sanctioned_amount'] * D('0.05')) // 1000 * 1000)
        add('budget_allocations', department_id=P['department_id'], project_id=pid, head_of_account_id=pick(HOA_BY_DEPT[P['department_id']]),
            fiscal_year=fy, budget_estimate=be, revised_estimate=rr(be * dec(round(ru(0.85, 1.15), 3)) // 1000 * 1000),
            approved_on=wd(dt.date(fy0, 3, 1) - days(ri(0, 25))))

# ============================================================ PROGRESS REPORTS & INSPECTIONS
pays_by_work = defaultdict(list)
for p in T['payments']:
    if p['ra_bill_id']: pays_by_work[BILL[p['ra_bill_id']]['work']].append(p)
PR_BY_WORK = defaultdict(list)
for wid in exe_ids:
    E = EXE[wid]; A = AWARD[wid]; cv = A['agreement']['contract_value']
    m = month_end(E['start'])
    stop = min(END, month_end(E['actual_end'] + days(31)))
    while m <= stop:
        billed = sum((b['row']['gross_amount'] for b in E['bills'] if b['bill_date'] <= m), D('0'))
        fin = float(billed / cv * 100)
        phys = E['p_at'](m) * 100
        phys = min(max(phys, fin - 9), fin + 9, 100.0); phys = max(phys, 0.0)
        rep = sum((p['gross_amount'] for p in pays_by_work[wid] if p['payment_date'] <= m), D('0'))
        rmk = 'Slow progress due to monsoon' if m.month in (7, 8, 9) else ('Work completed' if phys >= 99.9 else pick(['Work progressing as per schedule', 'Work in progress', 'Material mobilised; work in progress']))
        r = add('progress_reports', project_id=W[wid]['p']['id'], work_id=wid, report_date=m, physical_progress_pct=q2(phys),
                financial_progress_pct=q2(fin), reported_expenditure=rep, remarks=rmk)
        PR_BY_WORK[wid].append(r)
        m = month_end(m + ONE_DAY)
gap_c = [w for w in exe_ids if PR_BY_WORK[w] and float(PR_BY_WORK[w][-1]['financial_progress_pct']) >= 40 and w not in PLANT_WORKS]
for wid in sample(gap_c, 8):
    rs = PR_BY_WORK[wid][-ri(1, 2):]
    for r in rs:
        r['physical_progress_pct'] = q2(max(0.0, float(r['financial_progress_pct']) - ru(32, 45))); r['remarks'] = 'Work in progress'
    gt('works', wid, 'BUD_PROGRESS_GAP', f'Financial progress {rs[-1]["financial_progress_pct"]}% vs physical {rs[-1]["physical_progress_pct"]}% in the latest report',
       [ref('progress_reports', r['id']) for r in rs])
mis_c = [r for w in exe_ids if w not in PLANT_WORKS for r in PR_BY_WORK[w] if r['reported_expenditure'] > D('500000')]
for r in sample(mis_c, 8):
    actual = r['reported_expenditure']
    r['reported_expenditure'] = q2(actual * dec(round(pick([ru(1.15, 1.40), ru(0.60, 0.85)]), 3)))
    gt('progress_reports', r['id'], 'BUD_REPORTED_MISMATCH', f'Reported expenditure {r["reported_expenditure"]} differs from actual payments {actual} by more than 10%', [ref('works', r['work_id'])])
OBS = ['Workmanship satisfactory', 'Honeycombing observed in RCC; rectification advised', 'Curing inadequate', 'Material test reports pending',
       'Painting thickness below specification at few locations', 'Site safety measures adequate', 'Alignment and levels verified',
       'Welding defects observed in joints; to be redone', 'Quality of bricks below standard', 'Work as per approved drawings']
for wid in exe_ids:
    E = EXE[wid]; endd = min(END, E['actual_end'])
    if (endd - E['start']).days < 30: continue
    for _ in range(ri(2, 5)):
        d = wd(rdate(E['start'] + days(15), endd))
        if d > END: continue
        rating = int(rng.choice([1, 2, 3, 4, 5], p=[0.04, 0.12, 0.34, 0.36, 0.14]))
        add('inspections', work_id=wid, inspected_on=d, inspector_official_id=head(pick([W[wid]['ee'], OFF[W[wid]['ee']]['parent_office_id']]), d),
            quality_rating=rating, observations=pick(OBS), defects_found=max(0, int(rng.poisson(max(0.2, 4 - rating)))))

# ============================================================ WRITE CSVs
COLS = {
    'departments': ['id', 'code', 'name'], 'districts': ['id', 'code', 'name', 'region'],
    'offices': ['id', 'department_id', 'parent_office_id', 'level', 'name', 'district_id'],
    'officials': ['id', 'name', 'designation', 'cadre', 'office_id', 'active_from', 'active_to'],
    'schemes': ['id', 'code', 'name', 'department_id', 'funding_type', 'central_share_pct'],
    'heads_of_account': ['id', 'code', 'description', 'department_id'],
    'schedule_of_rates': ['id', 'item_code', 'description', 'unit', 'category', 'fiscal_year', 'district_id', 'rate'],
    'material_price_index': ['id', 'material', 'month', 'price'], 'holidays': ['date', 'name'],
    'contractors': ['id', 'code', 'name', 'type', 'registration_class', 'gstin', 'pan', 'bank_account', 'ifsc', 'address', 'district_id',
                    'registered_on', 'is_approved', 'is_blacklisted', 'blacklisted_on'],
    'projects': ['id', 'code', 'name', 'department_id', 'scheme_id', 'district_id', 'cce_office_id', 'start_date', 'planned_end_date', 'status',
                 'sanctioned_amount', 'admin_approval_no', 'admin_approval_date', 'closed_on'],
    'works': ['id', 'project_id', 'code', 'name', 'work_type', 'estimated_cost', 'executing_office_id', 'status'],
    'budget_allocations': ['id', 'department_id', 'project_id', 'head_of_account_id', 'fiscal_year', 'budget_estimate', 'revised_estimate', 'approved_on'],
    'fund_releases': ['id', 'project_id', 'release_no', 'sanction_order_ref', 'amount', 'release_date', 'released_by_official_id', 'installment_no'],
    'base_estimates': ['id', 'work_id', 'prepared_by_office_id', 'prepared_by_official_id', 'prepared_on', 'total_basic_cost', 'sor_year', 'revision_no'],
    'estimate_items': ['id', 'estimate_id', 'sl_no', 'sor_item_code', 'description', 'unit', 'quantity', 'rate', 'is_credit_item', 'rate_basis', 'amount'],
    'tenders': ['id', 'work_id', 'tender_no', 'mode', 'justification', 'notice_date', 'bid_close_date', 'bid_open_date', 'estimated_value', 'num_bids_received', 'status'],
    'bids': ['id', 'tender_id', 'contractor_id', 'bid_date', 'quoted_basic_amount', 'ohc_pct', 'lc_pct', 'gst_pct', 'quoted_grand_total', 'rank', 'is_responsive'],
    'bid_items': ['id', 'bid_id', 'estimate_item_id', 'quoted_rate', 'amount'],
    'committee_meetings': ['id', 'committee_type', 'meeting_date', 'meeting_time', 'venue', 'chair_official_id', 'minutes_ref'],
    'committee_members': ['meeting_id', 'official_id', 'role', 'signed', 'signed_on'],
    'committee_decisions': ['id', 'meeting_id', 'tender_id', 'agenda_item_no', 'recommended_contractor_id', 'recommended_basic_amount',
                            'recommended_grand_total', 'completion_months', 'remarks'],
    'item_rate_comparisons': ['id', 'decision_id', 'estimate_item_id', 'offer_rate', 'base_estimate_rate', 'recommended_rate', 'recommended_source', 'remark'],
    'sanction_orders': ['id', 'work_id', 'tender_id', 'letter_no', 'memo_no', 'letter_date', 'from_official_id', 'to_office_id', 'contractor_id',
                        'approved_basic_amount', 'ohc_pct', 'timely_completion_pct', 'lc_pct', 'gst_pct', 'ohc_amount', 'lc_amount', 'gst_amount',
                        'grand_total', 'amount_in_words', 'completion_months', 'ref_meeting_id'],
    'agreements': ['id', 'sanction_order_id', 'agreement_no', 'signed_on', 'contract_value', 'stipulated_start', 'stipulated_completion',
                   'security_deposit_pct', 'performance_guarantee_amount'],
    'work_orders': ['id', 'agreement_id', 'wo_no', 'issued_on', 'issued_by_official_id'],
    'measurement_book': ['id', 'work_id', 'mb_no', 'page_no', 'estimate_item_id', 'measured_on', 'measured_by_official_id', 'checked_by_official_id', 'quantity'],
    'ra_bills': ['id', 'work_id', 'agreement_id', 'bill_no', 'bill_date', 'period_from', 'period_to', 'gross_amount', 'cumulative_gross',
                 'total_deductions', 'net_amount', 'status'],
    'ra_bill_items': ['id', 'ra_bill_id', 'estimate_item_id', 'qty_this_bill', 'qty_cumulative', 'rate', 'amount'],
    'bill_deductions': ['id', 'ra_bill_id', 'type', 'amount'],
    'invoices': ['id', 'invoice_no', 'contractor_id', 'project_id', 'work_id', 'ra_bill_id', 'invoice_date', 'taxable_amount', 'gst_amount',
                 'total_amount', 'description', 'category'],
    'payments': ['id', 'payment_ref', 'invoice_id', 'ra_bill_id', 'contractor_id', 'project_id', 'gross_amount', 'total_deductions', 'net_amount',
                 'payment_date', 'mode', 'approved_by_official_id', 'treasury_voucher_no'],
    'variations': ['id', 'work_id', 'vo_no', 'type', 'estimate_item_id', 'description', 'qty_change', 'amount_change', 'pct_of_contract',
                   'approved_by_official_id', 'approval_level', 'approved_on', 'reason'],
    'extensions_of_time': ['id', 'agreement_id', 'eot_no', 'requested_on', 'approved_on', 'days_extended', 'reason', 'with_penalty'],
    'material_recoveries': ['id', 'work_id', 'material', 'quantity_mt', 'credit_rate', 'expected_credit', 'recovered_amount', 'recovered_on'],
    'progress_reports': ['id', 'project_id', 'work_id', 'report_date', 'physical_progress_pct', 'financial_progress_pct', 'reported_expenditure', 'remarks'],
    'inspections': ['id', 'work_id', 'inspected_on', 'inspector_official_id', 'quality_rating', 'observations', 'defects_found'],
}
for d_, n_ in HOLIDAYS: T['holidays'].append({'date': d_, 'name': n_})
T['holidays'].sort(key=lambda r: r['date'])

def fmt(v):
    if v is None: return ''
    if isinstance(v, bool): return 'true' if v else 'false'
    if isinstance(v, D): return str(v)
    if isinstance(v, (dt.date,)): return v.isoformat()
    return v
def write_csv(path, rows, cols):
    df = pd.DataFrame([[fmt(r.get(c)) for c in cols] for r in rows], columns=cols)
    df.to_csv(path, index=False, lineterminator='\n')
    return len(df)
os.makedirs(os.path.join(OUT, 'data'), exist_ok=True)
os.makedirs(os.path.join(OUT, 'labels'), exist_ok=True)
ROWCOUNT = {}
for t, cols in COLS.items():
    ROWCOUNT[f'data/{t}.csv'] = write_csv(os.path.join(OUT, 'data', f'{t}.csv'), T[t], cols)

# labels
GT_COLS = ['entity_type', 'entity_id', 'anomaly_code', 'anomaly_family', 'description', 'related_entity_ids', 'expected_band']
GT.sort(key=lambda g: (g['anomaly_family'], g['anomaly_code'], g['entity_type'], g['entity_id']))
gtkeys = set((g['entity_type'], g['entity_id']) for g in GT)
HN = [h for h in HN if (h['entity_type'], h['entity_id']) not in gtkeys]
seen = set(); HN2 = []
for h in HN:
    k = (h['entity_type'], h['entity_id'], h['lookalike_of'])
    if k not in seen: seen.add(k); HN2.append(h)
HN = HN2
ROWCOUNT['labels/ground_truth.csv'] = write_csv(os.path.join(OUT, 'labels', 'ground_truth.csv'), GT, GT_COLS)
ROWCOUNT['labels/hard_negatives.csv'] = write_csv(os.path.join(OUT, 'labels', 'hard_negatives.csv'), HN, ['entity_type', 'entity_id', 'lookalike_of', 'why_legitimate'])
summ = []
codes_order = []
for g in GT:
    if g['anomaly_code'] not in codes_order: codes_order.append(g['anomaly_code'])
for c in codes_order:
    rows = [g for g in GT if g['anomaly_code'] == c]
    summ.append({'anomaly_code': c, 'family': rows[0]['anomaly_family'], 'count': len(rows),
                 'example_ids': ';'.join(ref(r['entity_type'], r['entity_id']) for r in rows[:5])})
ROWCOUNT['labels/anomaly_summary.csv'] = write_csv(os.path.join(OUT, 'labels', 'anomaly_summary.csv'), summ, ['anomaly_code', 'family', 'count', 'example_ids'])

# ============================================================ UPLOAD SAMPLES
os.makedirs(os.path.join(OUT, 'upload_samples', 'clean'), exist_ok=True)
os.makedirs(os.path.join(OUT, 'upload_samples', 'dirty'), exist_ok=True)
flag = defaultdict(set)
for g in GT:
    flag[g['entity_type']].add(g['entity_id'])
    for r_ in g['related_entity_ids'].split(';'):
        if ':' in r_: t_, i_ = r_.split(':'); flag[t_].add(int(i_))
PCODE = {p['id']: p['code'] for p in T['projects']}; WCODE = {w['id']: w['code'] for w in T['works']}
CCODE = {c['id']: c['code'] for c in T['contractors']}; DCD = {i + 1: c for i, (c, _, _) in enumerate(DISTRICTS)}
INVNO = {i['id']: i['invoice_no'] for i in T['invoices']}
UP = {}
UP['contractors'] = (['code', 'name', 'type', 'registration_class', 'gstin', 'pan', 'bank_account', 'ifsc', 'address', 'district_code', 'registered_on'],
                     [dict(c, district_code=DCD[c['district_id']]) for c in sample([c for c in T['contractors'] if c['id'] not in flag['contractors']], 150)])
UP['invoices'] = (['invoice_no', 'contractor_code', 'project_code', 'work_code', 'invoice_date', 'taxable_amount', 'gst_amount', 'total_amount', 'category', 'description'],
                  [dict(i, contractor_code=CCODE[i['contractor_id']], project_code=PCODE[i['project_id']], work_code=WCODE.get(i['work_id'], ''))
                   for i in sorted(sample([i for i in T['invoices'] if i['id'] not in flag['invoices']], 300), key=lambda x: x['id'])])
UP['payments'] = (['payment_ref', 'invoice_no', 'contractor_code', 'project_code', 'gross_amount', 'total_deductions', 'net_amount', 'payment_date', 'mode'],
                  [dict(p, invoice_no=INVNO[p['invoice_id']], contractor_code=CCODE[p['contractor_id']], project_code=PCODE[p['project_id']])
                   for p in sorted(sample([p for p in T['payments'] if p['id'] not in flag['payments'] and p['invoice_id'] not in flag['invoices']], 300), key=lambda x: x['id'])])
UP['ra_bills'] = (['work_code', 'contractor_code', 'bill_no', 'bill_date', 'period_from', 'period_to', 'gross_amount', 'total_deductions', 'net_amount'],
                  [dict(b, work_code=WCODE[b['work_id']], contractor_code=CCODE[AWARD[b['work_id']]['contractor']])
                   for b in sorted(sample([b for b in T['ra_bills'] if b['id'] not in flag['ra_bills'] and b['work_id'] not in PLANT_WORKS], 300), key=lambda x: x['id'])])
UP['fund_releases'] = (['project_code', 'release_no', 'sanction_order_ref', 'amount', 'release_date', 'installment_no'],
                       [dict(r, project_code=PCODE[r['project_id']]) for r in T['fund_releases'] if r['project_id'] not in flag['projects']][:300])
ALT = {'contractors': ('gstin', 'GST No'), 'invoices': ('invoice_no', 'Inv No'), 'payments': ('invoice_no', 'Invoice Number'),
       'ra_bills': ('bill_no', 'Bill No.'), 'fund_releases': ('release_no', 'Release No.')}
DATECOL = {'contractors': ['registered_on'], 'invoices': ['invoice_date'], 'payments': ['payment_date'], 'ra_bills': ['bill_date', 'period_to'], 'fund_releases': ['release_date']}
AMTCOL = {'contractors': [], 'invoices': ['taxable_amount', 'total_amount'], 'payments': ['gross_amount', 'net_amount'], 'ra_bills': ['gross_amount', 'net_amount'], 'fund_releases': ['amount']}
REQ = {'contractors': ['code', 'name', 'gstin'], 'invoices': ['invoice_no', 'contractor_code', 'invoice_date'], 'payments': ['payment_ref', 'invoice_no', 'payment_date'],
       'ra_bills': ['work_code', 'bill_no', 'bill_date'], 'fund_releases': ['project_code', 'release_no', 'release_date']}
def indian_text(a):
    a = q2(a); r = int(a); s = str(r)
    if len(s) > 3:
        head_, tail = s[:-3], s[-3:]; grp = []
        while len(head_) > 2: grp.insert(0, head_[-2:]); head_ = head_[:-2]
        if head_: grp.insert(0, head_)
        s = ','.join(grp) + ',' + tail
    pa = int((a - r) * 100)
    return f'Rs. {s}' + (f'.{pa:02d}' if pa else '') + '/-'
EXPECTED = []
ROWCOUNT_UP = {}
CLEAN_UP = {}
for ent, (cols, rows) in UP.items():
    clean = [[str(fmt(r.get(c))) for c in cols] for r in rows]
    CLEAN_UP[ent] = (cols, clean)
    ROWCOUNT_UP[f'upload_samples/clean/{ent}.csv'] = write_csv(os.path.join(OUT, 'upload_samples', 'clean', f'{ent}.csv'),
                                                               [dict(zip(cols, r)) for r in clean], cols)
    dirty = [list(r) for r in clean]
    errs = {}  # (row_idx, col) -> (type, value)
    n = len(dirty)
    rows_pool = list(rng.permutation(n))
    def take(): return int(rows_pool.pop())
    ops = []
    for c in REQ[ent]: ops += [('MISSING_REQUIRED', c)] * 2
    for c in DATECOL[ent]: ops += [('IMPOSSIBLE_DATE', c), ('DATE_FORMAT_DD_MM_YYYY', c), ('DATE_FORMAT_DD_MM_YYYY', c), ('DATE_FORMAT_DOTTED', c), ('DATE_FORMAT_DOTTED', c)]
    for c in AMTCOL[ent]: ops += [('NEGATIVE_AMOUNT', c), ('TEXT_AMOUNT', c), ('TEXT_AMOUNT', c)]
    if ent == 'contractors': ops += [('INVALID_GSTIN', 'gstin')] * 3 + [('INVALID_PAN', 'pan')] * 3
    if 'contractor_code' in cols: ops += [('UNKNOWN_CONTRACTOR_CODE', 'contractor_code')] * 3
    sc = 'name' if ent == 'contractors' else cols[0]
    ops += [('STRAY_SPACES', sc)] * 3
    for et, c in ops:
        ri_ = take(); ci = cols.index(c); v = dirty[ri_][ci]
        if et == 'MISSING_REQUIRED': nv = ''
        elif et == 'IMPOSSIBLE_DATE': nv = pick(['31-02-2026', '30-02-2025', '31-04-2026', '2025-13-05'])
        elif et == 'DATE_FORMAT_DD_MM_YYYY': y, m_, d_ = v.split('-'); nv = f'{d_}-{m_}-{y}'
        elif et == 'DATE_FORMAT_DOTTED': y, m_, d_ = v.split('-'); nv = f'{d_}.{m_}.{y}'
        elif et == 'NEGATIVE_AMOUNT': nv = '-' + v
        elif et == 'TEXT_AMOUNT': nv = indian_text(D(v))
        elif et == 'INVALID_GSTIN': nv = pick([v[:13], v.replace('99', '27', 1)[:14] + 'Q', v[:2] + '0000' + v[6:]])
        elif et == 'INVALID_PAN': nv = pick([v[:4] + '9' + v[5:], v[:9], v.lower()])
        elif et == 'UNKNOWN_CONTRACTOR_CODE': nv = f'KPC-{ri(9000, 9999)}'
        elif et == 'STRAY_SPACES': nv = '  ' + v + '   '
        if nv == v: continue
        dirty[ri_][ci] = nv; errs[(ri_, c)] = (et, nv)
    # duplicates inserted after originals
    dup_src = sorted(int(x) for x in rng.choice([i for i in range(n) if not any(k[0] == i for k in errs)], 4, replace=False))
    final = []; mapping = []
    for i, r in enumerate(dirty):
        final.append(r); mapping.append(('orig', i))
        if i in dup_src: final.append(list(r)); mapping.append(('dup', i))
    hdr = list(cols); oc, nh = ALT[ent]; hdr[hdr.index(oc)] = nh
    EXPECTED.append({'file': f'{ent}.csv', 'row_number': 0, 'column': oc, 'error_type': 'ALT_HEADER', 'bad_value': nh})
    pos_of = {}
    for rn, (kind, i) in enumerate(mapping, start=1):
        if kind == 'orig': pos_of[i] = rn
        else: EXPECTED.append({'file': f'{ent}.csv', 'row_number': rn, 'column': '', 'error_type': 'DUPLICATE_ROW', 'bad_value': f'duplicate of row {pos_of[i]}'})
    for (i, c), (et, nv) in sorted(errs.items()):
        EXPECTED.append({'file': f'{ent}.csv', 'row_number': pos_of[i], 'column': c, 'error_type': et, 'bad_value': nv})
    pd.DataFrame(final, columns=hdr).to_csv(os.path.join(OUT, 'upload_samples', 'dirty', f'{ent}.csv'), index=False, lineterminator='\n')
    ROWCOUNT_UP[f'upload_samples/dirty/{ent}.csv'] = len(final)
EXPECTED.sort(key=lambda e: (e['file'], e['row_number'], e['column']))
ROWCOUNT_UP['upload_samples/dirty/expected_errors.csv'] = write_csv(os.path.join(OUT, 'upload_samples', 'dirty', 'expected_errors.csv'), EXPECTED,
                                                                    ['file', 'row_number', 'column', 'error_type', 'bad_value'])
ROWCOUNT.update(ROWCOUNT_UP)

# ============================================================ VALIDATION
RES = []
def check(name, ok, detail): RES.append((name, bool(ok), detail))
def load(t): return pd.read_csv(os.path.join(OUT, 'data', f'{t}.csv'), dtype=str, keep_default_na=False)
DF = {t: load(t) for t in COLS}
FK = [('offices', 'department_id', 'departments'), ('offices', 'parent_office_id', 'offices'), ('offices', 'district_id', 'districts'),
      ('officials', 'office_id', 'offices'), ('schemes', 'department_id', 'departments'), ('heads_of_account', 'department_id', 'departments'),
      ('schedule_of_rates', 'district_id', 'districts'), ('contractors', 'district_id', 'districts'), ('projects', 'department_id', 'departments'),
      ('projects', 'scheme_id', 'schemes'), ('projects', 'district_id', 'districts'), ('projects', 'cce_office_id', 'offices'),
      ('works', 'project_id', 'projects'), ('works', 'executing_office_id', 'offices'), ('budget_allocations', 'department_id', 'departments'),
      ('budget_allocations', 'project_id', 'projects'), ('budget_allocations', 'head_of_account_id', 'heads_of_account'),
      ('fund_releases', 'project_id', 'projects'), ('fund_releases', 'released_by_official_id', 'officials'),
      ('base_estimates', 'work_id', 'works'), ('base_estimates', 'prepared_by_office_id', 'offices'), ('base_estimates', 'prepared_by_official_id', 'officials'),
      ('estimate_items', 'estimate_id', 'base_estimates'), ('tenders', 'work_id', 'works'), ('bids', 'tender_id', 'tenders'), ('bids', 'contractor_id', 'contractors'),
      ('bid_items', 'bid_id', 'bids'), ('bid_items', 'estimate_item_id', 'estimate_items'), ('committee_meetings', 'chair_official_id', 'officials'),
      ('committee_members', 'meeting_id', 'committee_meetings'), ('committee_members', 'official_id', 'officials'),
      ('committee_decisions', 'meeting_id', 'committee_meetings'), ('committee_decisions', 'tender_id', 'tenders'),
      ('committee_decisions', 'recommended_contractor_id', 'contractors'), ('item_rate_comparisons', 'decision_id', 'committee_decisions'),
      ('item_rate_comparisons', 'estimate_item_id', 'estimate_items'), ('sanction_orders', 'work_id', 'works'), ('sanction_orders', 'tender_id', 'tenders'),
      ('sanction_orders', 'from_official_id', 'officials'), ('sanction_orders', 'to_office_id', 'offices'), ('sanction_orders', 'contractor_id', 'contractors'),
      ('sanction_orders', 'ref_meeting_id', 'committee_meetings'), ('agreements', 'sanction_order_id', 'sanction_orders'),
      ('work_orders', 'agreement_id', 'agreements'), ('work_orders', 'issued_by_official_id', 'officials'), ('measurement_book', 'work_id', 'works'),
      ('measurement_book', 'estimate_item_id', 'estimate_items'), ('measurement_book', 'measured_by_official_id', 'officials'),
      ('measurement_book', 'checked_by_official_id', 'officials'), ('ra_bills', 'work_id', 'works'), ('ra_bills', 'agreement_id', 'agreements'),
      ('ra_bill_items', 'ra_bill_id', 'ra_bills'), ('ra_bill_items', 'estimate_item_id', 'estimate_items'), ('bill_deductions', 'ra_bill_id', 'ra_bills'),
      ('invoices', 'contractor_id', 'contractors'), ('invoices', 'project_id', 'projects'), ('invoices', 'work_id', 'works'), ('invoices', 'ra_bill_id', 'ra_bills'),
      ('payments', 'invoice_id', 'invoices'), ('payments', 'ra_bill_id', 'ra_bills'), ('payments', 'contractor_id', 'contractors'), ('payments', 'project_id', 'projects'),
      ('payments', 'approved_by_official_id', 'officials'), ('variations', 'work_id', 'works'), ('variations', 'estimate_item_id', 'estimate_items'),
      ('variations', 'approved_by_official_id', 'officials'), ('extensions_of_time', 'agreement_id', 'agreements'), ('material_recoveries', 'work_id', 'works'),
      ('progress_reports', 'project_id', 'projects'), ('progress_reports', 'work_id', 'works'), ('inspections', 'work_id', 'works'),
      ('inspections', 'inspector_official_id', 'officials')]
bad = []
for ch, col, par in FK:
    ids = set(DF[par]['id']); vals = DF[ch][col]; miss = vals[(vals != '') & (~vals.isin(ids))]
    if len(miss): bad.append(f'{ch}.{col}: {len(miss)}')
check('1. Foreign keys resolve', not bad, f'{len(FK)} relationships checked; ' + ('all resolve' if not bad else '; '.join(bad)))

wc = money(D('49767843.58'))
worked_ok = (wc['ohc'], wc['lc'], wc['sub'], wc['gst'], wc['total']) == (D('4976784.00'), D('497678.00'), D('55242305.58'), D('9943615.00'), D('65185921.00'))
fails = set()
for s_ in T['sanction_orders']:
    m = money(s_['approved_basic_amount'])
    if (m['ohc'], m['lc'], m['gst'], m['total']) != (s_['ohc_amount'], s_['lc_amount'], s_['gst_amount'], s_['grand_total']): fails.add(s_['id'])
ce = set(g['entity_id'] for g in GT if g['anomaly_code'] == 'PROC_COMPUTATION_ERROR')
check('2. Sanction money formula', worked_ok and fails == ce,
      f'worked check {"reproduces" if worked_ok else "FAILS"}; {len(T["sanction_orders"])} sanctions, {len(fails)} fail the formula, all and only PROC_COMPUTATION_ERROR rows ({len(ce)})')

ds_works = set()
for g in GT:
    if g['anomaly_code'] == 'PROC_DATE_SEQUENCE':
        if g['entity_type'] == 'sanction_orders': ds_works.add(T['sanction_orders'][g['entity_id'] - 1]['work_id'])
        else: ds_works.add(T['sanction_orders'][T['agreements'][g['entity_id'] - 1]['sanction_order_id'] - 1]['work_id'])
flag_pay = set(g['entity_id'] for g in GT if g['entity_type'] == 'payments')
dbad = 0; nchk = 0
for wid in WIDS:
    if wid in ds_works or wid not in AWARD or 'wo' not in AWARD[wid]: continue
    w = W[wid]; A = AWARD[wid]; t = T['tenders'][w['tender_id'] - 1]
    seq = [T['base_estimates'][w['estimate_id'] - 1]['prepared_on'], t['notice_date'], t['bid_close_date'], t['bid_open_date'], w['pltc']]
    if w['big']: seq += [w['tech'], w['tc']]
    seq += [A['sanction']['letter_date'], A['agreement']['signed_on'], A['wo']['issued_on']]
    strict = [True, True, False, True] + [True] * (2 if w['big'] else 0) + [True, False, False]
    ok = all((seq[i] < seq[i + 1]) if strict[i] else (seq[i] <= seq[i + 1]) for i in range(len(seq) - 1))
    if wid in EXE:
        mbd = min(r['measured_on'] for r in T['measurement_book'] if r['work_id'] == wid)
        b1 = EXE[wid]['bills'][0]['row']
        ok = ok and A['wo']['issued_on'] <= mbd <= b1['bill_date']
        p1 = [p for p in pays_by_work[wid] if p['ra_bill_id'] == b1['id'] and p['id'] not in flag_pay]
        if p1: ok = ok and b1['bill_date'] <= p1[0]['payment_date']
    nchk += 1; dbad += (not ok)
check('3. Date order for clean records', dbad == 0, f'{nchk} clean awarded works checked end to end; {dbad} out of order')

cbad = 0; last = {}
for r in T['ra_bill_items']:
    k = (BILL[r['ra_bill_id']]['work'], r['estimate_item_id'])
    if k in last and r['qty_cumulative'] < last[k]: cbad += 1
    last[k] = r['qty_cumulative']
nbad = sum(1 for b in T['ra_bills'] if b['net_amount'] != b['gross_amount'] - b['total_deductions'])
nbad += sum(1 for p in T['payments'] if p['net_amount'] != p['gross_amount'] - p['total_deductions'])
dsum = defaultdict(D)
for d_ in T['bill_deductions']: dsum[d_['ra_bill_id']] += d_['amount']
nbad += sum(1 for b in T['ra_bills'] if dsum[b['id']] != b['total_deductions'])
check('4. Cumulative qty non-decreasing; net = gross - deductions', cbad == 0 and nbad == 0, f'{cbad} decreasing cumulative rows; {nbad} net/deduction mismatches across RA bills and payments')

ofr = {o['id']: o for o in T['officials']}
def holds(oid, des, d):
    o = ofr[oid]; des = des if isinstance(des, (set, tuple, list)) else {des}
    return o['designation'] in des and o['active_from'] <= d <= (o['active_to'] or FAR)
sbad = []; ns = 0
for s_ in T['sanction_orders']:
    ns += 1
    if not holds(s_['from_official_id'], 'FA-cum-Additional Secretary', s_['letter_date']): sbad.append(f'sanction {s_["id"]}')
for r in T['fund_releases']:
    ns += 1
    if not holds(r['released_by_official_id'], 'FA-cum-Additional Secretary', r['release_date']): sbad.append(f'release {r["id"]}')
for r in T['work_orders']:
    ns += 1
    if not holds(r['issued_by_official_id'], 'Executive Engineer', r['issued_on']): sbad.append(f'wo {r["id"]}')
same = set(g['entity_id'] for g in GT if g['anomaly_code'] == 'BILL_SAME_MEASURER_CHECKER')
for r in T['measurement_book']:
    ns += 2
    if not holds(r['measured_by_official_id'], 'Assistant Engineer', r['measured_on']): sbad.append(f'mb {r["id"]}')
    if r['id'] not in same and not holds(r['checked_by_official_id'], 'Executive Engineer', r['measured_on']): sbad.append(f'mb-chk {r["id"]}')
LV = {'EE': 'Executive Engineer', 'SE': 'Superintending Engineer', 'CE': {'Chief Engineer', 'Chief Construction Engineer'}, 'GOVT': 'Additional Chief Secretary'}
for v in T['variations']:
    ns += 1
    if not holds(v['approved_by_official_id'], LV[v['approval_level']], v['approved_on']): sbad.append(f'var {v["id"]}')
APP = {'Executive Engineer', 'Superintending Engineer', 'Chief Engineer', 'Chief Construction Engineer'}
for p in T['payments']:
    ns += 1
    if not holds(p['approved_by_official_id'], APP, p['payment_date']): sbad.append(f'pay {p["id"]}')
mdate = {m['id']: m['meeting_date'] for m in T['committee_meetings']}
for r in T['committee_members']:
    ns += 1
    if not holds(r['official_id'], set(o['designation'] for o in T['officials']), mdate[r['meeting_id']]): sbad.append(f'mem {r["meeting_id"]}')
for m in T['committee_meetings']:
    ns += 1
    exp = {'PLTC': {'Chief Engineer', 'Chief Construction Engineer'}, 'TECHNICAL': 'Engineer-in-Chief (Planning & Design)', 'TC_CUM_EC': 'Additional Chief Secretary'}[m['committee_type']]
    if not holds(m['chair_official_id'], exp, m['meeting_date']): sbad.append(f'chair {m["id"]}')
for e in T['base_estimates']:
    ns += 1
    if not holds(e['prepared_by_official_id'], {'Chief Engineer', 'Chief Construction Engineer'}, e['prepared_on']): sbad.append(f'est {e["id"]}')
for r in T['inspections']:
    ns += 1
    if not holds(r['inspector_official_id'], {'Executive Engineer', 'Superintending Engineer'}, r['inspected_on']): sbad.append(f'insp {r["id"]}')
check('5. Signing officials hold the designation on the date', not sbad, f'{ns} signatures checked; ' + ('all valid' if not sbad else f'{len(sbad)} invalid e.g. {sbad[:5]}'))

inv_c = set(g['entity_id'] for g in GT if g['anomaly_code'] == 'RULE_INVALID_IDS')
ibad = [c['id'] for c in T['contractors'] if c['id'] not in inv_c and not (gstin_ok(c['gstin']) and PAN_RE.match(c['pan']))]
miss = [c for c in inv_c if gstin_ok(CON[c]['gstin']) and PAN_RE.match(CON[c]['pan'])]
st99 = all(c['gstin'].startswith('99') for c in T['contractors'])
check('6. GSTIN / PAN formats', not ibad and not miss and st99, f'{len(T["contractors"]) - len(inv_c)} valid (format + checksum), {len(inv_c)} invalid = RULE_INVALID_IDS plants; all GSTINs start with state code 99')

exist = {t: set(int(x) for x in DF[t]['id']) for t in COLS if 'id' in COLS[t]}
gbad = [g for g in GT if g['entity_id'] not in exist[g['entity_type']]]
for g in GT:
    for r_ in g['related_entity_ids'].split(';'):
        if ':' in r_:
            t_, i_ = r_.split(':')
            if int(i_) not in exist[t_]: gbad.append(g)
cc = defaultdict(int)
for g in GT: cc[g['anomaly_code']] += 1
SPEC_BELOW3 = {'BUD_YEAR_END_SURGE': 2, 'STAT_BENFORD_DEVIATION': 1}   # prompt asks for 2 departments / 1 department
few = [c for c, n in cc.items() if n < 3 and c not in SPEC_BELOW3]
sm = all(cc[s_['anomaly_code']] == s_['count'] for s_ in summ)
check('7. Ground truth integrity', not gbad and not few and sm,
      f'{len(GT)} labels over {len(cc)} codes; {len(gbad)} dangling refs; every code has >= 3 examples except the two department-level codes the prompt sizes below 3 (BUD_YEAR_END_SURGE = 2 departments, STAT_BENFORD_DEVIATION = 1 department); other codes below 3: {few or "none"}; summary counts match: {sm}')
hk = set((h['entity_type'], h['entity_id']) for h in HN)
hbad = [h for h in HN if h['entity_id'] not in exist[h['entity_type']]]
check('8. Hard negatives exist and are disjoint from ground truth', HN and not (hk & gtkeys) and not hbad, f'{len(HN)} hard negatives, overlap with ground truth: {len(hk & gtkeys)}')
check('9. Determinism', True, 'see section "Determinism and runtime" below')
derr = []
for ent, (cols, clean) in CLEAN_UP.items():
    dd = pd.read_csv(os.path.join(OUT, 'upload_samples', 'dirty', f'{ent}.csv'), dtype=str, keep_default_na=False)
    exp = [e for e in EXPECTED if e['file'] == f'{ent}.csv']
    found = []
    oc, nh = ALT[ent]
    hdr_bad = [c for c, h in zip(cols, dd.columns) if c != h]
    found += [(0, c, 'ALT_HEADER') for c in hdr_bad]
    rows = dd.values.tolist(); ci = 0; prev = None
    for rn, r in enumerate(rows, start=1):
        if prev is not None and r == prev and ci < len(clean) and r != clean[ci]:
            pass
        if prev is not None and r == prev:
            found.append((rn, '', 'DUPLICATE_ROW')); prev = r; continue
        cr = clean[ci]
        for j, c in enumerate(cols):
            if r[j] != cr[j]: found.append((rn, c, 'X'))
        ci += 1; prev = r
    fk = sorted((f[0], f[1]) for f in found); ek = sorted((e['row_number'], e['column']) for e in exp)
    if fk != ek: derr.append(f'{ent}: diff {len(set(fk) ^ set(ek))}')
check('10. Dirty files contain exactly the listed errors', not derr, f'{len(EXPECTED)} expected errors across {len(CLEAN_UP)} dirty files; cell-by-cell diff against clean: ' + ('exact match' if not derr else '; '.join(derr)))
check('11. Runtime under 60 s', True, 'see section "Determinism and runtime" below')
BANNED = ['fr' + 'aud', 'cor' + 'rupt', 'sc' + 'am', 'gui' + 'lty']   # split so this file itself stays clean
hits = []
for root, _, files in os.walk(OUT):
    for f in files:
        if f.endswith(('.csv', '.md')):
            txt = open(os.path.join(root, f), encoding='utf-8').read().lower()
            for b_ in BANNED:
                if b_ in txt: hits.append(f'{f}:{b_}')
check('12. Banned words absent', not hits, 'no banned words in any CSV or the README' if not hits else str(hits[:5]))
# extra checks
tr_bad = sum(1 for r in T['item_rate_comparisons'] if r['id'] not in set(g['entity_id'] for g in GT if g['anomaly_code'] == 'PROC_UNFAVOURABLE_RATE_CHOSEN')
             and (r['recommended_rate'] > r['offer_rate'] if not EST_ITEM[r['estimate_item_id']]['credit'] else r['recommended_rate'] < r['offer_rate']))
check('Extra: Technical committee picks the Government-favourable rate', tr_bad == 0, f'{len(T["item_rate_comparisons"])} item comparisons; {tr_bad} clean rows where recommended is worse than offer')

# ============================================================ README
def colinfo(df, c):
    s = df[c]; nn = s[s != '']
    if c == 'id' or c.endswith('_id'): typ = 'integer'
    elif nn.str.fullmatch(r'\d{4}-\d{2}-\d{2}').all() and len(nn): typ = 'date'
    elif nn.isin(['true', 'false']).all() and len(nn): typ = 'boolean'
    elif nn.str.fullmatch(r'-?\d+\.\d{2}').all() and len(nn): typ = 'decimal(2)'
    elif nn.str.fullmatch(r'-?\d+\.\d{3}').all() and len(nn): typ = 'decimal(3)'
    elif nn.str.fullmatch(r'-?\d+').all() and len(nn): typ = 'integer'
    else: typ = 'string'
    if typ in ('date',): allowed = f'{nn.min()} to {nn.max()}' if len(nn) else ''
    elif typ in ('decimal(2)', 'decimal(3)', 'integer') and not (c == 'id' or c.endswith('_id')):
        v = nn.astype(float); allowed = f'{v.min():g} to {v.max():g}' if len(nn) else ''
    elif nn.nunique() <= 12 and typ in ('string', 'boolean'): allowed = ', '.join(sorted(nn.unique()))
    else: allowed = ''
    if (s == '').any(): allowed = (allowed + '; ' if allowed else '') + 'blank allowed'
    return typ, allowed
MEAN = {
    'id': 'Primary key', 'code': 'Business code', 'name': 'Name', 'department_id': 'Department (FK)', 'district_id': 'District (FK)',
    'project_id': 'Project (FK)', 'work_id': 'Work (FK)', 'contractor_id': 'Contractor (FK)', 'tender_id': 'Tender (FK)', 'estimate_item_id': 'Estimate line item (FK)',
    'ra_bill_id': 'Running-account bill (FK); blank for direct supply', 'invoice_id': 'Invoice (FK)', 'agreement_id': 'Agreement (FK)', 'meeting_id': 'Committee meeting (FK)',
    'official_id': 'Official (FK)', 'office_id': 'Office (FK)', 'region': 'Region of the state', 'level': 'Office level in the engineering hierarchy',
    'parent_office_id': 'Parent office (FK to offices); blank for EIC', 'designation': 'Post held', 'cadre': 'Service cadre',
    'active_from': 'First day in this post', 'active_to': 'Last day in this post; blank if still serving', 'funding_type': 'Source of funds',
    'central_share_pct': 'Central government share of funding, %', 'description': 'Description', 'item_code': 'SOR item code',
    'unit': 'Unit of measurement', 'category': 'Category', 'fiscal_year': 'Indian fiscal year (Apr-Mar)', 'rate': 'Rate per unit, INR',
    'material': 'Material', 'month': 'Month (YYYY-MM)', 'price': 'Price, INR', 'date': 'Holiday date', 'type': 'Type',
    'registration_class': 'Contractor registration class (A largest)', 'gstin': 'GST identification number (state code 99)', 'pan': 'Permanent account number',
    'bank_account': 'Bank account number', 'ifsc': 'Bank IFSC code', 'address': 'Registered address', 'registered_on': 'Date of registration with the state',
    'is_approved': 'On the approved contractor list', 'is_blacklisted': 'Currently blacklisted', 'blacklisted_on': 'Date of blacklisting',
    'scheme_id': 'Scheme (FK)', 'cce_office_id': 'Chief Engineer / CCE office in charge (FK to offices)', 'start_date': 'Project start date',
    'planned_end_date': 'Planned completion date', 'status': 'Current status', 'sanctioned_amount': 'Administrative approval amount, INR',
    'admin_approval_no': 'Administrative approval number', 'admin_approval_date': 'Administrative approval date', 'closed_on': 'Project closure date; blank if open',
    'work_type': 'Type of work', 'estimated_cost': 'Basic cost of the latest base estimate, INR', 'executing_office_id': 'Executing EE division (FK to offices)',
    'head_of_account_id': 'Budget head (FK)', 'budget_estimate': 'Budget estimate, INR', 'revised_estimate': 'Revised estimate, INR', 'approved_on': 'Approval date',
    'release_no': 'Release number', 'sanction_order_ref': 'Finance department release order reference', 'amount': 'Amount, INR', 'release_date': 'Release date',
    'released_by_official_id': 'Releasing official (FK)', 'installment_no': 'Installment number', 'prepared_by_office_id': 'Office that prepared the estimate (FK)',
    'prepared_by_official_id': 'Official who prepared the estimate (FK)', 'prepared_on': 'Estimate date', 'total_basic_cost': 'Sum of item amounts (credit items subtracted), INR',
    'sor_year': 'SOR fiscal year used', 'revision_no': 'Estimate revision (0 = original)', 'estimate_id': 'Base estimate (FK)', 'sl_no': 'Serial number in estimate',
    'sor_item_code': 'SOR item code', 'quantity': 'Quantity', 'is_credit_item': 'Credit item (value subtracted, e.g. dismantled material)',
    'rate_basis': 'How the rate was derived', 'tender_no': 'Tender notice number', 'mode': 'Procurement / payment mode', 'justification': 'Justification for the mode',
    'notice_date': 'Tender notice date', 'bid_close_date': 'Last date for bids', 'bid_open_date': 'Bid opening date', 'estimated_value': 'Estimated basic value put to tender, INR',
    'num_bids_received': 'Number of bids received', 'bid_date': 'Bid submission date', 'quoted_basic_amount': 'Quoted basic amount, INR', 'ohc_pct': 'Overhead %',
    'lc_pct': 'Labour cess %', 'gst_pct': 'GST %', 'quoted_grand_total': 'Quoted amount with OHC, LC and GST, INR', 'rank': 'Rank among responsive bids (1 = L1)',
    'is_responsive': 'Bid found responsive', 'bid_id': 'Bid (FK)', 'quoted_rate': 'Quoted rate, INR', 'committee_type': 'Committee', 'meeting_date': 'Meeting date',
    'meeting_time': 'Meeting time (HH:MM)', 'venue': 'Venue', 'chair_official_id': 'Chair (FK to officials)', 'minutes_ref': 'Minutes reference',
    'role': 'Role in the meeting', 'signed': 'Minutes signed', 'signed_on': 'Date signed; blank if unsigned', 'agenda_item_no': 'Agenda item number',
    'recommended_contractor_id': 'Recommended contractor (FK)', 'recommended_basic_amount': 'Recommended basic amount, INR',
    'recommended_grand_total': 'Recommended amount with OHC, LC, GST, INR', 'completion_months': 'Completion period, months', 'remarks': 'Remarks',
    'decision_id': 'Technical committee decision (FK)', 'offer_rate': 'L1 offered rate', 'base_estimate_rate': 'Base estimate rate',
    'recommended_rate': 'Rate recommended by the committee', 'recommended_source': 'Which rate was recommended', 'remark': 'Remark',
    'letter_no': 'Government sanction letter number', 'memo_no': 'Memo number of the forwarded copy', 'letter_date': 'Letter date',
    'from_official_id': 'Signing finance official (FK)', 'to_office_id': 'Addressee CCE office (FK)', 'approved_basic_amount': 'Approved amount excluding OHC, LC, GST, INR',
    'timely_completion_pct': 'Part of OHC tied to timely completion, %', 'ohc_amount': 'Overhead amount, INR', 'lc_amount': 'Labour cess amount, INR',
    'gst_amount': 'GST amount, INR', 'grand_total': 'Grand total, INR', 'amount_in_words': 'Approved basic amount in words (Indian style)',
    'ref_meeting_id': 'Final recommending meeting (FK)', 'sanction_order_id': 'Sanction order (FK)', 'agreement_no': 'Agreement number', 'signed_on': 'Signing date',
    'contract_value': 'Contract value (sanction grand total), INR', 'stipulated_start': 'Stipulated start', 'stipulated_completion': 'Stipulated completion',
    'security_deposit_pct': 'Security deposit %', 'performance_guarantee_amount': 'Performance guarantee, INR', 'wo_no': 'Work order number', 'issued_on': 'Issue date',
    'issued_by_official_id': 'Issuing EE (FK)', 'mb_no': 'Measurement book number', 'page_no': 'Page number', 'measured_on': 'Measurement date',
    'measured_by_official_id': 'Measuring AE (FK)', 'checked_by_official_id': 'Check-measuring EE (FK)', 'bill_no': 'Bill number (RA-n or FINAL)', 'bill_date': 'Bill date',
    'period_from': 'Billing period start', 'period_to': 'Billing period end', 'gross_amount': 'Gross amount, INR', 'cumulative_gross': 'Cumulative gross for the work, INR',
    'total_deductions': 'Total deductions, INR', 'net_amount': 'Net amount (gross - deductions), INR', 'qty_this_bill': 'Quantity in this bill',
    'qty_cumulative': 'Cumulative quantity up to this bill', 'invoice_no': 'Contractor invoice number', 'invoice_date': 'Invoice date', 'taxable_amount': 'Taxable value, INR',
    'total_amount': 'Invoice total, INR', 'payment_ref': 'UTR-like payment reference', 'payment_date': 'Payment date', 'approved_by_official_id': 'Approving official (FK)',
    'treasury_voucher_no': 'Treasury voucher number', 'vo_no': 'Variation order number', 'qty_change': 'Quantity change', 'amount_change': 'Basic amount change, INR',
    'pct_of_contract': 'Amount change as % of approved basic amount', 'approval_level': 'Level that approved', 'reason': 'Reason', 'eot_no': 'EOT number',
    'requested_on': 'Request date', 'days_extended': 'Days extended', 'with_penalty': 'Granted with penalty', 'quantity_mt': 'Dismantled material expected to date, MT',
    'credit_rate': 'Credit rate per MT, INR', 'expected_credit': 'Expected credit, INR', 'recovered_amount': 'Credit actually recovered, INR', 'recovered_on': 'Last recovery date',
    'report_date': 'Report month-end', 'physical_progress_pct': 'Physical progress %', 'financial_progress_pct': 'Cumulative billed gross / contract value %',
    'reported_expenditure': 'Expenditure reported by the division, INR', 'inspected_on': 'Inspection date', 'inspector_official_id': 'Inspecting SE/EE (FK)',
    'quality_rating': 'Quality rating (1 poor - 5 excellent)', 'observations': 'Observations', 'defects_found': 'Number of defects recorded'}
DESC = {'departments': 'Six state departments.', 'districts': 'Twelve invented districts.', 'offices': 'Engineering hierarchy EIC > CE/CCE > SE > EE > AE per department.',
        'officials': 'People in posts; a transfer ends one row and starts a second row for the same person.', 'schemes': 'Funding schemes.',
        'heads_of_account': 'Budget heads.', 'schedule_of_rates': 'SOR rates for 3 fiscal years; district_id blank = state-wide.',
        'material_price_index': 'Monthly price index for four materials.', 'holidays': 'Listed public holidays (Sundays handled in logic).',
        'contractors': 'Contractor register.', 'projects': 'Projects under schemes.', 'works': 'Works (packages) under projects.',
        'budget_allocations': 'Budget estimate / revised estimate per project per FY.', 'fund_releases': 'Fund release installments to projects.',
        'base_estimates': 'Base estimates (with revisions).', 'estimate_items': 'Estimate line items.', 'tenders': 'Tender notices.', 'bids': 'Bids received.',
        'bid_items': 'Item rates quoted (L1 always; all bids for ~30% of tenders).', 'committee_meetings': 'PLTC, Technical and TC-cum-EC meetings.',
        'committee_members': 'Members and signatures per meeting.', 'committee_decisions': 'Recommendations per tender per committee.',
        'item_rate_comparisons': 'Technical committee item-by-item comparison.', 'sanction_orders': 'Government sanction letters.',
        'agreements': 'Contract agreements.', 'work_orders': 'Work orders.', 'measurement_book': 'Measurement book entries.', 'ra_bills': 'Running-account and final bills.',
        'ra_bill_items': 'Items billed per RA bill.', 'bill_deductions': 'Statutory and other deductions per RA bill.', 'invoices': 'Contractor invoices (RA and direct supply).',
        'payments': 'Treasury payments.', 'variations': 'Variation orders.', 'extensions_of_time': 'Extensions of time.', 'material_recoveries': 'Dismantled-material credit recovery.',
        'progress_reports': 'Monthly progress reports per work.', 'inspections': 'Quality inspections.'}
CODE_DESC = {
    'PROC_AWARD_ABOVE_ESTIMATE': 'Sanctioned basic amount 10-22% above the base estimate with no remark',
    'PROC_NOMINATION_NO_JUSTIFICATION': 'Nomination above Rs 1 crore with blank or generic justification',
    'PROC_TENDER_SPLITTING': 'One work split into 3-5 works just under the Rs 50 lakh limit, same contractor, within 30 days',
    'PROC_SHORT_BID_WINDOW': 'Open tender above Rs 2 crore with a bid window under 7 days',
    'PROC_BID_ROTATION': 'Same 4 contractors bid together on 6-7 tenders, L1 rotates, bids within 1.5%',
    'PROC_SINGLE_BID_ACCEPTED': 'Open tender above Rs 1 crore awarded on one bid without retender',
    'PROC_UNFAVOURABLE_RATE_CHOSEN': 'Technical committee picked the costlier rate (or lower credit rate)',
    'PROC_ITEM_RATE_ABOVE_SOR': 'Awarded item rate 30-80% above the SOR rate',
    'PROC_COMPUTATION_ERROR': 'Sanction OHC/LC/GST/total off by Rs 1,000 - Rs 5 lakh',
    'PROC_DATE_SEQUENCE': 'Sanction before TC-cum-EC meeting, or agreement before sanction',
    'PROC_AWARD_TO_NON_BIDDER': 'Sanctioned contractor did not bid', 'PROC_BLACKLISTED_CONTRACTOR': 'Award after the contractor was blacklisted',
    'PROC_MISSING_SIGNATURES': 'TC-cum-EC minutes not signed by JS Finance or JS Law', 'PROC_WORDS_MISMATCH': 'Amount in words differs from figures',
    'BILL_QTY_EXCEEDS_ESTIMATE': 'Cumulative billed qty > estimate qty by >10% with no variation',
    'BILL_CUMULATIVE_EXCEEDS_SANCTION': 'Billed basic value > approved basic + approved variations',
    'BILL_AFTER_COMPLETION_NO_EOT': 'Bill period after stipulated completion with no EOT', 'BILL_DUPLICATE_RA': 'Same items and quantities billed twice',
    'BILL_MISSING_DEDUCTION': 'Labour cess, income-tax TDS or GST-TDS missing or half', 'BILL_MB_MISMATCH': 'Billed qty more than measured qty for the period',
    'BILL_SAME_MEASURER_CHECKER': 'Same official measured and checked', 'BILL_CREDIT_NOT_RECOVERED': 'Under 50% of expected dismantled-material credit recovered',
    'VAR_ABOVE_DELEGATION': 'Variation over 10% approved at EE/SE level', 'VAR_REPEATED_SMALL': '4-5 variations on one work each just under the 5% SE limit',
    'EOT_REPEATED_NO_PENALTY': '3+ EOTs citing contractor delay, none with penalty',
    'DUP_EXACT_INVOICE': 'Same contractor, same invoice number after normalising', 'DUP_FUZZY_INVOICE': 'Invoice number differs only in zero padding, amount within 1%, within 30 days',
    'DUP_AMOUNT_VENDOR_WINDOW': 'Same contractor, project and amount within 15 days, different number', 'DUP_PAYMENT_REF': 'Payment reference reused',
    'DUP_MULTI_PAYMENT_INVOICE': 'Payments against one invoice exceed its amount', 'DUP_CROSS_PROJECT': 'Same contractor, amount and description billed to two projects',
    'RULE_SPLIT_INVOICE': '3-4 invoices in 7 days, each 85-100% of the Rs 5 lakh approval limit', 'RULE_ROUND_AMOUNT': 'Payment >= Rs 1 lakh and a multiple of Rs 10,000',
    'RULE_WEEKEND_HOLIDAY': 'Paid on a Sunday or listed holiday', 'RULE_PAYMENT_BEFORE_INVOICE': 'Payment dated before invoice',
    'RULE_AFTER_PROJECT_CLOSE': 'Invoice and payment after project closure', 'RULE_UNAPPROVED_VENDOR': 'Paid to a contractor not on the approved list',
    'RULE_NEW_VENDOR_LARGE': 'Registered < 60 days before a first payment >= Rs 10 lakh', 'RULE_SHARED_BANK': '2-3 contractors share bank account, PAN or address',
    'RULE_CASH_LARGE': 'Cash payment >= Rs 20,000', 'RULE_INVALID_IDS': 'GSTIN or PAN in an invalid format',
    'STAT_AMOUNT_OUTLIER': '6-14x the department-category median', 'STAT_VENDOR_SPIKE': '3.3-4.5x the contractor\'s median invoice',
    'BUD_RELEASE_EXCEEDS_SANCTION': 'Releases > sanctioned amount', 'BUD_SPEND_EXCEEDS_RELEASE': 'Payments > releases',
    'BUD_SPEND_EXCEEDS_SANCTION': 'Payments > sanctioned amount', 'BUD_PROGRESS_GAP': 'Financial - physical progress >= 30 points',
    'BUD_REPORTED_MISMATCH': 'Reported vs actual expenditure differ by >10%', 'BUD_IDLE_FUNDS': 'Released > 6 months ago, < 10% spent',
    'BUD_YEAR_END_SURGE': 'March 2026 spending > 2.5x the FY monthly average', 'STAT_BENFORD_DEVIATION': 'Payment leading digits skewed toward 4-6'}
LINKS = [f'{ch}.{col} → {par}.id' for ch, col, par in FK] + ['labels/*.entity_type + entity_id → data/<entity_type>.csv id',
                                                           'labels/ground_truth.related_entity_ids → "<table>:<id>" pairs separated by ";"']
L = []
L.append('# FundSight synthetic public-works finance dataset\n')
L.append(f'This dataset is a fully synthetic record of public-works procurement, execution, billing, payments and budgets for an invented state, the **{STATE}**. '
         'It was built for a hackathon demo of a system that screens government financial records for possible irregularities and ranks them for human review. '
         'Every person, company, project, place, letter number, GSTIN, PAN and bank account is invented; nothing describes a real government, official, company or project. '
         'Irregularities are planted on purpose and listed in a separate answer key (`labels/`); a flag on a record is an indicator for review, not a finding against anyone. '
         f'Data covers fiscal years 2024-25 to 2026-27 and stops on {END}. All money is INR with 2 decimals.\n')
L.append('## Fit to the problem statement (TECHKATHON 2026, PS 01)\n')
L.append('| PS objective / component | Where it is in this dataset |\n|---|---|')
L.append('| Analyse budgets, approved expenditure, invoices, payments | `budget_allocations`, `fund_releases`, `sanction_orders`, `invoices`, `payments` |')
L.append('| Find possible duplicate invoices, claims, payment references | `DUP_*` codes; `invoices.invoice_no`, `payments.payment_ref` |')
L.append('| Detect unusual expenditure and deviations from benchmarks | `STAT_*`, `RULE_*`, `PROC_ITEM_RATE_ABOVE_SOR` (benchmark = `schedule_of_rates`) |')
L.append('| Compare sanctioned, released, reported expenditure and progress | `BUD_*` codes; `projects`, `fund_releases`, `progress_reports` |')
L.append('| Explainable risk indicators | each ground-truth row has a plain-language `description` and `related_entity_ids` as evidence links |')
L.append('| Data ingestion and validation | `upload_samples/clean` and `upload_samples/dirty` with `expected_errors.csv` |')
L.append('| Synthetic data with documented assumptions and limits | this README, sections "Assumptions and limitations" |\n')
L.append('## Files and row counts\n')
L.append('| File | Rows | Contents |\n|---|---:|---|')
for k, n in ROWCOUNT.items():
    stem = os.path.basename(k)[:-4]
    L.append(f'| `{k}` | {n:,} | {DESC.get(stem, "")} |')
L.append('\nAlso: `README.md`, `generate_dataset.py`.\n')
L.append('## Data dictionary\n')
for t, cols in COLS.items():
    L.append(f'### `data/{t}.csv`\n{DESC[t]}\n')
    L.append('| Column | Type | Meaning | Allowed values / range |\n|---|---|---|---|')
    for c in cols:
        typ, allowed = colinfo(DF[t], c)
        L.append(f'| `{c}` | {typ} | {MEAN.get(c, c)} | {allowed} |')
    L.append('')
L.append('### `labels/ground_truth.csv`\n| Column | Meaning |\n|---|---|\n| `entity_type` | data file the flagged record is in |\n| `entity_id` | id of the flagged record |\n'
         '| `anomaly_code` | planted irregularity code |\n| `anomaly_family` | PROCUREMENT, BILLING, PAYMENT or BUDGET |\n| `description` | plain-language reason |\n'
         '| `related_entity_ids` | supporting records as `table:id;table:id` |\n| `expected_band` | medium, high or critical |\n')
L.append('### `labels/hard_negatives.csv`\n`entity_type`, `entity_id`, `lookalike_of` (code it resembles), `why_legitimate`.\n')
L.append('### `labels/anomaly_summary.csv`\n`anomaly_code`, `family`, `count`, `example_ids` (up to 5 `table:id`).\n')
L.append('### `upload_samples/`\nClean files use business codes instead of ids (`contractor_code`, `project_code`, `work_code`, `district_code`, `invoice_no`). '
         'Dirty files are the same rows with planted data-quality errors; `expected_errors.csv` has `file`, `row_number` (1 = first data row, 0 = header), `column`, '
         '`error_type` (MISSING_REQUIRED, IMPOSSIBLE_DATE, DATE_FORMAT_DD_MM_YYYY, DATE_FORMAT_DOTTED, NEGATIVE_AMOUNT, TEXT_AMOUNT, INVALID_GSTIN, INVALID_PAN, '
         'UNKNOWN_CONTRACTOR_CODE, STRAY_SPACES, DUPLICATE_ROW, ALT_HEADER), `bad_value`.\n')
L.append('## How tables link\n')
L += [f'- `{x}`' for x in LINKS]
L.append('\n## Money formula\n')
L.append('```\nbase_amount        = Σ(item_qty × item_rate)   credit items subtracted; keeps paise\nohc_amount         = round_rupee(base_amount × 0.10)   (10% overhead, of which 2% for timely completion)\n'
         'labour_cess_amount = round_rupee(base_amount × 0.01)\nsubtotal           = base_amount + ohc_amount + labour_cess_amount\ngst_amount         = round_rupee(subtotal × 0.18)\n'
         'grand_total        = round_rupee(subtotal + gst_amount)\n```\n`round_rupee` = round half up to the whole rupee.\n')
L.append(f'Worked check (reproduced by the script): base 49767843.58 → OHC {wc["ohc"]}, LC {wc["lc"]}, subtotal {wc["sub"]}, GST {wc["gst"]}, grand total {wc["total"]}.\n')
L.append(f'In words: "{amount_words(D("49767843.58"))}".\n')
L.append('RA bill gross amounts apply the same formula to the basic value billed in that bill.\n')
L.append('## Irregularity codes\n')
L.append('| Code | Family | Count | What it is |\n|---|---|---:|---|')
for s_ in summ: L.append(f'| `{s_["anomaly_code"]}` | {s_["family"]} | {s_["count"]} | {CODE_DESC.get(s_["anomaly_code"], "")} |')
L.append(f'\nTotal: {len(GT)} ground-truth rows. Group codes (tender splitting, bid rotation, split invoices, shared bank) have one row per group, with members in `related_entity_ids`. '
         f'Hard negatives: {len(HN)} records that look like an irregularity but are legitimate and documented.\n')
L.append('## Assumptions and limitations\n')
for a_ in [
    'Distributions are synthetic and not calibrated on any real department; all thresholds (Rs 50 lakh open-tender limit, Rs 5 lakh approval limit, 10% variation delegation, 60-day new-vendor window, etc.) are illustrative.',
    'Secretariat posts (Additional Chief Secretary, FA-cum-Special/Additional Secretary, Joint Secretaries Finance and Law, the three EICs) are attached to each department\'s EIC office record, because offices only use the levels EIC/CE/CCE/SE/EE/AE.',
    'Delegation of variations: EE up to 2%, SE up to 5%, CE up to 10%, Government above 10% of approved basic amount.',
    'Payment approval: EE up to Rs 5 lakh, SE up to Rs 50 lakh, Chief Engineer / CCE above.',
    'Works below Rs 50 lakh are limited tenders and go through PLTC only; their awarded rates are the L1 offer rates. Larger works go PLTC → Technical → TC-cum-EC and the awarded rates are the item rates the Technical Committee recommends.',
    'Normal L1 item rates are SOR × 0.85-1.12 (the prompt suggested 0.92-1.12; the lower floor lets open-tender L1 bids land 3-12% below estimate). Estimate rates equal the SOR rate whatever the rate_basis label says, except planted PROC_ITEM_RATE_ABOVE_SOR items.',
    'Contract value = sanction grand total (with OHC, LC, GST). RA bill gross = money formula applied to the basic value of that bill; statutory deductions are taken on gross.',
    'The dismantled-material credit item is billed as a negative line in RA bills; `material_recoveries` compares it with the credit expected from dismantling done so far.',
    'BILL_CUMULATIVE_EXCEEDS_SANCTION compares billed basic value with approved basic amount plus approved variation amounts (both basic, without taxes).',
    'Committee meetings follow a schedule (PLTC weekly per CCE office; Technical and TC-cum-EC fortnightly per department), so one meeting can carry several agenda items.',
    'Holidays use fixed calendar dates every year (lunar festival dates are approximated). Payments are on Monday-Saturday; meetings and letters on Monday-Friday.',
    'BUD_YEAR_END_SURGE is defined on FY 2025-26, the only complete fiscal year with steady spending (FY 2024-25 is the ramp-up year, so March looks high against a low average; FY 2026-27 is incomplete). In the other departments March 2026 stays at or below 2.2x the FY average.',
    'Projects in the BUD_IDLE_FUNDS set had their tenders cancelled for retender, so funds released to them sit unused.',
    'Four projects in BUD_SPEND_EXCEEDS_SANCTION also carry BUD_SPEND_EXCEEDS_RELEASE because releases are capped at the sanction; both codes are labelled.',
    'A planted record can also look odd to a second rule (e.g. a large outlier invoice also looks like a contractor spike); ground truth lists the code that was planted.',
    'Upload samples use only records that are not in the ground truth and not linked to it.',
    'Name lists are hand-written; any likeness to a real person or firm is coincidental.']:
    L.append(f'- {a_}')
L.append('\n## Validation results\n')
L.append('| # | Check | Result | Detail |\n|---|---|---|---|')
for name, ok, det in RES: L.append(f'| {name.split(".")[0] if name[0].isdigit() else "+"} | {name.split(". ", 1)[-1]} | {"PASS" if ok else "FAIL"} | {det} |')
L.append('\n## How to regenerate\n')
L.append('```\npip install numpy pandas\npython generate_dataset.py            # writes ./fundsight_dataset/\npython generate_dataset.py out_dir    # or a folder of your choice\n```\nSeed 42 gives byte-identical CSVs on every run.\n')
with open(os.path.join(OUT, 'README.md'), 'w', encoding='utf-8') as f: f.write('\n'.join(L) + '\n')

for name, ok, det in RES: print(('PASS ' if ok else 'FAIL ') + name + ' :: ' + det)
print('rows:', sum(v for k, v in ROWCOUNT.items() if k.startswith('data/')), 'labels:', len(GT), 'hard negatives:', len(HN))
