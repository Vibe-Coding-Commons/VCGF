# SPDX-FileCopyrightText: 2026 Eng. Hamada Sami
# SPDX-License-Identifier: Apache-2.0
# VCGF — Vibe Coding Governance Framework · Revision 4.0.1 evidence tool
# Authored logic and content for Revision 4.0 (merges, corrections, references, generated tables).
import re, json, collections, hashlib
import auth_blocks as B
from auth_blocks import header, patch_master_section, pre, post, new_section_head, patch_glossary, AUTHNUM

HEAD = re.compile(r'^(#{1,6}) (.*)$')
SEP = re.compile(r'^:?-{3,}:?$')

def cells(line):
    return [c.strip() for c in line.strip().strip('|').split('|')]

def parse_range(L, a, b):
    """Return anchors, list of tables (header, rows[(n,cells)]), paragraphs [(n,text)] in order."""
    anchors, tables, paras = [], [], []
    prev_table = False
    for n in range(a, b+1):
        l = L[n-1]
        if l.startswith('<a id='): anchors.append(l); prev_table = False; continue
        if l.startswith('<!--') or HEAD.match(l): prev_table = False; continue
        if l.startswith('|'):
            c = cells(l)
            if all(SEP.match(x) for x in c): continue
            if not prev_table: tables.append(dict(header=c, rows=[]))
            else: tables[-1]['rows'].append((n, c))
            prev_table = True; continue
        prev_table = False
        if l.strip(): paras.append((n, l))
    return anchors, tables, paras

def row(n, cs):
    return '\x01%d\x01| %s |' % (n, ' | '.join(cs))
def para(n, t):
    return '\x01%d\x01%s' % (n, t)
def P(lst):
    out = []
    for n, t in lst:
        out += [para(n, t), '']
    return out

def hdr(cs):
    return ['| ' + ' | '.join(cs) + ' |', '|' + '|'.join([' --- ']*len(cs)) + '|']

# ---------------------------------------------------------------- merge generators
def g_31(r4n, L):
    an, t1, p1 = parse_range(L, 647, 657); an2, t2, p2 = parse_range(L, 660, 670)
    out = an + an2 + ['### %s أسئلة كاشفة للفجوات ومخاطر العمليات' % r4n, '',
        B.MERGE_NOTE % ('3.1 و3.2'), '']
    out += hdr(['#', 'السؤال الفاصل', 'ما قد يفوت الفريق أو أثر الخطأ', 'المعرّض للأثر', 'الإجراء والوجهة في الخطة'])
    k = 0
    for n, c in t1[0]['rows']:
        k += 1; out.append(row(n, ['GQ-%02d' % k] + c))
    for n, c in t2[0]['rows']:
        k += 1; out.append(row(n, ['GQ-%02d' % k, c[0], c[1], 'مالك المجال في ⟦a:accept⟧', c[2]]))
    out += ['', para(657, p1[0][1] + ' ' + p2[0][1]), '']
    return out

def g_48(r4n, L):
    an, t1, p1 = parse_range(L, 748, 757); an2, t2, p2 = parse_range(L, 760, 770)
    out = an + an2 + ['### %s حدود الفرض والإثبات في الملاحق: أين يُحجب الأثر وأين يُرصد فقط' % r4n, '',
        B.MERGE_NOTE % ('4.5 و4.6'), '']
    out += P(p2) + ['']
    out += hdr(['نقطة المراقبة أو موضع التحكم', 'ما يمكن التحقق منه أو القرار القابل للتحقق في نطاقه', 'حدود الادعاء والشاهد'])
    for n, c in t1[0]['rows'] + t2[0]['rows']: out.append(row(n, c))
    out += ['', B.ENFORCE_TAIL, '']
    return out

def g_158(r4n, L):
    an, t1, p1 = parse_range(L, 4872, 4888); an2, t2, p2 = parse_range(L, 4891, 4903)
    owners = {4897: 'U12-full وU24-full وU27 (مشتق من 14.12.2)', 4898: 'U11-full وU13-full وU44-full (مشتق من 14.12.2)',
              4899: 'U27 وU13-full وU11-full (مشتق من 14.12.2)', 4900: 'U24-full وU49-full وU35-core (مشتق من 14.12.2)',
              4901: 'U49-full وU35-core وU44-full (مشتق من 14.12.2)'}
    out = an + an2 + ['### %s مواضع الملاحق في سجل U وأثرها على الأولوية والجهد' % r4n, '', B.MERGE_NOTE % ('15.5 و15.6'), '']
    out += P(p1[:1]) + [''] + P(p2[:1]) + ['']
    out += hdr(['المجال أو الوظيفة', 'المستفيد والمشكلة أو ما يعالجه العمل', 'موضع التنفيذ', 'الأولوية والجهد', 'المخرج أو الاعتماديات وأول تسليم قابل للفحص'])
    for n, c in t1[0]['rows']: out.append(row(n, c))
    for n, c in t2[0]['rows']: out.append(row(n, [c[0], c[1], owners[n], c[2], c[3]]))
    out += [''] + P(p1[1:]) + P(p2[1:]) + ['', B.U49_NOTE_158, '']
    return out

def g_184(r4n, L):
    an, t1, p1 = parse_range(L, 5402, 5424); an2, t2, p2 = parse_range(L, 5427, 5439)
    sub = r4n
    out = an + an2 + ['### %s مؤشرات قبول الملاحق وسجل مخاطرها R21–R30' % r4n, '', B.MERGE_NOTE % ('18.4 و18.5'), '']
    out += P(p2[:1]) + ['']
    out += ['#### %s.1 مؤشرات القبول' % sub, '']
    out += hdr(t1[0]['header'])
    for n, c in t1[0]['rows']: out.append(row(n, c))
    out += [''] + P(p1) + ['']
    out += ['#### %s.2 سجل مخاطر الملاحق' % sub, '', B.RISK_NOTE, '']
    out += hdr(['#', 'الخطر', 'السبب أو القياس وفاصل القرار', 'الإجراء والمسؤول', 'الصلة بسجل 18.2'])
    k = 20
    rel = B.RISK_REL
    for n, c in t1[1]['rows'] + t2[0]['rows']:
        k += 1; out.append(row(n, ['R%d' % k, c[0], c[1], c[2], rel.get(k, '—')]))
    out += [''] + P(p2[1:]) + ['']
    return out

def g_191(r4n, L):
    an, t1, p1 = parse_range(L, 5500, 5515); an2, t2, p2 = parse_range(L, 5545, 5555)
    nr = len(t1[0]['rows']) + len(t2[0]['rows'])
    out = an + an2 + ['### %s قرارات حسم التداخل والتعارض عند اعتماد الملاحق DR-01–DR-%02d' % (r4n, nr), '', B.MERGE_NOTE % ('19.2 و19.4'), '']
    out += hdr(['#', 'موضع التداخل أو الالتباس', 'القرار الملزم', 'اختبار الحد أو الحالة الفاصلة'])
    k = 0
    for n, c in t1[0]['rows'] + t2[0]['rows']:
        k += 1; out.append(row(n, ['DR-%02d' % k] + c))
    out += [''] + P(p1) + ['', B.DR_TAIL, '']
    return out

def g_206(r4n, L):
    an, t1, p1 = parse_range(L, 5617, 5627); an2, t2, p2 = parse_range(L, 5630, 5640)
    out = an + an2 + ['### %s إجراءات البدء للملاحق داخل W00' % r4n, '', B.MERGE_NOTE % ('20.2 و20.3'), '',
                      '#### %s.1 المسار التنفيذي بالترتيب' % r4n, '']
    out += P(p1) + ['', '#### %s.2 مهام العمليات حسب الدور' % r4n, '']
    out += P(p2) + ['']
    return out

def g_164(r4n, L):
    an, t1, p1 = parse_range(L, 5017, 5028); an2, t2, p2 = parse_range(L, 5031, 5046)
    out = an + an2 + ['### %s عقود التوسعة والعمليات والترحيل دون كسر التوافق' % r4n, '', B.MERGE_NOTE % ('16.4 و16.4.1'), '']
    out += P(p2[:1]) + ['']
    out += hdr(['الكيان أو العقد', 'الحقول أو أقل بيانات لازمة', 'أين تُختبر الحدود أو فحص التعارض وإعادة الطلب'])
    for n, c in t1[0]['rows'] + t2[0]['rows']: out.append(row(n, c))
    out += [''] + P(p1) + P(p2[1:]) + ['']
    return out

def g_235(r4n, L):
    an, t1, p1 = parse_range(L, 7029, 7044); an2, t2, p2 = parse_range(L, 7046, 7063)
    out = an + an2 + ['### %s قبول الوظيفة في المنصة المستفيدة: الشروط العامة وشروط العمليات' % r4n, '', B.MERGE_NOTE % ('23.2.1 و23.2.1.1'), '']
    out += P(p1) + P(p2[:1]) + ['']
    out += hdr(['النطاق أو ما يوجد في التغيير', 'شرط الدخول والدليل الأدنى', 'ما يثبت القبول', 'ما يوقف الادعاء أو الأثر', 'مسؤول الحسم'])
    for n, c in t1[0]['rows']: out.append(row(n, [c[0], c[1], 'الدليل الأدنى في العمود السابق مكتملًا لكل فرع منطبق', c[2], c[3]]))
    for n, c in t2[0]['rows']: out.append(row(n, c))
    out += [''] + P(p2[1:]) + ['']
    return out

MERGES = [
    dict(first=647, parts=[(647, 672)], r3nums=['3.1', '3.2'], gen=g_31),
    dict(first=748, parts=[(748, 772)], r3nums=['4.5', '4.6'], gen=g_48),
    dict(first=4872, parts=[(4872, 4905)], r3nums=['15.5', '15.6'], gen=g_158),
    dict(first=5017, parts=[(5017, 5048)], r3nums=['16.4', '16.4.1'], gen=g_164),
    dict(first=5402, parts=[(5402, 5441)], r3nums=['18.4', '18.5'], gen=g_184),
    dict(first=5500, parts=[(5500, 5516), (5545, 5557)], r3nums=['19.2', '19.4'], gen=g_191),
    dict(first=5617, parts=[(5617, 5642)], r3nums=['20.2', '20.3'], gen=g_206),
    dict(first=7029, parts=[(7029, 7065)], r3nums=['23.2.1', '23.2.1.1'], gen=g_235),
]

# ---------------------------------------------------------------- corrections
PATHS = [(r'tests/integration/', 'tests/scenarios/'), (r'tests/unit/', 'tests/contracts/'),
         (r'tests/ui/', 'tests/adaptive/'), (r'tests/performance/', 'tests/benchmarks/')]
TABLE_U4X_SKIP = {6974, 6978, 6979} | set(range(7008, 7016))
LINE_EDITS = {
    16: [('تجمع الخطة **322 مرجعًا محليًا**', 'تجمع الخطة **322 مرجعًا محليًا**')],
    30: [('وكيفية استعادة المصادر الستة', 'وكيفية استعادة كل مصدر')],
    28: [('48 ميزة و69 حزمة قائمة في الخطة', '49 ميزة و%s حزمة قائمة في الخطة' % B.WP_COUNT_TOKEN)],
    49: [('**النسخة النافذة لهذه الخطة هي Revision 3.0.**', '**النسخة النافذة لهذه الخطة هي Revision 4.0.**'),
         ('تتقدم قرارات الدمج في 0 و19، ثم سجل U ومصفوفة 22.2 واشتراطات 23 كاملة', 'تتقدم قرارات الدمج في 0 و19، ثم سجل U ومصفوفات 22 واشتراطات 23 كاملة')],
    51: [('ويبيّن [24.5.2](#op-preserve) كيفية استعادة مراجعة 3.0 قبل دمج حوكمة العمليات وملحقها كاملين.',
          'ويبيّن [سجل الحفظ](#op-preserve) كيفية استعادة Revision 3.0 وكل ملحق بايتيًا من الأرشيف.'),
         ('يحفظ 24.6 الصيغ السابقة لأغراض التتبّع فقط.', 'تُحفظ الصيغ السابقة في الأرشيف لأغراض التتبّع فقط.')],
    529: [('| البيان | تصنيفه في R3 | إجراء W00 |', '| البيان | تصنيفه في هذه الوثيقة | إجراء W00 |')],
    538: [('خارج نطاق تحرير R3.', 'خارج نطاق تحرير الوثيقة، ونتائج التحقق الساكن الذي أجرته Revision 4.0 و4.0.1 مسجلة في 24.')],
    2170: [('سلّم لـ U26 وU42 قائمة الأثر', 'سلّم لـ U26 وU43-full قائمة الأثر (ولـ U42 بعد اعتماد RFC)')],
    2248: [('يفحص U15 وU41 مسار الوظيفة', 'يفحص U15 وU49-full مسار الوظيفة')],
    2432: [('**اعتماد R3.**', '**اعتماد الملحق.**'), ('وU24-full وU41 التوسع والتحقق', 'وU24-full وU49-full التوسع والتحقق')],
    2906: [('**اعتماد R3.**', '**اعتماد الملحق.**')],
    3789: [('إلى U24 وU41 مع A05–A09', 'إلى U24 وU49-full مع A05–A09')],
    4293: [('يعتمد U42 الأثر والمجموعة الحرجة.', 'يعتمد U26 وU43-full الأثر والمجموعة الحرجة (وU42 بعد اعتماد RFC).')],
    4886: [('U17 وU35 وU42 وU43 وU45', 'U17 وU35 وU43 وU45 (وU42 بعد RFC)')],
    5421: [('يعيد U42 فحص المتأثر والحرج', 'يعيد U43-full وU26 فحص المتأثر والحرج')],
    5502: [('| مصدر التداخل | القرار الملزم في R3 | اختبار الحد |', '| مصدر التداخل | القرار الملزم | اختبار الحد |')],
    5866: [('| U17 وU35 وU42 وU43 |', '| U17 وU35 وU43 |')],
    6173: [('ويستلم U41 بعد U15 وU24-full. يختبر U41 اختيار', 'ويستلم U49-full بعد U15 وU24-full. يختبر U49-full اختيار')],
    6978: [('| U24-full ثم U41 |', '| U24-full ثم U41 (بحثي، بعد RFC فقط) |')],
    6979: [('| U26 وU42 وU43-full وU44-full |', '| U26 وU43-full وU44-full، وU42 بعد RFC |')],
    6986: [('ثم تجمع U41 وU42 وU43 وU44 النتائج', 'ثم تجمع U49-full وU43 وU44 النتائج (وU41 وU42 بعد اعتمادهما بـ RFC)')],
    5762: [('صفوف المصفوفة الأصلية بعمود يحدّد أثر الملاحق.', 'المصفوفة الأصلية بجدول يحدّد أثر الملاحق على كل بند في ⟦a:ulink⟧.')],
    7120: [('رقم مراجعة هذه الوثيقة 3.0 مستقل', 'رقم مراجعة هذه الوثيقة 4.0.1 مستقل')],
    7160: [('> اعتمد Revision 3.0،', '> اعتمد Revision 4.0،')],
    7162: [('يُحتفظ بالنموذج القديم في 24.6 حتى يمكن تتبع الفرق في قرار التشغيل.', 'يُحتفظ بالنموذج القديم في الأرشيف حتى يمكن تتبع الفرق في قرار التشغيل.')],
    7193: [('"document_revision": "3.0"', '"document_revision": "4.0"')],
    7322: [('"source_revision": "3.0"', '"source_revision": "4.0"')],
}
import r401
LINE_EDITS[6173] = r401.LINE_EDITS[6173]
for _k, _v in r401.LINE_EDITS.items():
    if _k != 6173: LINE_EDITS[_k] = LINE_EDITS.get(_k, []) + _v
for _k, _v in r401.JSON_EDITS.items():
    LINE_EDITS[_k] = _v if _k in (7193, 7322) else LINE_EDITS.get(_k, []) + _v
LINE_EDITS[7160] = LINE_EDITS[7160] + [('> اعتمد Revision 4.0،', '> اعتمد Revision 4.0.1،')]
TITLE_EDITS = {'20.2': ('للمراجعة 3.0', 'للملاحق'), '23.5': ('في Revision 3.0', 'في Revision 4.0.1'), '7.5.1': ('في 7.4', 'في 7.5')}
U41_ROWS = {}   # filled lazily from matrix: lines with TC-... and U41/U42

def correct_line(n, l, fence, log):
    o = l
    for a, b in PATHS:
        if a in l: l = l.replace(a, b); log('fix_path', n, a, b)
    for a, b in LINE_EDITS.get(n, []):
        if a in l: l = l.replace(a, b); log('fix_edit', n, a[:50], b[:50])
        else: log('fix_edit_MISS', n, a[:60])
    if l.lstrip('\x00').startswith('|') and n not in TABLE_U4X_SKIP and n not in LINE_EDITS:
        if re.search(r'`TC-(Q\d{3}|A\d{2}|PS-\d{2}|AUD-\d{2}|BIN-\d{2}|API-\d{2}|IMP-\d{2}|NUM-\d{2}|T\d{2})`', l):
            if '[`U41`](#r3-wp) · [GATE-4](#r3-gates)' in l:
                l = l.replace('[`U41`](#r3-wp) · [GATE-4](#r3-gates)', '[`U49-full`](#r3-wp) · [GATE-3](#r3-gates)'); log('fix_u41_row', n)
            if '[`U42`](#r3-wp) · [GATE-4](#r3-gates)' in l:
                l = l.replace('[`U42`](#r3-wp) · [GATE-4](#r3-gates)', '[`U43-full`](#r3-wp) · [GATE-4](#r3-gates)'); log('fix_u42_row', n)
        if re.search(r'(?<![A-Za-z0-9_])U41(?![\d-])', l): l = re.sub(r'(?<![A-Za-z0-9_])U41(?![\d-])', 'U49-full', l); log('fix_u41_table', n)
        if re.search(r'(?<![A-Za-z0-9_])U42(?![\d-])', l): l = re.sub(r'(?<![A-Za-z0-9_])U42(?![\d-])', 'U43-full', l); log('fix_u42_table', n)
    return l

def correct_title(r3n, title):
    if r3n in TITLE_EDITS:
        a, b = TITLE_EDITS[r3n]; return title.replace(a, b)
    return title

# ---------------------------------------------------------------- cross references
R2REF = {'7.4': '7.5', '8.1': '8.1', '8.3': '8.3', '14.3': '12.1', '22.3': '14.3', '16.1.1': '16.2', '16.1': '16.2',
         '23.1': '23.1', '23.2': '23.2', '22.2': '22.2', '24.1': '24.1'}
REF_IGNORE = {'1.4.0', '2.0', '3.0', '4.0', '4.0.1', '1.0.0', '1.1.0'}
REF_KEEP = r401.REF_KEEP | {(51, '10.3'), (4602, '12.1'), (4621, '10.3'), (6196, '13.2'), (6373, '12.2'), (1996, '8.1'), (1996, '8.3')}
REF_EXPLICIT = {(1139, '14.3'): '12.1', (1139, '22.3'): '14.3', (4573, '22.2'): '22.6–22.11',
                (2910, '22.2'): '22.2–22.3', (2717, '24.5'): '⟦a:log⟧'}
