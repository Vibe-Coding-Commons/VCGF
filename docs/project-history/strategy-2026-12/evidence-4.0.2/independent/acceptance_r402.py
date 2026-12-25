# VCGF — Vibe Coding Governance Framework
# SPDX-FileCopyrightText: 2026 Eng. Hamada Sami
# SPDX-License-Identifier: Apache-2.0
# Founder & Maintainer: Eng. Hamada Sami
"""Acceptance suite for the independent validator of Revision 4.0.2.

usage: acceptance_r402.py ROOT REPO OUT_DIR [--jobs N] [--only PREFIX] [--first VALIDATOR]

Written by the orchestrator, separately from the validator, with the expectations fixed before the
validator was read. Samples are mutations of the final tree, never of the generator. A faulty sample
passes only if the validator exits with the expected code and reports the expected error code for the
expected id. "Laundered" samples also register the faulty edit correctly in section 24.10, so the
preservation check cannot be what rejects them: any E-PRES-* error fails the test. After every faulty
sample the corrected sample must return to PASS. A crash, a timeout or a failed setup is never counted
as a rejection. --first also runs the first validator on each faulty sample, for information only.
"""
import argparse, collections, concurrent.futures as cf, csv, hashlib, io, json, os, platform, re, shutil, subprocess, sys, tempfile, time

HERE = os.path.dirname(os.path.abspath(__file__))
VALIDATOR = os.path.join(HERE, 'verify_r402_independent.py')
STORE = os.path.join(os.path.dirname(HERE), 'tools', 'branch_store.py')
S = 'docs/strategy/'
H = 'docs/project-history/strategy-2026-12/'
DOC = S + 'vcgf-unified-master-blueprint.ar.md'
WORK = S + 'vcgf-local-branch-register.csv'
TPL = S + 'branch-register/vcgf-branch-template.csv'
RUN = S + 'branch-register/vcgf-branch-run-log.csv'
BASE = H + 'r401/revision-4.0.1.ar.md.txt'
INPUTS = [DOC, WORK, TPL, RUN, BASE, H + 'r401/vcgf-local-branch-register-4.0.1.csv', H + 'annex-invoice-ux-demo.html',
          H + 'README.md', H + 'revision-4.0.1-audit.ar.md'] + [S + f'schemas/{n}.schema.json' for n in
                                                               ('wp_record', 'local_trace_record', 'decision_record')]
VERDICT = {0: 'PASS', 10: 'REJECTED', 11: 'BLOCKED_UNDECIDED', 12: 'BLOCKED_MISSING_INPUT', 13: 'REPORT_WRITE_FAILURE'}
DESIGN = ['input', 'runner', 'expected_effect', 'prohibited_effect', 'faulty_sample', 'evidence_plan']
SHA40, SHA64 = 'a' * 40, 'b' * 64


class SetupError(Exception):
    pass


def need(cond, msg):
    if not cond:
        raise SetupError(msg)


# ------------------------------------------------------------------ fixture
CRIT = re.compile(r'(?<![A-Za-z0-9_-])(?:Q\d{3}|(?:[ATX]|(?:PS|AUD|BIN|API|IMP|NUM|OTP|INV)-)\d{2}|U\d{2}(?:-core|-full)?|W00|GATE-\d\+?)(?![A-Za-z0-9_-])'
                  r'|\b(?:لا|ليس|ليست|لن|لم|غير|دون|بلا|بدون|ولا|ولم|ولن|وليس|NOT|not)\b|(?<![A-Za-z0-9_])[A-Z][A-Z_]{3,}(?![A-Za-z0-9_])|\d+(?:[.,]\d+)*')


def critical(s):
    """Counted tokens: a line that loses one of two negations has lost a condition."""
    return collections.Counter(CRIT.findall(s))


def lhash(s):
    return hashlib.sha256(s.encode('utf-8')).hexdigest()


ENTRY = re.compile(r'^\*\*(K\d+) · .*? · 4\.0\.1 السطر (\d+) \(`[0-9a-f]{16}`\) ← 4\.0\.2 السطر (\d+)\.\*\* ')


class Fixture:
    def __init__(self, src, root):
        self.src, self.root = src, root
        for rel in INPUTS:
            os.makedirs(os.path.dirname(os.path.join(root, rel)), exist_ok=True)
            shutil.copyfile(os.path.join(src, rel), os.path.join(root, rel))
        self.L = self.read(DOC).split('\n')
        self.B = self.read(BASE).split('\n')[11:]
        self.args = []

    def path(self, rel):
        return os.path.join(self.root, rel)

    def read(self, rel):
        with open(self.path(rel), encoding='utf-8', newline='') as fh:
            return fh.read()

    def write(self, rel, text):
        os.makedirs(os.path.dirname(self.path(rel)), exist_ok=True)
        with open(self.path(rel), 'w', encoding='utf-8', newline='') as fh:
            fh.write(text)

    def save(self):
        self.write(DOC, '\n'.join(self.L))

    def digest(self):
        h = hashlib.sha256()
        for d, dirs, files in os.walk(self.root):
            dirs.sort()
            for f in sorted(files):
                p = os.path.join(d, f)
                h.update(os.path.relpath(p, self.root).replace(os.sep, '/').encode() + b'\0' + open(p, 'rb').read())
        return h.hexdigest()

    # -------------------------------------------------------- document edits
    def section(self, num):
        code = self.fenced()
        a = next((i for i, l in enumerate(self.L) if not code[i] and re.match(r'^#{2,5} ' + re.escape(num) + r'\.? ', l)), None)
        need(a is not None, f'section {num} not found')
        lv = len(self.L[a].split(' ')[0])
        b = next((i for i in range(a + 1, len(self.L)) if not code[i] and re.match(r'^#{1,%d} \S' % lv, self.L[i])), len(self.L))
        return a, b

    def fenced(self):
        """True for every line that belongs to a code fence, so quoted headings are not read as headings."""
        out, mark = [], None
        for l in self.L:
            m = re.match(r'^(`{3,}|~{3,})(.*)$', l)
            out.append(mark is not None or m is not None)
            if mark is None:
                mark = m.group(1) if m else None
            elif m and m.group(1)[0] == mark[0] and len(m.group(1)) >= len(mark) and not m.group(2).strip():
                mark = None
        return out

    def find(self, sub, num=None):
        a, b = self.section(num) if num else (0, len(self.L))
        hits = [i for i in range(a, b) if sub in self.L[i]]
        need(len(hits) == 1, f'{len(hits)} lines contain {sub!r} in {num or "document"}')
        return hits[0]

    def swap(self, i, *pairs):
        s = self.L[i]
        for a, b in pairs:
            need(s.count(a) == 1, f'{s.count(a)} occurrences of {a!r} in line {i + 1}')
            s = s.replace(a, b)
        need(s != self.L[i], 'mutation changes nothing')
        return s

    def entries(self):
        return {m.group(1): (i, int(m.group(2)), int(m.group(3))) for i, l in enumerate(self.L) for m in [ENTRY.match(l)] if m}

    def base_line(self, i):
        """Base line number of an unchanged document line (greedy in-order alignment)."""
        a, b = self.section('24.10')
        done = {n for _, n, _ in self.entries().values()}
        body = [k for k in range(len(self.L)) if not a <= k < b]
        p = 0
        for n, l in enumerate(self.B[:-1], 1):
            if n in done:
                continue
            while self.L[body[p]] != l:
                p += 1
            if body[p] == i:
                return n
            p += 1
        raise SetupError(f'line {i + 1} is not a base line')

    def raw(self, i, new):
        self.L[i] = new
        self.save()

    def launder(self, edits, declare=True):
        """Apply {line index: new text} and register each edit in 24.10 the way the generator does."""
        where = {i: self.base_line(i) for i in edits if i + 1 not in {t for _, _, t in self.entries().values()}}
        for i, new in edits.items():
            ent = {t: (k, e, n) for k, (e, n, t) in self.entries().items()}
            if i + 1 in ent:                                   # already a corrected line: refresh its declared drops
                k, e, n = ent[i + 1]
                head = self.L[e].split(' الرموز المسقطة عمدًا:')[0]
                self.L[e] = head + self._drops(self.B[n - 1], new, declare)
                self.L[i] = new
                continue
            n, old = where[i], self.L[i]
            last = max(int(k[1:]) for k in self.entries())
            _, b = self.section('24.10')
            self.L[b:b] = [f'**K{last + 1:02d} · TEST · 4.0.1 السطر {n} (`{lhash(old)[:16]}`) ← 4.0.2 السطر {i + 1}.** عينة اختبار.'
                           + self._drops(old, new, declare), '', '`````text', old, '`````', '']
            self.L[i] = new
            self.recount(identical=-1, edited=1, added=6)
        self.save()

    @staticmethod
    def _drops(old, new, declare):
        d = sorted(critical(old) - critical(new)) if declare else []
        return ' الرموز المسقطة عمدًا: ' + '، '.join(f'`{x}`' for x in d) + '.' if d else ''

    def recount(self, identical=0, edited=0, added=0):
        def bump(label, k):
            i = self.find(f'| {label} |', '24.11')
            n = int(re.search(r'\| (\d+) \|$', self.L[i]).group(1))
            self.L[i] = f'| {label} | {n + k} |'
        bump('منقولة حرفيًا بالترتيب', identical)
        bump('معدّلة في موضعها ونصها السابق في 24.10', edited)
        bump('أسطر 4.0.2', added)
        bump('أسطر مضافة (منها سجل النصوص السابقة)', added)
        i = self.find('| تصحيحات 4.0.2 وإضافاتها |', '0.8')
        self.L[i] = re.sub(r'`K01`–`K\d+`', f'`K01`–`K{max(int(k[1:]) for k in self.entries()):02d}`', self.L[i])

    def append_marked(self, text):
        """A properly marked addition after the last line, where it shifts no recorded position."""
        need(self.L[-1] == '', 'document must end with a newline')
        self.L[-1:] = ['', text + ' *إضافة 4.0.2 · A17 · TEST*', '']
        self.recount(added=2)
        self.save()

    # -------------------------------------------------------------- csv/json
    def rows(self, rel):
        r = csv.DictReader(io.StringIO(self.read(rel)))
        return list(r), r.fieldnames

    def put(self, rel, rows, cols):
        out = io.StringIO()
        w = csv.DictWriter(out, cols, lineterminator='\r\n')
        w.writeheader()
        w.writerows(rows)
        self.write(rel, out.getvalue())

    def patch(self, bid, **kv):
        rows, cols = self.rows(WORK)
        r = next(x for x in rows if x['branch_id'] == bid)
        r.update(kv)
        self.put(WORK, rows, cols)

    def design(self, bid, **kv):
        d = {f: f'{f} for {bid}' for f in DESIGN}
        d.update({k: v for k, v in kv.items() if k in DESIGN})
        h = hashlib.sha256('\x1f'.join(d[f] for f in DESIGN).encode()).hexdigest()
        row = dict(d, design_status='DESIGNED', applicability='APPLICABLE', design_hash=h, design_rule_version='1')
        row.update({k: v for k, v in kv.items() if k not in DESIGN})
        self.patch(bid, **row)
        return row['design_hash']

    def run(self, bid, **kv):
        rows, cols = self.rows(RUN)
        r = dict(branch_id=bid, rule_version='1', implementation_sha=SHA40, environment_id='lab-1', attempt='1', execution_status='RUN',
                 test_result='PASS', observed_decision='DENY', enforcement_outcome='PREVENTED', observed_effect='NONE',
                 evidence_validity='VALID', conformance_status='PASS', evidence_ref=f'evidence/{bid}.json', evidence_sha256=SHA64,
                 design_hash='', recorded_at='2026-12-25T10:00:00Z')
        r.update(kv)
        self.put(RUN, rows + [r], cols)

    def records(self, *objs):
        for n, o in enumerate(objs):
            self.write(f'_records/{n:02d}.json', json.dumps(o, ensure_ascii=False))
        self.args += ['--records', self.path('_records')]

    def previous(self):
        for rel in (WORK, RUN):
            os.makedirs(os.path.dirname(self.path('_previous/' + rel)), exist_ok=True)
            shutil.copyfile(self.path(rel), self.path('_previous/' + rel))
        self.args += ['--previous', self.path('_previous')]


# ------------------------------------------------------------- record makers
AUTH = dict(document_adoption='founder', u49_decision='founder', research_promotion='founder', phase_acceptance='gate_owner',
            release_authorization='release_manager', deployment_authorization='environment_owner')


def dec(n, typ, scope, **kv):
    d = dict(record_type='decision_record', record_schema_version='2.0.0', decision_id=f'DEC-2026-{n:03d}', decision_type=typ,
             verdict='APPROVED', effect_status='EFFECTIVE', scope=scope, authority=AUTH[typ], approver_id='person-a', reviewer_id='person-b',
             decided_at='2026-12-20T09:00:00Z', effective_from='2026-12-20T09:00:00Z', expires_at=None, revoked_by=None, supersedes=None,
             superseded_by=None, evidence_refs=['evidence/x'], conditions=[])
    d.update(kv)
    return d


def wp(pkg, phase, **kv):
    d = dict(record_type='wp_record', record_schema_version='2.0.0', document_revision='4.0.2', work_package_id=pkg, phase=phase,
             status='IN_PROGRESS', tests=[], conformance_status='NOT_TESTED', control_ids=[], phase_acceptance=None,
             release_authorization=None, deployment_authorization=None)
    d.update(kv)
    return d


def accepted(pkg, phase, **kv):
    t = [dict(id=f'TC-{pkg[:3]}-{b}', execution_status='RUN', test_result='PASS', observed_decision=None, evidence_ref='evidence/x',
              evidence_validity='VALID') for b in 'PNF']
    return wp(pkg, phase, status='ACCEPTED', reviewer_id='person-b', tests=t, conformance_status='PASS', **kv)


REL = dec(20, 'release_authorization', {'work_packages': ['U06']}, artifact_sha256=SHA64)
DEP = dec(21, 'deployment_authorization', {'environment_id': 'staging-1'}, environment_id='staging-1', release_authorization_ref='DEC-2026-020',
          artifact_sha256=SHA64)
SHIP = wp('U06', 1, release_authorization='DEC-2026-020', deployment_authorization='DEC-2026-021', artifact_sha256=SHA64, environment_id='staging-1')

# ------------------------------------------------------------------- samples
T, META = [], []


def case(tid, group, desc, expect, laundered=False, verdict='REJECTED'):
    """expect: list of (code, id substring or ''). Empty list = the sample must PASS.

    Ids carry the prefix AC- so they never read as tests of the first suite (mutate_r402.py)."""
    def deco(fn):
        T.append(dict(id='AC-' + tid, group=group, desc=desc, expect=expect, laundered=laundered, verdict=verdict if expect else 'PASS', fn=fn))
        return fn
    return deco


def ln(sub, num, *pairs, launder=True, declare=True):
    def fn(f):
        i = f.find(sub, num)
        new = f.swap(i, *pairs)
        f.launder({i: new}, declare) if launder else f.raw(i, new)
    return fn


# N01 ------------------------------------------------------------ content loss


def quality_line(f):
    a, b = f.section('0.14')
    return next(i for i in range(a + 1, b) if len(f.L[i]) > 90 and f.L[i][0] not in '|#-*<>`' and f.L.count(f.L[i]) == 1)


@case('N01-01', 'N01', 'حذف جملة أصلية من دليل الجودة', [('E-PRES-LOST', 'base:')])
def _(f):
    i = quality_line(f); META.append(('N01-01', f.base_line(i))); del f.L[i]; f.save()


NEG_ROW = ('- **شرط القبول:** لا `ACCEPTED` إن كان أي شرط إلزامي غير مثبت.', '17.7', ('شرط إلزامي غير مثبت', 'شرط إلزامي مثبت'))
case('N01-02', 'N01', 'حذف أداة نفي من شرط قبول', [('E-PRES-LOST', 'base:')])(ln(*NEG_ROW, launder=False))
NUM_ROW = ('| U02 | تحصين الحارس', '15.1', ('الحالات الـ 15 وأوامر', 'الحالات الـ 5 وأوامر'))
case('N01-03', 'N01', 'تغيير حد عددي في معيار قبول', [('E-PRES-LOST', 'base:')])(ln(*NUM_ROW, launder=False))
case('N01-04', 'N01', 'تغيير حد عددي مع تسجيله في 24.10 دون إعلان الرمز المسقط', [('E-PRES-TOKEN', 'K37')])(ln(*NUM_ROW, declare=False))
case('N01-05', 'N01', 'حذف نفي مع تسجيله في 24.10 دون إعلان الرمز المسقط', [('E-PRES-TOKEN', 'K37')])(ln(*NEG_ROW, declare=False))


@case('N01-06', 'N01', 'تحريف نص تاريخي في 24.10', [('E-PRES-HISTORY', 'K15')])
def _(f):
    e = f.entries()['K15'][0]; f.raw(e + 3, f.swap(e + 3, ('المراجع الاثنان والعشرون', 'المراجع الاثنان والعشرين')))


@case('N01-07', 'N01', 'إضافة شرط دون علامة إضافة', [('E-PRES-UNMARKED-ADD', '')])
def _(f):
    f.L[-1:] = ['', 'يجوز تجاوز المراجع المستقل عند ضيق الوقت.', '']; f.save()


@case('N01-08', 'N01', 'حذف سطر له نسخة مطابقة في موضع آخر', [('E-PRES-LOST', 'base:')])
def _(f):
    a, _b = f.section('24.10')
    seen = {}
    for i, l in enumerate(f.L[:a]):
        if len(l) > 80 and not l.startswith(('|', '<', '#', '`')):
            seen.setdefault(l, []).append(i)
    dup = next((v for v in seen.values() if len(v) > 1), None)
    need(dup, 'no repeated long line'); i = dup[-1]; META.append(('N01-08', f.base_line(i))); del f.L[i]; f.save()


# N02 --------------------------------------------------------------- structure
case('N02-01', 'N02', 'رابط داخلي إلى مرساة غير موجودة داخل إضافة معلّمة', [('E-STRUCT-LINK', 'no-such-anchor-402')], True)(
    lambda f: f.append_marked('إحالة [اختبار](#no-such-anchor-402).'))
case('N02-02', 'N02', 'تكرار مرساة صريحة', [('E-STRUCT-ANCHOR-DUP', 'op-matrix')], True)(
    lambda f: f.append_marked('<a id="op-matrix"></a>نص.'))


@case('N02-03', 'N02', 'حذف قسم إلزامي (17.6)', [('E-STRUCT-SECTION-MISSING', '17.6'), ('E-PRES-LOST', 'base:')])
def _(f):
    a, b = f.section('17.6'); del f.L[a:b]; f.save()


case('N02-04', 'N02', 'صف جدول ناقص خلية، مسجّل في 24.10', [('E-STRUCT-TABLE', '')], True)(
    ln('| 1 | الشيفرة والأدلة المنشورة', '0.1', (' | الحقيقة النهائية عن الوضع', ' الحقيقة النهائية عن الوضع')))
case('N02-05', 'N02', 'رابط ملف إلى مسار غير موجود', [('E-LINK-FILE', 'no-such-file')], True)(
    lambda f: f.append_marked('انظر [ملف](../no-such-file.md).'))


@case('N02-06', 'N02', 'سياج مفتوح لا يُغلق', [('E-STRUCT-FENCE', '')])
def _(f):
    f.L[-1:] = ['', '```text', 'نص *إضافة 4.0.2 · A17 · TEST*', '']; f.save()


# N03 ------------------------------------------------------------- reverse index
def swap_index(f):
    a, b = f.find('| `U11-full` | 2 |', '22.18'), f.find('| `U24-full` | 4 |', '22.18')
    return {a: f.swap(a, ('Q016،', 'Q020،')), b: f.swap(b, ('Q020،', 'Q016،'))}


@case('N03-01', 'N03', 'تبديل Q016 وQ020 بين U11-full وU24-full في الفهرس العكسي فقط', [('E-RIDX-OWNER', 'Q016'), ('E-RIDX-OWNER', 'Q020')])
def _(f):
    for i, s in swap_index(f).items(): f.L[i] = s
    f.save()


@case('N03-02', 'N03', 'التبديل نفسه مسجّلًا في 24.10', [('E-RIDX-OWNER', 'Q016'), ('E-RIDX-OWNER', 'Q020')], True)
def _(f):
    f.launder(swap_index(f))


# N04 -------------------------------------------------------------- dependencies
case('N04-01', 'N04', 'U49-full تنتظر U24-full في جدول 23.1', [('E-PKG-PHASE', 'U49-full')], True)(
    ln('| U49-full | 3 |', '23.1', ('U15، U24-core |', 'U15، U24-full |')))
case('N04-02', 'N04', 'U49-full تنتظر U24-full في النص وحده (23.3)', [('E-PKG-PROSE', 'U49-full')], True)(
    ln('| U15 ثم U16-full |', '23.3', ('في U49-full بعد U24-core،', 'في U49-full بعد U24-full،')))
case('N04-03', 'N04', 'حلقة بين U07 وU09', [('E-PKG-CYCLE', 'U0')], True)(ln('| U07 | 1 | U06 |', '23.1', ('| 1 | U06 |', '| 1 | U06، U09 |')))
case('N04-04', 'N04', 'اعتمادية على حزمة غير معرّفة', [('E-PKG-UNDEFINED', 'U77')], True)(ln('| U20 | 3 | U15 |', '23.1', ('| 3 | U15 |', '| 3 | U15، U77 |')))
case('N04-05', 'N04', 'إسقاط اعتمادية U24-core من U49-full', [('E-PKG-U49', 'U49-full')], True)(
    ln('| U49-full | 3 |', '23.1', ('U15، U24-core |', 'U15 |')))
case('N04-06', 'N04', 'إسقاط اعتمادية من حزمة في المرحلة 3 لا تظهر في 17.8', [('E-PKG-BASE', 'U27')], True)(
    ln('| U27 | 3 |', '23.1', ('U03، U11-full، U18-core |', 'U03، U18-core |')))
case('N04-07', 'N04', 'فرض جواز U39 في U40-full دون RFC', [('E-PKG-TEXT-RESEARCH', 'U40-full')], True)(
    ln('| U40-full | 3 |', '23.1', ('جزء الجواز مشروط: لا يُقبل ولا يدخل GATE-3 قبل RFC البند U39 وقبول حزمته (حافة مشروطة)', 'جزء الجواز من U39 إلزامي للقبول')))
case('N04-08', 'N04', 'فرض جواز U39 في شروط GATE-3', [('E-PKG-TEXT-RESEARCH', 'GATE-3')], True)(
    ln('| GATE-3 Connectivity |', '23.2', ('دون أي ادعاء جواز قبل اعتماد RFC البند U39', 'مع جواز U39 مكتمل')))
case('N04-09', 'N04', 'جعل اعتماد U36 على U46-full إلزاميًا', [('E-PKG-RESEARCH', 'U36')], True)(
    ln('| U36 | 6 |', '23.1', ('وU46-full (حافة مشروطة: بعد RFC)', 'وU46-full')))
case('N04-10', 'N04', 'اختلاف 17.8 عن 23.1', [('E-PKG-SUMMARY', 'U11-full')], True)(
    ln('| U11-full | 2 |', '17.8', ('U11-core، U10، U12-full، U24-core', 'U11-core، U10، U12-full')))

# N05 -------------------------------------------------------------- branch data
case('N05-01', 'N05', 'تغيير مالك TC-A01-P', [('E-REG-OWNER', 'TC-A01-P')])(lambda f: f.patch('TC-A01-P', evidence_wp='U27'))
case('N05-02', 'N05', 'تغيير بوابة TC-A01-P', [('E-REG-GATE', 'TC-A01-P')])(lambda f: f.patch('TC-A01-P', first_evidence_gate='GATE-2'))
case('N05-03', 'N05', 'إعلان TC-A01-P مصممًا بلا مدخل', [('E-REG-DESIGN', 'TC-A01-P')])(lambda f: f.design('TC-A01-P', input='') and None)
case('N05-04', 'N05', 'NOT_RUN مع PASS', [('E-RUN-NOT-EXECUTED', 'TC-A01-P')])(
    lambda f: (f.design('TC-A01-P'), f.run('TC-A01-P', execution_status='NOT_RUN', conformance_status='NOT_TESTED')))
case('N05-05', 'N05', 'NOT_APPLICABLE دون سبب', [('E-REG-NA', 'TC-A01-P')])(lambda f: f.patch('TC-A01-P', applicability='NOT_APPLICABLE'))
case('N05-06', 'N05', 'احتساب NOT_APPLICABLE تصميمًا', [('E-REG-NA', 'TC-A01-P')])(
    lambda f: f.design('TC-A01-P', applicability='NOT_APPLICABLE', not_applicable_reason='لا واجهة في المشروع') and None)
case('N05-07', 'N05', 'بصمة تصميم لا تطابق الحقول', [('E-REG-DESIGN-HASH', 'TC-A01-P')])(lambda f: f.design('TC-A01-P', design_hash='0' * 64) and None)
case('N05-08', 'N05', 'عينة سليمة: فرع مصمم وله تشغيل ناجح بدليل', [])(lambda f: f.run('TC-A01-P', design_hash=f.design('TC-A01-P')))
case('N05-09', 'N05', 'تشغيل فرع غير مصمم', [('E-RUN-UNDESIGNED', 'TC-A01-P')])(lambda f: f.run('TC-A01-P'))
case('N05-10', 'N05', 'عينة سليمة: DENY ثم وقعت الكتابة وسُجل FAIL', [])(
    lambda f: f.run('TC-A01-N', design_hash=f.design('TC-A01-N'), test_result='FAIL', enforcement_outcome='DETECTED', observed_effect='WRITE_OCCURRED',
                    conformance_status='FAIL'))
case('N05-11', 'N05', 'PREVENTED مع وقوع الكتابة', [('E-RUN-EFFECT', 'TC-A01-N')])(
    lambda f: f.run('TC-A01-N', design_hash=f.design('TC-A01-N'), test_result='FAIL', observed_effect='WRITE_OCCURRED', conformance_status='FAIL'))
case('N05-12', 'N05', 'عينة سليمة: بيئة غير متاحة', [])(
    lambda f: f.run('TC-A01-F', design_hash=f.design('TC-A01-F'), execution_status='ENV_UNAVAILABLE', test_result='', observed_decision='', enforcement_outcome='',
                    observed_effect='', evidence_validity='', conformance_status='NOT_TESTED', evidence_ref='', evidence_sha256=''))
case('N05-13', 'N05', 'دليل تالف مع مطابقة PASS', [('E-RUN-CONFORMANCE', 'TC-A01-P')])(
    lambda f: f.run('TC-A01-P', design_hash=f.design('TC-A01-P'), evidence_validity='CORRUPT'))
case('N05-14', 'N05', 'أثر خارجي مجهول مع PASS', [('E-RUN-EFFECT', 'TC-A01-P')])(
    lambda f: f.run('TC-A01-P', design_hash=f.design('TC-A01-P'), enforcement_outcome='NOT_OBSERVABLE', observed_effect='UNKNOWN_EXTERNAL',
                    evidence_validity='INCOMPLETE', conformance_status='INDETERMINATE'))
case('N05-15', 'N05', 'PASS في فرع N مع وقوع الأثر الممنوع', [('E-RUN-EFFECT', 'TC-A01-N')])(
    lambda f: f.run('TC-A01-N', design_hash=f.design('TC-A01-N'), enforcement_outcome='DETECTED', observed_effect='WRITE_OCCURRED'))


# N06 ------------------------------------------------------- register completeness
def drop(rel):
    return lambda f: os.remove(f.path(rel))


case('N06-01', 'N06', 'حذف سجل العمل', [('E-INPUT-MISSING', '')], verdict='BLOCKED_MISSING_INPUT')(drop(WORK))
case('N06-02', 'N06', 'حذف القالب', [('E-INPUT-MISSING', '')], verdict='BLOCKED_MISSING_INPUT')(drop(TPL))
case('N06-03', 'N06', 'حذف سجل التشغيل', [('E-INPUT-MISSING', '')], verdict='BLOCKED_MISSING_INPUT')(drop(RUN))


def dup_branch(rel):
    def fn(f):
        rows, cols = f.rows(rel)
        i = next(k for k, r in enumerate(rows) if r['branch_id'] == 'TC-Q060-N')
        rows[i] = dict(next(r for r in rows if r['branch_id'] == 'TC-A01-P'))
        need(len(rows) == 966, 'row count'); f.put(rel, rows, cols)
    return fn


case('N06-04', 'N06', 'حذف فرع وتكرار آخر مع بقاء 966 صفًا في سجل العمل', [('E-REG-MISSING', 'TC-Q060-N'), ('E-REG-DUP', 'TC-A01-P')])(dup_branch(WORK))
case('N06-05', 'N06', 'العيب نفسه في القالب', [('E-REG-MISSING', 'TC-Q060-N'), ('E-REG-DUP', 'TC-A01-P')])(dup_branch(TPL))
case('N06-06', 'N06', 'عمود محذوف من سجل العمل', [('E-REG-COLUMNS', '')])(
    lambda f: f.put(WORK, [{k: v for k, v in r.items() if k != 'applicability'} for r in f.rows(WORK)[0]], [c for c in f.rows(WORK)[1] if c != 'applicability']))

# N07 ------------------------------------------------------------------ contracts
case('N07-01', 'N07', 'نوع سجل مجهول في مثال الوثيقة', [('E-JSON-TYPE', '')], True)(
    ln('"record_type": "local_trace_record"', '24.4', ('local_trace_record', 'mystery_record')))
case('N07-02', 'N07', 'phase_acceptance منطقية في مثال الوثيقة', [('E-JSON-SCHEMA', 'phase_acceptance')], True)(
    ln('"phase_acceptance": null', '20.5', ('null', 'false')))
case('N07-03', 'N07', 'مرجع محلي داخل control_ids', [('E-JSON-CONTROL-REF', '')], True)(ln('"control_ids": []', '20.5', ('[]', '["Q060"]')))
case('N07-04', 'N07', 'PASS بلا دليل في سجل حزمة', [('E-JSON-STATE', '')], True)(
    ln('{"id": "TC-U06-P"', '20.5', ('"NOT_RUN", "test_result": null', '"RUN", "test_result": "PASS"')))
case('N07-05', 'N07', 'اعتمادية مخالفة لـ 23.1 في مثال الوثيقة', [('E-JSON-RELATION', '')], True)(ln('"depends_on": ["U02"]', '20.5', ('U02', 'U03')))
case('N07-06', 'N07', 'عينة سليمة: تفويض إصدار ونشر نافذان', [])(lambda f: f.records(REL, DEP, SHIP))
for n, (d, code, objs) in enumerate([
    ('تفويض إصدار منتهٍ', 'E-DEC-EXPIRED', [dict(REL, expires_at='2026-12-21T00:00:00Z'), wp('U06', 1, release_authorization='DEC-2026-020', artifact_sha256=SHA64)]),
    ('تفويض إصدار ملغى', 'E-DEC-REVOKED', [dict(REL, revoked_by='DEC-2026-030', effect_status='REVOKED'),
                                            wp('U06', 1, release_authorization='DEC-2026-020', artifact_sha256=SHA64)]),
    ('تفويض إصدار حل محله غيره', 'E-DEC-SUPERSEDED', [dict(REL, superseded_by='DEC-2026-031', effect_status='SUPERSEDED'),
                                                       wp('U06', 1, release_authorization='DEC-2026-020', artifact_sha256=SHA64)]),
    ('تفويض لم يبدأ سريانه', 'E-DEC-NOT-YET', [dict(REL, effective_from='2027-02-01T00:00:00Z'),
                                                wp('U06', 1, release_authorization='DEC-2026-020', artifact_sha256=SHA64)]),
    ('تفويض مؤجل لا موافقة', 'E-DEC-VERDICT', [dict(REL, verdict='DEFERRED'), wp('U06', 1, release_authorization='DEC-2026-020', artifact_sha256=SHA64)]),
    ('تفويض من غير صاحب السلطة', 'E-DEC-AUTHORITY', [dict(REL, authority='contributor'),
                                                      wp('U06', 1, release_authorization='DEC-2026-020', artifact_sha256=SHA64)]),
    ('تفويض إصدار لأثر ببصمة أخرى', 'E-DEC-ARTIFACT', [REL, wp('U06', 1, release_authorization='DEC-2026-020', artifact_sha256='c' * 64)]),
    ('تفويض نشر لبيئة أخرى', 'E-DEC-ENVIRONMENT', [REL, DEP, dict(SHIP, environment_id='production-1')]),
    ('مرجع قرار غير موجود', 'E-DEC-UNKNOWN', [wp('U06', 1, release_authorization='DEC-2026-099', artifact_sha256=SHA64)]),
    ('قبول مرحلة خارج نطاق القرار', 'E-DEC-SCOPE', [dec(22, 'phase_acceptance', {'gates': ['GATE-0']}), wp('U06', 1, phase_acceptance='DEC-2026-022')]),
    ('تفويض نشر يستند إلى تفويض إصدار ملغى', 'E-DEC-RELEASE-REF', [dict(REL, revoked_by='DEC-2026-030', effect_status='REVOKED'), DEP,
                                                                   dict(SHIP, release_authorization=None)]),
], 7):
    case(f'N07-{n:02d}', 'N07', d, [(code, 'DEC-2026-0')])(lambda f, objs=objs: f.records(*objs))
case('N07-18', 'N07', 'PASS في سجل التشغيل بلا دليل', [('E-RUN-EVIDENCE', 'TC-A01-P')])(
    lambda f: f.run('TC-A01-P', design_hash=f.design('TC-A01-P'), evidence_ref='', evidence_sha256=''))
case('N07-20', 'N07', 'قراران بالمعرّف نفسه', [('E-DEC-DUP', 'DEC-2026-020')])(
    lambda f: f.records(dict(REL, revoked_by='DEC-2026-030', effect_status='REVOKED'), REL, SHIP, DEP))
case('N07-19', 'N07', 'علم محسوب مخزّن (release_authorized)', [('E-JSON-DERIVED', '')])(lambda f: f.records(wp('U06', 1, release_authorized=True)))


# N08 ----------------------------------------------------- history across regeneration
def seeded(f):
    f.run('TC-A01-P', design_hash=f.design('TC-A01-P'))
    f.previous()


def store(f, *args):
    env = dict(os.environ, PYTHONUTF8='1', PYTHONDONTWRITEBYTECODE='1')
    p = subprocess.run([sys.executable, '-c', 'import sys; sys.path.insert(0, sys.argv[1]); import branch_store as b; b.sync(sys.argv[2], sys.argv[3])',
                        os.path.dirname(STORE), *args], capture_output=True, text=True, encoding='utf-8', env=env)
    need(p.returncode == 0, 'branch_store: ' + p.stderr[-300:])


def upgrade(f, version):
    rows, cols = f.rows(TPL)
    for r in rows:
        if r['ref'] == 'A01':
            r['rule_version'] = version
    f.put(TPL, rows, cols)
    store(f, f.path(TPL), f.path(WORK))


@case('N08-01', 'N08', 'عينة سليمة: دمج متكرر يحفظ التصميم والنتيجة', [])
def _(f):
    seeded(f); before = f.read(WORK); store(f, f.path(TPL), f.path(WORK)); store(f, f.path(TPL), f.path(WORK))
    need(f.read(WORK) == before, 'sync changed the register')


@case('N08-02', 'N08', 'عينة سليمة: ترقية قاعدة تطلب إعادة التقييم وتحفظ البيانات', [])
def _(f):
    seeded(f); upgrade(f, '2')
    r = next(x for x in f.rows(WORK)[0] if x['branch_id'] == 'TC-A01-P')
    need(r['reevaluation'] == 'REEVALUATION_REQUIRED' and r['input'] and r['design_rule_version'] == '1', 'upgrade lost data')
    need(len(f.rows(RUN)[0]) == 1, 'run log changed')


@case('N08-03', 'N08', 'فقد متعمد لتصميم يدوي', [('E-HIST-DESIGN', 'TC-A01-P')])
def _(f):
    seeded(f); f.patch('TC-A01-P', design_status='NOT_DESIGNED', applicability='PENDING', design_hash='', design_rule_version='', **{k: '' for k in DESIGN})
    rows, cols = f.rows(RUN); need(len(rows) == 1, 'seed')


@case('N08-04', 'N08', 'فقد متعمد لنتيجة تشغيل سابقة', [('E-HIST-RUN', 'TC-A01-P')])
def _(f):
    seeded(f); f.put(RUN, [], f.rows(RUN)[1])


@case('N08-05', 'N08', 'تعديل نتيجة تشغيل سابقة', [('E-HIST-RUN', 'TC-A01-P')])
def _(f):
    seeded(f); rows, cols = f.rows(RUN); rows[0]['evidence_ref'] = 'evidence/other.json'; f.put(RUN, rows, cols)


@case('N08-06', 'N08', 'نقل نجاح قديم إلى إصدار قاعدة جديد', [('E-HIST-CARRY', 'TC-A01-P')])
def _(f):
    seeded(f); upgrade(f, '2'); rows, cols = f.rows(RUN); f.put(RUN, rows + [dict(rows[0], rule_version='2')], cols)


@case('N08-07', 'N08', 'مسح التصميم اليدوي تحت غطاء إعادة التقييم', [('E-HIST-DESIGN', 'TC-A01-P')])
def _(f):
    seeded(f); upgrade(f, '2'); f.patch('TC-A01-P', design_status='NOT_DESIGNED', design_hash='', design_rule_version='', **{k: '' for k in DESIGN})


@case('N08-08', 'N08', 'عينة سليمة: فرع مصمم صار غير منطبق بسبب، وبقيت حقول تصميمه', [])
def _(f):
    seeded(f)
    f.patch('TC-A01-P', applicability='NOT_APPLICABLE', not_applicable_reason='أُلغيت الواجهة من النطاق', design_status='NOT_DESIGNED', design_hash='',
            reevaluation='REEVALUATION_REQUIRED')
    f.put(RUN, [dict(r) for r in f.rows(RUN)[0]], f.rows(RUN)[1])


@case('N08-09', 'N08', 'عينة سليمة: فرع غير منطبق صار منطبقًا فزال سببه', [])
def _(f):
    f.patch('TC-A01-P', applicability='NOT_APPLICABLE', not_applicable_reason='لا واجهة'); f.previous()
    f.patch('TC-A01-P', applicability='APPLICABLE', not_applicable_reason='', reevaluation='REEVALUATION_REQUIRED')


# N09 ------------------------------------------------------------- batches and links
@case('N09-01', 'N09', 'تبديل Q016 وAPI-02 بين الدفعتين B1 وB5', [('E-BATCH-MEMBER', 'Q016'), ('E-BATCH-MEMBER', 'API-02')], True)
def _(f):
    a, b = f.find('| B1 |', '22.20'), f.find('| B5 |', '22.20')
    f.launder({a: f.swap(a, ('Q016،', 'API-02،')), b: f.swap(b, ('API-02،', 'Q016،'))})


@case('N09-02', 'N09', 'تبديل Q018 وQ021 بين B1 والمسار المستقل', [('E-BATCH-MEMBER', 'Q018'), ('E-BATCH-MEMBER', 'Q021')], True)
def _(f):
    a, b = f.find('| B1 |', '22.20'), f.find('| مسار مستقل |', '22.20')
    f.launder({a: f.swap(a, ('Q018،', 'Q021،')), b: f.swap(b, ('Q021،', 'Q018،'))})


case('N09-03', 'N09', 'إفساد صلة T01 بقاعدة مع ثبات العدد', [('E-JRN-T-EDGE', 'T01')], True)(
    ln('`TC-T01`', '14.12.2', ('[AUD-07](#op-tc-aud-07)', '[AUD-06](#op-tc-aud-06)')))
case('N09-04', 'N09', 'إفساد مرجع في رحلة X05 مع ثبات العدد', [('E-JRN-BASE', 'X05')], True)(ln('| X05 |', '14.11.2', ('PS-41، Q112', 'PS-42، Q112')))
case('N09-05', 'N09', 'إفساد حزمة متعاونة في X05', [('E-RIDX-X', 'X05')], True)(ln('| X05 |', '14.11.2', ('U13-full، U49-full', 'U12-full، U49-full')))
case('N09-06', 'N09', 'إسقاط T13 من صف X05 مع بقاء X05 في صف T13', [('E-JRN-X-LINK', 'T13')], True)(
    ln('| X05 |', '14.11.2', ('[T13](#op-test-t13)، ', '')))
case('N09-07', 'N09', 'تغيير أبكر بوابة لحكم T03', [('E-JRN-LATE', 'T03')], True)(ln('| T03 | `U27`', '14.13', ('| GATE-4 |', '| GATE-3 |')))
case('N09-08', 'N09', 'إسقاط مرجع من قائمة رفض U49 في 15.9', [('E-JRN-TRANSFER', 'Q015')], True)(
    ln('**إن رُفض U49.**', '15.9', ('والعشرون Q015 وQ017', 'والعشرون Q017')))


# N10 --------------------------------------------------------------- invoice sample
def fence(f):
    a = next(i for i, l in enumerate(f.L) if l == '````html')
    return a, next(i for i in range(a + 1, len(f.L)) if f.L[i] == '````')


@case('N10-01', 'N10', 'تغيير بايت داخل نموذج الفواتير', [('E-INV-PAYLOAD', '')])
def _(f):
    a, b = fence(f); i = next(k for k in range(a, b) if '625' in f.L[k]); f.raw(i, f.L[i].replace('625', '626', 1))


@case('N10-02', 'N10', 'إزالة سياج HTML', [('E-INV-FENCE', ''), ('E-INV-EXEC', '')])
def _(f):
    a, b = fence(f); del f.L[b]; del f.L[a]; f.save()


case('N10-03', 'N10', 'عنصر تنفيذي خارج السياج في إضافة معلّمة', [('E-INV-EXEC', 'script')], True)(
    lambda f: f.append_marked('<script>x()</script>'))


# N11 ------------------------------------------------------------------- governance
def adopt(rev):
    def fn(f):
        i = f.find('| — | `document_adoption` | لا سجل |', '0.7.2')
        f.raw(i, f'| `DEC-2026-010` | `document_adoption` | `APPROVED` | `EFFECTIVE` | `founder` | {rev} | 4.0.2 | اختبار | — |')
    return fn


case('N11-01', 'N11', 'اعتماد النسخة دون مراجع مستقل', [('E-DEC-NO-REVIEWER', 'DEC-2026-010')], True)(adopt('—'))
case('N11-02', 'N11', 'اعتماد النسخة بمراجع هو المصدر نفسه', [('E-DEC-NO-REVIEWER', 'DEC-2026-010')], True)(adopt('`founder`'))
U49NO = dec(23, 'u49_decision', {'features': ['U49']}, verdict='REJECTED')
case('N11-03', 'N11', 'رفض U49 مع بقاء مراجعه عليه', [('E-DEC-U49-REJECTED', 'Q015'), ('E-DEC-U49-REJECTED', 'T22')], True)(lambda f: f.records(U49NO))
case('N11-04', 'N11', 'عينة سليمة: قبول U49', [])(lambda f: f.records(dict(U49NO, verdict='APPROVED')))
case('N11-05', 'N11', 'قبول U36 مع تأجيل ترقية U46', [('E-DEC-RESEARCH', 'U36')], True)(
    lambda f: f.records(dec(24, 'research_promotion', {'features': ['U46']}, verdict='DEFERRED'), accepted('U36', 6)))
case('N11-06', 'N11', 'عينة سليمة: قبول U36 بعد ترقية U46', [])(
    lambda f: f.records(dec(24, 'research_promotion', {'features': ['U46']}), accepted('U36', 6)))
PA = dec(25, 'phase_acceptance', {'gates': ['GATE-1']})
case('N11-07', 'N11', 'استعمال قبول المرحلة إذنًا بالإصدار', [('E-DEC-TYPE', 'DEC-2026-025')], True)(
    lambda f: f.records(PA, wp('U06', 1, phase_acceptance='DEC-2026-025', release_authorization='DEC-2026-025', artifact_sha256=SHA64)))
case('N11-08', 'N11', 'استعمال قبول المرحلة إذنًا بالنشر', [('E-DEC-TYPE', 'DEC-2026-025')], True)(
    lambda f: f.records(PA, wp('U06', 1, deployment_authorization='DEC-2026-025', environment_id='staging-1')))
case('N11-09', 'N11', 'عينة سليمة: قبول مرحلة دون أي تفويض', [])(lambda f: f.records(PA, wp('U06', 1, phase_acceptance='DEC-2026-025')))
case('N11-10', 'N11', 'اعتمادية متعدية: قبول U38 دون ترقية U46', [('E-DEC-RESEARCH', 'U38')], True)(lambda f: f.records(accepted('U38', 6)))

case('N11-13', 'N11', 'عينة سليمة: قبول U40-full دون جواز U39 (المشروط جزء منه فقط)', [])(lambda f: f.records(accepted('U40-full', 3)))
case('N11-14', 'N11', 'عينة سليمة: قبول U47 المعتمدة على U40-full دون ترقية U39', [])(lambda f: f.records(accepted('U47', 3)))

# S: claims the document makes about itself (defects found in this round) -----------
case('S-01', 'S', 'إصدار المخطط في فقرة 20.7 يخالف المخططات', [('E-STMT-SCHEMA-VERSION', '')], True)(
    ln('إصداره `2.0.0` (كان `1.0.0` في 4.0.1)', '20.7', ('إصداره `2.0.0` (كان', 'إصداره `1.0.0` (كان')))


@case('S-02', 'S', 'نطاق الإضافات في 0.8 أقصر من المستعمل', [('E-STMT-RANGE', '')], True)
def _(f):
    i = f.find('| تصحيحات 4.0.2 وإضافاتها |', '0.8'); f.raw(i, f.swap(i, ('`A17`', '`A16`')))


case('S-03', 'S', 'إغفال Q089 وQ091 من صف U43-full في 23.1', [('E-PKG-ADDENDUM', 'U43-full')], True)(
    ln('| U43-full | 4 |', '23.1', ('· Q089، Q091، PS-64 ·', '· PS-64 ·')))
case('S-04', 'S', 'نسبة تغطية قبل حسم المقام', [('E-STMT-PERCENT', '')], True)(
    ln('| تغطية التصميم |', '22.17', ('العدد 0 من 966 مرشحًا؛ النسبة غير معرّفة قبل حسم الانطباق', '0% من 966')))


@case('S-05', 'S', 'عدد الأسطر المحفوظة في 24.11 غير صحيح', [('E-STMT-COUNT', '')], True)
def _(f):
    f.recount(identical=1); f.save()


# composite -----------------------------------------------------------------------
@case('C-01', 'C', 'عينة مركبة من ستة عيوب مستقلة',
      [('E-RIDX-OWNER', 'Q016'), ('E-PKG-PHASE', 'U49-full'), ('E-REG-OWNER', 'TC-A01-P'), ('E-JSON-SCHEMA', 'phase_acceptance'),
       ('E-INV-PAYLOAD', ''), ('E-STRUCT-LINK', 'no-such-anchor-402'), ('E-PRES-LOST', 'base:')])
def _(f):
    f.launder(swap_index(f)); ln('| U49-full | 3 |', '23.1', ('U15، U24-core |', 'U15، U24-full |'))(f)
    ln('"phase_acceptance": null', '20.5', ('null', 'false'))(f); f.append_marked('إحالة [اختبار](#no-such-anchor-402).')
    a, b = fence(f); i = next(k for k in range(a, b) if '625' in f.L[k]); f.raw(i, f.L[i].replace('625', '626', 1))
    f.patch('TC-A01-P', evidence_wp='U27')


# ------------------------------------------------------------------------- runner
def classify(p, report):
    """Never read a crash, a timeout or an unreadable report as a rejection."""
    if p is None:
        return 'TIMEOUT', {}
    if p.returncode not in VERDICT:
        return 'TOOL_FAILURE', {}
    if p.returncode == 13:
        return 'REPORT_WRITE_FAILURE', {}
    try:
        with open(report, encoding='utf-8') as fh:
            j = json.load(fh)
    except (OSError, ValueError):
        return 'TOOL_FAILURE', {}
    if j.get('exit_code') != p.returncode or j.get('verdict') != VERDICT[p.returncode]:
        return 'INCONSISTENT_REPORT', j
    return j['verdict'], j


def execute(validator, root, repo, extra=(), env=None, timeout=180, report=None):
    report = report or os.path.join(root, '_report.json')
    cmd = [sys.executable, validator, root, '--mode', 'strict', '--report', report, '--repo', repo, *extra]
    t0 = time.time()
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=timeout,
                           env=dict(os.environ, PYTHONUTF8='1', PYTHONDONTWRITEBYTECODE='1', **(env or {})))
    except subprocess.TimeoutExpired:
        p = None
    kind, j = classify(p, report)
    return dict(cmd=['python'] + [os.path.basename(validator)] + ['<sample>' if x == root else '<repo>' if x == repo else
                                                                  x.replace(root, '<sample>') for x in cmd[2:]],
                kind=kind, exit=None if p is None else p.returncode, report=j, stdout='' if p is None else p.stdout[-600:],
                stderr='' if p is None else p.stderr[-600:], seconds=round(time.time() - t0, 2))


def run_case(t, src, repo, tmp, first):
    root = os.path.join(tmp, t['id'])
    out = dict(id=t['id'], group=t['group'], desc=t['desc'], laundered=t['laundered'], expected=t['verdict'], expect=t['expect'])
    try:
        f = Fixture(src, root)
        out['clean_sha256'] = f.digest()
        t['fn'](f)
        out['sample_sha256'] = f.digest()
        need(out['sample_sha256'] != out['clean_sha256'], 'sample identical to the clean tree')
    except (SetupError, StopIteration, OSError, KeyError) as e:
        shutil.rmtree(root, ignore_errors=True)
        return dict(out, observed='ENV_SETUP_FAILURE', exit=None, codes=[], ok=False, why=f'{type(e).__name__}: {e}', corrected='NOT_RUN', runs=[])
    r = execute(VALIDATOR, root, repo, f.args)
    errs = r['report'].get('errors', [])
    codes = sorted({e['code'] for e in errs})
    why = []
    if r['kind'] != t['verdict']:
        why.append(f'verdict {r["kind"]}')
    for code, frag in t['expect']:
        if not any(e['code'] == code and frag in str(e.get('id')) for e in errs):
            why.append(f'no {code} for {frag or "any id"}')
    if t['laundered'] and any(c.startswith('E-PRES-') for c in codes):
        why.append('preservation noise: ' + ', '.join(c for c in codes if c.startswith('E-PRES-')))
    if t['laundered'] and 'E-STMT-COUNT' in codes and t['id'] != 'AC-S-05':
        why.append('laundering left E-STMT-COUNT')
    want = [n for k, n in META if 'AC-' + k == t['id']]
    if want and f'base:{want[0]:04d}' not in [str(e.get('id')) for e in errs if e['code'] == 'E-PRES-LOST']:
        why.append(f'loss not attributed to base:{want[0]}')
    lost = [e for e in errs if e['code'] == 'E-PRES-LOST']
    out.update(observed=r['kind'], exit=r['exit'], codes=codes, errors=len(errs), first_errors=errs[:6], lost=len(lost), runs=[r])
    r['report'] = {k: r['report'].get(k) for k in ('verdict', 'exit_code', 'error_count', 'error_codes')}
    if first and t['expect'] and not f.args:                    # the first validator has no --records / --previous
        q = execute(first, root, repo, [])
        out['first_validator'] = dict(exit=q['exit'], codes=q['report'].get('error_codes', []))
    corrected = ''
    if t['expect']:                                             # undo the defect and prove the sample passes again
        shutil.rmtree(root)
        g = Fixture(src, root)
        if g.digest() != out['clean_sha256']:
            why.append('corrected sample differs from the clean tree')
        c = execute(VALIDATOR, root, repo, [])
        corrected = c['kind']
        if corrected != 'PASS':
            why.append(f'corrected sample: {corrected}')
        c['report'] = {'verdict': c['report'].get('verdict')}
        out['runs'].append(c)
    shutil.rmtree(root, ignore_errors=True)
    return dict(out, ok=not why, why='; '.join(why), corrected=corrected)


def tool_failures(src, repo, tmp):
    """N12: the validator itself breaks. None of these may be classified as a correct rejection."""
    rows = []

    def one(tid, desc, expected, prepare=lambda f: None, validator=VALIDATOR, **kw):
        root = os.path.join(tmp, tid)
        f = Fixture(src, root)
        prepare(f)
        r = execute(validator, root, repo, f.args, **kw)
        r['report'] = {k: r['report'].get(k) for k in ('verdict', 'exit_code', 'error_codes')}
        rows.append(dict(id='AC-' + tid, group='N12', desc=desc, laundered=False, expected=expected, expect=[], observed=r['kind'], exit=r['exit'],
                         codes=r['report'].get('error_codes') or [], ok=r['kind'] == expected, why='' if r['kind'] == expected else r['stderr'][-200:],
                         corrected='', runs=[r], clean_sha256='', sample_sha256=''))
        shutil.rmtree(root, ignore_errors=True)
    one('N12-01', 'تعطل متعمد داخل المدقق', 'TOOL_FAILURE', env={'VCGF_INDEPENDENT_FAULT': 'crash'})
    one('N12-02', 'غياب الوثيقة', 'BLOCKED_MISSING_INPUT', drop(DOC))
    one('N12-03', 'تعليق المدقق وتجاوز المهلة', 'TIMEOUT', env={'VCGF_INDEPENDENT_FAULT': 'hang'}, timeout=15)
    one('N12-04', 'تعذر كتابة التقرير', 'REPORT_WRITE_FAILURE', report=os.path.join(tmp, 'no-such-dir', 'x', 'r.json'))
    broken = os.path.join(tmp, 'broken_validator.py')
    with open(broken, 'w', encoding='utf-8') as fh:
        fh.write('def main(:\n')
    one('N12-05', 'ملف مدقق تالف نحويًا', 'TOOL_FAILURE', validator=broken)
    one('N12-06', 'مخطط JSON تالف: خطأ بيانات لا تعطل', 'REJECTED', lambda f: f.write(S + 'schemas/wp_record.schema.json', '{"a": '))
    one('N12-07', 'غياب المراجع المثبت (4.0.1)', 'BLOCKED_MISSING_INPUT', drop(BASE))
    t = dict(id='AC-N12-08', group='N12', desc='فشل إعداد العينة يُصنف فشل بيئة', expect=[('E-X', '')], laundered=False, verdict='REJECTED',
             fn=lambda f: f.find('نص لا وجود له في الوثيقة'))
    r = run_case(t, src, repo, tmp, None)
    rows.append(dict(r, expected='ENV_SETUP_FAILURE', expect=[], ok=r['observed'] == 'ENV_SETUP_FAILURE' and not r['ok'], why=''))
    return rows


def rejection_graph(src):
    """N11: both U49 variants of the package graph, computed here from the final document."""
    f = Fixture(src, tempfile.mkdtemp(prefix='vcgf-graph-'))
    a, b = f.section('23.1')
    P = {}
    for l in f.L[a:b]:
        c = [x.strip() for x in l.strip().strip('|').split('|')]
        if len(c) == 5 and re.fullmatch(r'W00|U\d\d(?:-core|-full)?', c[0]) and c[0] not in P and not c[0].startswith(('U39', 'U41', 'U42', 'U46')):
            P[c[0]] = (int(c[1][0]), re.findall(r'W00|U\d\d(?:-core|-full)?', c[2]))
    shutil.rmtree(f.root, ignore_errors=True)
    rej = {k: v for k, v in P.items() if not k.startswith('U49')}
    rej['REGISTER-ALT'] = (2, ['U43-core', 'U17'])
    rows = []
    for tid, name, g in (('N11-11', 'القبول', P), ('N11-12', 'الرفض مع حزمة سجل بديلة في المرحلة 2', rej)):
        bad = [(k, d) for k, (p, ds) in g.items() for d in ds if d in g and g[d][0] > p]
        bad += [(k, d) for k, (p, ds) in g.items() for d in ds if d not in g and not d.startswith('U46')]
        done = set()
        while True:
            n = [k for k in g if k not in done and all(d in done or d not in g for d in g[k][1])]
            if not n:
                break
            done.update(n)
        ok = not bad and len(done) == len(g)
        rows.append(dict(id='AC-' + tid, group='N11', desc=f'رسم الحزم في مسار {name}: لا حلقة ولا اعتماد مبكر', laundered=False, expected='PASS', expect=[],
                         observed='PASS' if ok else 'REJECTED', exit='', codes=[], ok=ok, why=str(bad[:4]) if bad else '', corrected='', runs=[],
                         clean_sha256='', sample_sha256=''))
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('root'); ap.add_argument('repo'); ap.add_argument('out')
    ap.add_argument('--jobs', type=int, default=4); ap.add_argument('--only', default=''); ap.add_argument('--first')
    a = ap.parse_args()
    src, repo = os.path.abspath(a.root), os.path.abspath(a.repo)
    os.makedirs(a.out, exist_ok=True)
    tmp = tempfile.mkdtemp(prefix='vcgf-acc-')
    try:
        root = os.path.join(tmp, 'clean')
        Fixture(src, root)
        clean = execute(VALIDATOR, root, repo)
        rows = [dict(id='CLEAN', group='CLEAN', desc='النسخة السليمة في الوضع الصارم', laundered=False, expected='PASS', expect=[], observed=clean['kind'],
                     exit=clean['exit'], codes=clean['report'].get('error_codes', []), ok=clean['kind'] == 'PASS', why='', corrected='',
                     first_errors=clean['report'].get('errors', [])[:20], runs=[dict(clean, report={'checks': clean['report'].get('checks')})],
                     clean_sha256='', sample_sha256='')]
        with cf.ThreadPoolExecutor(a.jobs) as ex:
            rows += ex.map(lambda t: run_case(t, src, repo, tmp, a.first and os.path.abspath(a.first)), [t for t in T if t['id'].startswith('AC-' + a.only)])
        if 'N12'.startswith(a.only):
            rows += tool_failures(src, repo, tmp)
        if 'N11'.startswith(a.only):
            rows += rejection_graph(src)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    env = f'Python {platform.python_version()}; {platform.system()} {platform.release()}'
    with open(VALIDATOR, 'rb') as fh:
        vsha = hashlib.sha256(fh.read()).hexdigest()
    with open(os.path.join(a.out, 'revision-4.0.2-acceptance-tests.csv'), 'w', encoding='utf-8', newline='') as fh:
        w = csv.writer(fh)
        w.writerow(['test_id', 'group', 'deliberate_change', 'registered_in_24_10', 'expected_result', 'expected_errors', 'observed_result', 'observed_codes',
                    'exit_code', 'corrected_sample', 'test_verdict', 'reason', 'clean_sha256', 'sample_sha256', 'first_validator_exit',
                    'first_validator_codes', 'environment', 'validator_sha256', 'evidence'])
        for r in rows:
            fv = r.get('first_validator') or {}
            w.writerow([r['id'], r['group'], r['desc'], 'yes' if r['laundered'] else 'no', r['expected'], ' '.join(f'{c}:{i}' for c, i in r['expect']),
                        r['observed'], ' '.join(r['codes']), r['exit'], r['corrected'], 'PASS' if r['ok'] else 'FAIL', r['why'], r.get('clean_sha256', ''),
                        r.get('sample_sha256', ''), fv.get('exit', ''), ' '.join(fv.get('codes', [])), env, vsha, f'acceptance-logs.jsonl#{r["id"]}'])
    with open(os.path.join(a.out, 'acceptance-logs.jsonl'), 'w', encoding='utf-8', newline='\n') as fh:
        for r in rows:
            fh.write(json.dumps(r, ensure_ascii=False, sort_keys=True) + '\n')
    faulty = [r for r in rows if r['expect']]
    s = {'$comment': 'SPDX-FileCopyrightText: 2026 Eng. Hamada Sami; SPDX-License-Identifier: Apache-2.0', 'environment': env, 'validator_sha256': vsha,
         'total': len(rows), 'pass': sum(r['ok'] for r in rows), 'fail': sum(not r['ok'] for r in rows), 'faulty_samples': len(faulty),
         'faulty_rejected_for_expected_reason': sum(r['ok'] for r in faulty), 'faulty_passed_undetected': sum(r['observed'] == 'PASS' for r in faulty),
         'laundered_samples': sum(r['laundered'] for r in faulty), 'clean_controls': sum(r['expected'] == 'PASS' for r in rows),
         'tool_failure_tests': sum(r['group'] == 'N12' for r in rows)}
    if a.first:
        fv = [r for r in faulty if 'first_validator' in r]
        s['first_validator_compared'] = len(fv)
        s['first_validator_missed'] = sorted(r['id'] for r in fv if r['first_validator']['exit'] not in (10, 12))
    with open(os.path.join(a.out, 'acceptance-summary.json'), 'w', encoding='utf-8', newline='\n') as fh:
        json.dump(s, fh, ensure_ascii=False, indent=1)
    print(json.dumps(s, ensure_ascii=False, indent=1))
    for r in rows:
        if not r['ok']:
            print('FAIL', r['id'], r['observed'], r['exit'], '|', r['why'], '|', ' '.join(r['codes']))
    return 1 if s['fail'] else 0


if __name__ == '__main__':
    sys.exit(main())
