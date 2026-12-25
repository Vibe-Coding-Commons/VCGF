# VCGF — Vibe Coding Governance Framework
# SPDX-FileCopyrightText: 2026 Eng. Hamada Sami
# SPDX-License-Identifier: Apache-2.0
# Founder & Maintainer: Eng. Hamada Sami
"""Deterministic mutation generator and runner for Revision 4.0.2 (24.12).

Faulty samples are derived from the FINAL delivered tree (never from the
generator). The validator runs as a separate process; exit code, stdout and
stderr are captured. A faulty-sample test passes only when the validator's
outcome class AND every expected error code match. Crashes, timeouts, missing
inputs and report-write failures are classified separately and never count as
a correct rejection. O01-O08 first reproduce the review's experiments against
the 4.0.1 auditor.

usage: mutate_r402.py ROOT OLD401_WORK REPO OUT_DIR
"""
import concurrent.futures as cf, csv, datetime, hashlib, json, os, platform, re, shutil, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
VALIDATOR = os.path.join(HERE, 'validate_r402.py')
DOC = 'docs/strategy/vcgf-unified-master-blueprint.ar.md'
WORK = 'docs/strategy/vcgf-local-branch-register.csv'
TPL = 'docs/strategy/branch-register/vcgf-branch-template.csv'
RUNLOG = 'docs/strategy/branch-register/vcgf-branch-run-log.csv'
TOOL_VERSION = '4.0.2-validator-1'
SHA_A = 'a' * 40
SHA_E = 'e' * 64


class SetupError(Exception):
    pass


def sha(p):
    return hashlib.sha256(open(p, 'rb').read()).hexdigest() if os.path.exists(p) else ''


def rd(fx, rel):
    return open(os.path.join(fx, rel), encoding='utf-8').read()


def wr(fx, rel, t):
    open(os.path.join(fx, rel), 'w', encoding='utf-8', newline='').write(t)


def R(fx, old, new, rel=DOC):
    t = rd(fx, rel)
    if t.count(old) != 1:
        raise SetupError(f'target occurs {t.count(old)} times: {old[:60]}')
    wr(fx, rel, t.replace(old, new))


def row_sub(fx, start, old, new, rel=DOC):
    L = rd(fx, rel).split('\n')
    idx = [i for i, l in enumerate(L) if l.startswith(start)]
    if len(idx) != 1 or L[idx[0]].count(old) != 1:
        raise SetupError(f'row {start[:40]} / {old}')
    L[idx[0]] = L[idx[0]].replace(old, new)
    wr(fx, rel, '\n'.join(L))


def section_line(fx, num, pred):
    L = rd(fx, DOC).split('\n')
    a = next(i for i, l in enumerate(L) if re.match(rf'#+ {re.escape(num)} ', l))
    lv = len(re.match('#+', L[a]).group(0))
    for i in range(a + 1, len(L)):
        if re.match(r'#+ ', L[i]) and len(re.match('#+', L[i]).group(0)) <= lv:
            break
        if pred(L[i]) and L.count(L[i]) == 1:
            return L, i
    raise SetupError(f'no line in {num}')


def R23(fx, old, new):
    L = rd(fx, DOC).split('\n')
    a = next(i for i, l in enumerate(L) if l.startswith('### 23.1 '))
    b = next(i for i in range(a + 1, len(L)) if L[i].startswith('### '))
    hits = [i for i in range(a, b) if old in L[i]]
    if len(hits) != 1 or L[hits[0]].count(old) != 1:
        raise SetupError(f'23.1 target occurs {len(hits)} times: {old[:50]}')
    L[hits[0]] = L[hits[0]].replace(old, new)
    wr(fx, DOC, '\n'.join(L))


def add_2412(fx, text):
    """Append text at the end of 24.12 (a 4.0.2 region, so preservation is not involved)."""
    R(fx, '`revision-4.0.2-validation-results.json` و`revision-4.0.2-mutation-tests.csv` في حزمة التسليم.',
      '`revision-4.0.2-validation-results.json` و`revision-4.0.2-mutation-tests.csv` في حزمة التسليم.\n\n' + text)


def csv_edit(fx, rel, fn):
    with open(os.path.join(fx, rel), encoding='utf-8', newline='') as fh:
        r = csv.DictReader(fh); rows = list(r); cols = r.fieldnames
    rows, cols = fn(rows, cols)
    with open(os.path.join(fx, rel), 'w', encoding='utf-8', newline='') as fh:
        w = csv.DictWriter(fh, fieldnames=cols, lineterminator='\r\n'); w.writeheader(); w.writerows(rows)


def set_row(rel, bid, **kv):
    def f(rows, cols):
        hit = [r for r in rows if r['branch_id'] == bid]
        if len(hit) != 1:
            raise SetupError(bid)
        hit[0].update(kv)
        return rows, cols
    return lambda fx: csv_edit(fx, rel, f)


def design_a01(fx, drop=None):
    vals = dict(applicability='APPLICABLE', design_status='DESIGNED', input='synthetic invoice list', runner='tests/adaptive/a01',
                expected_effect='list renders', prohibited_effect='no write', faulty_sample='broken list', evidence_plan='ev/a01-p.json')
    if drop:
        vals[drop] = ''
    vals['design_hash'] = hashlib.sha256('\x1f'.join(vals[k] for k in ['input', 'runner', 'expected_effect', 'prohibited_effect', 'faulty_sample', 'evidence_plan']).encode()).hexdigest()
    set_row(WORK, 'TC-A01-P', **vals)(fx)
    return vals['design_hash']


def run_row(fx, **kv):
    base = dict(branch_id='TC-A01-P', rule_version='1', implementation_sha=SHA_A, environment_id='ci-synthetic', attempt='1',
                execution_status='RUN', test_result='PASS', observed_decision='ALLOW', enforcement_outcome='', observed_effect='NONE',
                evidence_validity='VALID', conformance_status='PASS', evidence_ref='ev/a01-p.json', evidence_sha256=SHA_E,
                design_hash='', recorded_at='2026-12-25T00:00:00Z')
    base.update(kv)
    csv_edit(fx, RUNLOG, lambda rows, cols: (rows + [base], cols))


WP = {"record_type": "wp_record", "record_schema_version": "2.0.0", "document_revision": "4.0.2", "work_package_id": "U06",
      "phase": 1, "status": "NOT_STARTED", "tests": [{"id": "TC-U06-P", "execution_status": "NOT_RUN", "test_result": None,
      "observed_decision": None, "evidence_ref": None}], "conformance_status": "NOT_TESTED", "phase_acceptance": None,
      "release_authorization": None, "deployment_authorization": None, "synthetic": True}
DEC = {"record_type": "decision_record", "record_schema_version": "2.0.0", "decision_id": "DEC-2026-090",
       "decision_type": "phase_acceptance", "verdict": "APPROVED", "effect_status": "EFFECTIVE", "scope": {"gate": "GATE-1"},
       "authority": "gate owner", "approver_id": "gate-owner", "reviewer_id": "reviewer-x", "decided_at": "2026-12-20T00:00:00Z",
       "effective_from": "2026-12-20T00:00:00Z", "expires_at": None, "revoked_by": None, "supersedes": None,
       "superseded_by": None, "evidence_refs": ["gate-1-report"], "conditions": []}


def js(*objs):
    return '\n\n'.join('```json\n' + json.dumps(o, ensure_ascii=False, indent=2) + '\n```' for o in objs)


def wp(**kv):
    o = json.loads(json.dumps(WP)); o.update(kv); return o


def dec(**kv):
    o = json.loads(json.dumps(DEC)); o.update(kv); return o


def first_sq(fx):
    L, i = section_line(fx, '0.14', lambda l: len(l) > 80 and not l.startswith(('|', '#', '-', '*إضافة')))
    del L[i]; wr(fx, DOC, '\n'.join(L))


def drop_neg(fx):
    L, i = section_line(fx, '4.4', lambda l: ' لا ' in l and not l.startswith('|'))
    L[i] = L[i].replace(' لا ', ' ', 1); wr(fx, DOC, '\n'.join(L))


def merge_two(fx):
    L = rd(fx, DOC).split('\n')
    i = next(k for k, l in enumerate(L) if l.startswith('2. **الترقيم الداخلي للملحق يخصه.**'))
    L[i] = L[i] + ' ' + L[i + 1][3:]; del L[i + 1]; wr(fx, DOC, '\n'.join(L))


def drop_cell(fx):
    row_sub(fx, '| B5 | واجهة التكامل والحصص | 8 |', '| واجهة التكامل والحصص | 8 |', '| واجهة التكامل والحصص |')


def rm(rel):
    return lambda fx: os.remove(os.path.join(fx, rel))


def swap_q(fx):
    row_sub(fx, '| `U11-full` | 2 | 93 |', 'Q016', 'Q020')
    row_sub(fx, '| `U24-full` | 4 | 38 |', 'Q020، Q029', 'Q016، Q029')


def dup_keep_count(fx):
    def f(rows, cols):
        rows = [r for r in rows if r['branch_id'] != 'TC-A02-P']
        rows.append(dict(next(r for r in rows if r['branch_id'] == 'TC-A01-P')))
        return rows, cols
    csv_edit(fx, WORK, f)


def drop_col(fx):
    csv_edit(fx, WORK, lambda rows, cols: ([{k: v for k, v in r.items() if k != 'design_hash'} for r in rows],
                                            [c for c in cols if c != 'design_hash']))


def dec_row(row):
    return lambda fx: R(fx, '| — | `document_adoption` | لا سجل |', row + '\n| — | `document_adoption` | لا سجل |')


def inv_byte(fx):
    L = rd(fx, DOC).split('\n')
    a = L.index('````html')
    k = next(i for i in range(a + 1, len(L)) if '625' in L[i])
    L[k] = L[k].replace('625', '626', 1); wr(fx, DOC, '\n'.join(L))


def inv_nofence(fx):
    L = rd(fx, DOC).split('\n')
    a = L.index('````html'); del L[a]; wr(fx, DOC, '\n'.join(L))


def inv_script(fx):
    L = rd(fx, DOC).split('\n')
    a = L.index('````html'); L.insert(a, '<script>alert(1)</script>'); L.insert(a + 1, ''); wr(fx, DOC, '\n'.join(L))


U49F = '| U49-full | 3 | U49-core، U11-full، U15، U24-core |'
TESTS = [
 # id, group, requirement, finding, description, expected class, expected codes, mutation
 ('N01-01', 'N01', 'R-5/N01', 'RN-L28', 'حذف سطر من دليل الجودة في 0.14', 'REJECTED', ['E-PRES-LOST'], first_sq),
 ('N01-02', 'N01', 'R-5/N01', 'RN-L28', 'حذف أداة نفي «لا» من سطر في 4.4', 'REJECTED', ['E-PRES-LOST'], drop_neg),
 ('N01-03', 'N01', 'R-5/N01', 'RN-L28', 'تغيير حد رقمي: 21 نية إلى 22', 'REJECTED', ['E-PRES-LOST'], lambda fx: R(fx, '| الموجّه | 21 نية مغلقة', '| الموجّه | 22 نية مغلقة')),
 ('N01-04', 'N01', 'R-5/N01', 'RN-L28', 'حذف خلية إلزامية من صف B5', 'REJECTED', ['E-STRUCT-TABLE-SHAPE', 'E-PRES-LOST'], drop_cell),
 ('N01-05', 'N01', 'R-5/N01', 'RN-L28', 'دمج سطرين من 0.6 في موضع واحد بلا توثيق', 'REJECTED', ['E-PRES-LOST'], merge_two),
 ('N02-01', 'N02', 'R-5/N02', 'RN-L29', 'رابط داخلي إلى مرساة غير موجودة', 'REJECTED', ['E-STRUCT-LINK-BROKEN'], lambda fx: add_2412(fx, '[مرجع](#no-such-anchor-402)')),
 ('N02-02', 'N02', 'R-5/N02', 'RN-L29', 'مرساة مكررة op-preserve', 'REJECTED', ['E-STRUCT-ANCHOR-DUP'], lambda fx: add_2412(fx, '<a id="op-preserve"></a>')),
 ('N02-03', 'N02', 'R-5/N02', 'RN-L29', 'حذف عنوان قسم إلزامي 22.17.2', 'REJECTED', ['E-STRUCT-SECTION-MISSING'], lambda fx: R(fx, '#### 22.17.2 قالب الفروع وبيانات العمل وسجل التشغيل\n', '')),
 ('N02-04', 'N02', 'R-5/N02', 'RN-L29', 'كسر ترتيب العناوين: 24.11 صار 24.13', 'REJECTED', ['E-STRUCT-HEADING-ORDER'], lambda fx: R(fx, '### 24.11 إغلاق', '### 24.13 إغلاق')),
 ('N02-05', 'N02', 'R-5/N02', 'RN-L29', 'تغيير عدد خلايا صف في جدول 24.12', 'REJECTED', ['E-STRUCT-TABLE-SHAPE'], lambda fx: R(fx, '| 12 | مدخل مفقود |', '| 12 | مدخل مفقود | زائد |')),
 ('N03-01', 'N03', 'R-5/N03', 'RN-L30', 'تبديل Q016 وQ020 بين U11-full وU24-full في الفهرس العكسي فقط', 'REJECTED', ['E-RINDEX-MEMBERS'], swap_q),
 ('N04-01', 'N04', 'R-3.3/N04', 'RN-L31', 'U49-full يعتمد على U24-full في الجدول', 'REJECTED', ['E-DEP-ORDER', 'E-DEP-INVARIANT'], lambda fx: R23(fx, U49F, U49F.replace('U24-core', 'U24-full'))),
 ('N04-02', 'N04', 'R-3.3/N04', 'RN-L31', 'الاعتماد نفسه في النص وحده', 'REJECTED', ['E-DEP-TEXT-CLAIM'], lambda fx: add_2412(fx, 'U49-full يعتمد على U24-full في هذا المثال.')),
 ('N04-03', 'N04', 'R-3.3/N04', 'RN-L31', 'حلقة: U49-core يعتمد على U49-full', 'REJECTED', ['E-DEP-CYCLE'], lambda fx: R23(fx, '| U49-core | 2 | U43-core، U17 |', '| U49-core | 2 | U43-core، U17، U49-full |')),
 ('N04-04', 'N04', 'R-3.3/N04', 'RN-L31', 'حذف اعتماد U24-core من U49-full', 'REJECTED', ['E-DEP-INVARIANT'], lambda fx: R23(fx, U49F, '| U49-full | 3 | U49-core، U11-full، U15 |')),
 ('N04-05', 'N04', 'R-3.3/N04', 'RN-L31', 'حزمة مبكرة تعتمد على لاحقة: U24-core على U43-full', 'REJECTED', ['E-DEP-ORDER'], lambda fx: R(fx, '| U24-core | 1 | U04، U11-core |', '| U24-core | 1 | U04، U11-core، U43-full |')),
 ('N04-06', 'N04', 'R-3.3/N04', 'RN-L31', 'فرض جواز U39 في GATE-3 دون RFC', 'REJECTED', ['E-GATE-RESEARCH'], lambda fx: R(fx, 'دون أي ادعاء جواز قبل اعتماد RFC البند U39', 'مع جواز موقّع إلزامي من U39')),
 ('N05-01', 'N05', 'R-3.6/N05', 'RN-L32', 'تغيير مالك TC-A01-P', 'REJECTED', ['E-REG-OWNER'], set_row(WORK, 'TC-A01-P', evidence_wp='U27')),
 ('N05-02', 'N05', 'R-3.6/N05', 'RN-L32', 'تغيير بوابة TC-A01-P', 'REJECTED', ['E-REG-GATE'], set_row(WORK, 'TC-A01-P', first_evidence_gate='GATE-2')),
 ('N05-03', 'N05', 'R-3.6/N05', 'RN-L32', 'DESIGNED بلا مدخل', 'REJECTED', ['E-REG-DESIGN-INCOMPLETE'], lambda fx: design_a01(fx, drop='input')),
 ('N05-04', 'N05', 'R-3.6/N05', 'RN-L32', 'NOT_RUN مع PASS في سجل التشغيل', 'REJECTED', ['E-RUN-NOTRUN-RESULT'], lambda fx: run_row(fx, execution_status='NOT_RUN')),
 ('N05-05', 'N05', 'R-3.6/N05', 'RN-L32', 'PASS بلا دليل', 'REJECTED', ['E-RUN-NO-EVIDENCE'], lambda fx: run_row(fx, design_hash=design_a01(fx), evidence_ref='', evidence_sha256='')),
 ('N05-06', 'N05', 'R-3.6/N05', 'RN-L32', 'نتيجة تشغيل بلا بصمة تنفيذ', 'REJECTED', ['E-RUN-NO-IMPL-SHA'], lambda fx: run_row(fx, design_hash=design_a01(fx), implementation_sha='')),
 ('N06-01', 'N06', 'R-3.6/N06', 'RN-L33', 'حذف سجل العمل CSV', 'BLOCKED_MISSING_INPUT', ['E-INPUT-MISSING'], rm(WORK)),
 ('N06-02', 'N06', 'R-3.6/N06', 'RN-L33', 'حذف فرع وتكرار آخر مع بقاء العدد', 'REJECTED', ['E-REG-DUP', 'E-REG-MISSING-BRANCH'], dup_keep_count),
 ('N06-03', 'N06', 'R-3.6/N06', 'RN-L33', 'معرّف فرع مجهول', 'REJECTED', ['E-REG-UNKNOWN'], set_row(WORK, 'TC-A01-P', branch_id='TC-A99-P')),
 ('N06-04', 'N06', 'R-3.6/N06', 'RN-L33', 'إسقاط عمود إلزامي design_hash', 'REJECTED', ['E-REG-COLUMN'], drop_col),
 ('N06-05', 'N06', 'R-3.6/N06', 'RN-L33', 'فرع يشير إلى مرجع غير موجود', 'REJECTED', ['E-REG-REF'], set_row(WORK, 'TC-A01-P', ref='A99')),
 ('N07-01', 'N07', 'R-3.4/N07', 'RN-L34', 'record_type مجهول', 'REJECTED', ['E-JSON-RECORD-TYPE'], lambda fx: add_2412(fx, js(wp(record_type='wp_recordx')))),
 ('N07-02', 'N07', 'R-3.4/N07', 'RN-L34', 'phase_acceptance منطقي', 'REJECTED', ['E-JSON-PHASE-BOOL', 'E-JSON-SCHEMA'], lambda fx: add_2412(fx, js(wp(phase_acceptance=False)))),
 ('N07-03', 'N07', 'R-3.2/N07', 'RN-L50', 'تفويض غير نافذ (ملغى)', 'REJECTED', ['E-SEM-AUTH-NOT-EFFECTIVE'], lambda fx: add_2412(fx, js(dec(decision_id='DEC-2026-091', decision_type='release_authorization', artifact_sha256=SHA_E, effect_status='REVOKED', revoked_by='DEC-2026-092'), wp(release_authorization='DEC-2026-091')))),
 ('N07-04', 'N07', 'R-3.5/N07', 'RN-L53', 'نتيجة بلا دليل في JSON', 'REJECTED', ['E-SEM-RESULT-NO-EVIDENCE'], lambda fx: add_2412(fx, js(wp(tests=[{"id": "TC-U06-P", "execution_status": "RUN", "test_result": "PASS", "observed_decision": "DENY", "evidence_ref": None}])))),
 ('N07-05', 'N07', 'R-3.2/N07', 'RN-L50', 'موافقة منتهية ما زالت EFFECTIVE', 'REJECTED', ['E-DEC-EXPIRED-EFFECTIVE', 'E-SEM-AUTH-NOT-EFFECTIVE'], lambda fx: add_2412(fx, js(dec(expires_at='2026-06-30T00:00:00Z'), wp(phase_acceptance='DEC-2026-090', status='ACCEPTED')))),
 ('N07-06', 'N07', 'R-3.2/N07', 'RN-L50', 'قبول المرحلة مستعمل تفويض نشر', 'REJECTED', ['E-SEM-AUTH-WRONG-TYPE'], lambda fx: add_2412(fx, js(dec(), wp(deployment_authorization='DEC-2026-090')))),
 ('N08-08', 'N08', 'R-3.6/N08', 'RN-L35', 'فقد بيانات تصميم يدوية يكشفه المدقق عبر سجل التشغيل', 'REJECTED', ['E-RUN-DESIGN-MISMATCH'], lambda fx: run_row(fx, design_hash='f' * 64)),
 ('N09-01', 'N09', 'R-7/N09', 'RN-L16', 'تبديل مرجعين بين دفعتين', 'REJECTED', ['E-BATCH-MEMBERS'], lambda fx: (row_sub(fx, '| B1 |', 'Q016،', 'PS-03،'), row_sub(fx, '| B2 |', 'PS-03،', 'Q016،'))),
 ('N09-02', 'N09', 'R-7/N09', 'RN-L16', 'إفساد صلة X مع بقاء الأعداد', 'REJECTED', ['E-TX-X-MEMBERS'], lambda fx: row_sub(fx, '| X01 | ترحيل مؤسستين |', 'U24-full، U49-full', 'U24-full، U27')),
 ('N09-03', 'N09', 'R-7/N09', 'RN-L16', 'إفساد مالك رحلة T مع بقاء الأعداد', 'REJECTED', ['E-TX-OWNER'], lambda fx: R(fx, '| T02 | `U49-full` · GATE-3 |', '| T02 | `U27` · GATE-3 |')),
 ('N09-04', 'N09', 'R-7/N09', 'RN-L16', 'تكرار مرجع في دفعتين', 'REJECTED', ['E-BATCH-DUP'], lambda fx: row_sub(fx, '| B2 |', 'PS-03،', 'Q016، PS-03،')),
 ('N09-05', 'N09', 'R-7/N09', 'RN-L16', 'إسقاط مرجع مع بقاء العدد', 'REJECTED', ['E-BATCH-MEMBERS', 'E-BATCH-COUNT'], lambda fx: row_sub(fx, '| B1 |', 'Q016، ', '')),
 ('N09-06', 'N09', 'R-3.3/N09', 'RN-L51', 'ملكية الدليل الجزئي صارت قبولًا نهائيًا للرحلة', 'REJECTED', ['E-TX-OWNERSHIP-AS-ACCEPTANCE'], lambda fx: section_append(fx, '22.19', 'تتولى U49-full قبول نهائي للرحلات الست.')),
 ('N10-01', 'N10', 'R-7/N10', 'RN-L18', 'تغيير بايت في حمولة الفواتير', 'REJECTED', ['E-INV-PAYLOAD'], inv_byte),
 ('N10-02', 'N10', 'R-7/N10', 'RN-L18', 'حذف سياج HTML', 'REJECTED', ['E-INV-FENCE'], inv_nofence),
 ('N10-04', 'N10', 'R-7/N10', 'RN-L18', 'عنصر تنفيذي خارج السياج في قسم النموذج', 'REJECTED', ['E-INV-EXEC'], inv_script),
 ('N11-01', 'N11', 'R-3.2/N11', 'RN-L56', 'اعتماد نسخة بلا مراجع مستقل', 'REJECTED', ['E-DEC-NO-REVIEWER'], dec_row('| `DEC-2026-004` | `document_adoption` | `APPROVED` | `EFFECTIVE` | `founder` | — | 4.0.2 | اختبار | — |')),
 ('N11-02', 'N11', 'R-3.3/N11', 'RN-L51', 'رفض U49 مع بقاء المراجع عليه', 'REJECTED', ['E-DEC-U49-REJECTED-OWNER'], dec_row('| `DEC-2026-005` | `u49_decision` | `REJECTED` | `EFFECTIVE` | `founder` | — | U49 | اختبار | — |')),
 ('N11-03', 'N11', 'R-3.3/N11', 'RN-L15', 'تأجيل U46 مع قبول U36', 'REJECTED', ['E-DEC-RESEARCH-DEPENDENT'], lambda fx: (dec_row('| `DEC-2026-006` | `research_promotion` | `DEFERRED` | `EFFECTIVE` | `founder` | — | U46 | اختبار | — |')(fx), add_2412(fx, js(dec(), wp(work_package_id='U36', phase=6, status='ACCEPTED', phase_acceptance='DEC-2026-090'))))),
 ('N11-04', 'N11', 'R-3.3/N11', 'H01', 'غياب RFC: جواز U40-full بلا قيد', 'REJECTED', ['E-DEP-TEXT-IMPLICIT'], lambda fx: R(fx, 'جزء الجواز مشروط: لا يُقبل ولا يدخل GATE-3 قبل RFC البند U39 وقبول حزمته (حافة مشروطة)', 'والجواز بعد اعتماد U39')),
 ('N11-05', 'N11', 'R-3.2/N11', 'RN-L50', 'قبول المرحلة صار إذن إصدار', 'REJECTED', ['E-SEM-AUTH-WRONG-TYPE'], lambda fx: add_2412(fx, js(dec(), wp(release_authorization='DEC-2026-090')))),
 ('N11-06', 'N11', 'R-3.2/N11', 'RN-L50', 'استثناء منتهٍ ما زال نافذًا', 'REJECTED', ['E-DEC-EXPIRED-EFFECTIVE'], lambda fx: add_2412(fx, js(dec(decision_id='DEC-2026-093', decision_type='exception_grant', expires_at='2026-06-30T00:00:00Z', conditions=['alt control'])))),
]


def section_append(fx, num, text):
    L, i = section_line(fx, num, lambda l: len(l) > 40 and not l.startswith(('|', '#', '<')))
    L[i] = L[i] + ' ' + text
    wr(fx, DOC, '\n'.join(L))


COMPOSITE = ('N00-CMP', 'COMPOSITE', 'R-5', 'RN-L28–RN-L35', 'عينة مركبة: N01-01 وN03-01 وN05-01 وN07-02 وN10-01 معًا',
             'REJECTED', ['E-PRES-LOST', 'E-RINDEX-MEMBERS', 'E-REG-OWNER', 'E-JSON-PHASE-BOOL', 'E-INV-PAYLOAD'],
             lambda fx: [t[7](fx) for t in TESTS if t[0] in ('N01-01', 'N03-01', 'N05-01', 'N07-02', 'N10-01')])
N12 = [  # id, desc, expected class, setup(fx)->(env, report_path, timeout)
 ('N12-01', 'تعطل المدقق (حقن خطأ)', 'TOOL_FAILURE', lambda fx: ({'VCGF_VALIDATOR_FAULT': 'crash'}, None, 120)),
 ('N12-02', 'مدخل مفقود: الوثيقة', 'BLOCKED_MISSING_INPUT', lambda fx: (os.remove(os.path.join(fx, DOC)) or {}, None, 120)),
 ('N12-03', 'انتهاء المهلة', 'TIMEOUT', lambda fx: ({'VCGF_VALIDATOR_FAULT': 'hang'}, None, 8)),
 ('N12-04', 'تعذر كتابة تقرير النتائج', 'REPORT_WRITE_FAILURE', lambda fx: ({}, os.path.join(fx, 'no-such-dir', 'r.json'), 120)),
 ('N12-05', 'فشل تهيئة البيئة: هدف الطفرة غير موجود', 'ENV_SETUP_FAILURE', None),
 ('N12-06', 'ملف مخطط تالف يعطل الأداة', 'TOOL_FAILURE', lambda fx: (open(os.path.join(fx, 'docs/strategy/schemas/wp_record.schema.json'), 'w').write('{broken') and {}, None, 120)),
]
CLASS = {0: 'PASSED_VALIDATION', 10: 'REJECTED', 11: 'BLOCKED_UNDECIDED', 12: 'BLOCKED_MISSING_INPUT', 13: 'REPORT_WRITE_FAILURE'}


def run_validator(fx, repo, env_extra=None, report=None, timeout=120):
    report = report or os.path.join(fx, '_report.json')
    env = {'PATH': os.environ['PATH'], 'LC_ALL': 'C.UTF-8', 'PYTHONUTF8': '1', **(env_extra or {})}
    t0 = time.time()
    try:
        p = subprocess.run([sys.executable, '-I', VALIDATOR, fx, '--mode', 'strict', '--report', report, '--repo', repo],
                           capture_output=True, text=True, encoding='utf-8', timeout=timeout, env=env, cwd='/')
        code, out, err = p.returncode, p.stdout, p.stderr
        cls = CLASS.get(code, 'TOOL_FAILURE')
    except subprocess.TimeoutExpired:
        code, out, err, cls = None, '', 'timeout', 'TIMEOUT'
    codes = []
    if cls in ('REJECTED', 'BLOCKED_MISSING_INPUT', 'BLOCKED_UNDECIDED', 'PASSED_VALIDATION') and os.path.exists(report):
        codes = json.load(open(report, encoding='utf-8'))['error_codes']
    return cls, code, codes, out[-400:], err[-400:], round(time.time() - t0, 2)


def fixture(root, tmp, tid):
    fx = os.path.join(tmp, tid)
    shutil.copytree(root, fx, ignore=shutil.ignore_patterns('evidence-4.0.2', '*.zip'))
    return fx


def primary(fx):
    return sha(os.path.join(fx, DOC)) + '|' + sha(os.path.join(fx, WORK)) + '|' + sha(os.path.join(fx, RUNLOG))


def one(root, tmp, repo, t, env_name):
    tid, grp, req, fid, desc, exp, codes, fn = t
    rows = []
    fx = fixture(root, tmp, tid)
    base = primary(fx)
    ts = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds')
    try:
        fn(fx)
    except SetupError as e:
        rows.append(row(tid, req, fid, tid, base, '', desc, exp, codes, 'ENV_SETUP_FAILURE', [], '', 'NOT_RUN', 'FAIL', str(e), env_name, ts, 0))
        return rows
    mut = primary(fx)
    cls, code, got, out, err, dur = run_validator(fx, repo)
    ok = cls == exp and set(codes) <= set(got) and mut != base
    rows.append(row(tid, req, fid, tid, base, mut, desc, exp, codes, cls, got, code, 'RUN', 'PASS' if ok else 'FAIL',
                    f'logs/mutation/mutation-logs.jsonl#{tid}', env_name, ts, dur))
    json.dump({'stdout': out, 'stderr': err, 'codes': got}, open(os.path.join(tmp, f'{tid}.log.json'), 'w'), ensure_ascii=False)
    # corrected sample: restore the mutated files from the clean tree and rerun
    for rel in (DOC, WORK, RUNLOG, TPL):
        shutil.copy2(os.path.join(root, rel), os.path.join(fx, rel))
    fixed = primary(fx)
    cls2, code2, got2, _, _, dur2 = run_validator(fx, repo)
    ok2 = cls2 == 'PASSED_VALIDATION' and fixed == base
    rows.append(row(tid + '-C', req, fid, tid, base, fixed, 'العينة المصححة بعد: ' + desc, 'PASSED_VALIDATION', [], cls2, got2, code2,
                    'RUN', 'PASS' if ok2 else 'FAIL', f'logs/mutation/mutation-logs.jsonl#{tid}', env_name, ts, dur2))
    shutil.rmtree(fx)
    return rows


def row(tid, req, fid, fix, bsha, msha, desc, exp, ecodes, act, acodes, code, ex, res, ev, env, ts, dur):
    return {'Test ID': tid, 'Requirement ID': req, 'Finding ID': fid, 'Fixture ID': fix, 'Baseline SHA-256': bsha,
            'Mutated SHA-256': msha, 'Mutation Description': desc, 'Expected Result': exp,
            'Expected Error Code': ' '.join(ecodes), 'Actual Result': act, 'Actual Error Code': ' '.join(acodes),
            'Exit Code': '' if code is None else code, 'Execution Status': ex, 'Test Result': res, 'Evidence Reference': ev,
            'Environment': env, 'Tool Version': TOOL_VERSION, 'Timestamp': ts, 'Duration': dur}


def n08(root, tmp, env_name):
    """Persistence tests of the generator-side store (in-process, isolated copies)."""
    sys.path.insert(0, HERE)
    import branch_store as BS
    out = []
    ts = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds')
    d = os.path.join(tmp, 'N08'); os.makedirs(d)
    tpl, w, rl = (os.path.join(d, x) for x in ('t.csv', 'w.csv', 'r.csv'))
    for s, t in ((TPL, tpl), (WORK, w), (RUNLOG, rl)):
        shutil.copy2(os.path.join(root, s), t)
    rows = BS.read(w)
    a = next(r for r in rows if r['branch_id'] == 'TC-A01-P')
    a.update(applicability='APPLICABLE', design_status='DESIGNED', input='i', runner='r', expected_effect='e', prohibited_effect='p',
             faulty_sample='f', evidence_plan='ev', design_rule_version='1')
    a['design_hash'] = BS.design_hash(a)
    BS.atomic_write(w, BS._dump(rows, BS.WORK_COLS))
    BS.append_run(rl, dict(branch_id='TC-A01-P', rule_version='1', implementation_sha=SHA_A, environment_id='ci', attempt='1',
                           execution_status='RUN', test_result='PASS', observed_decision='ALLOW', evidence_ref='ev', evidence_sha256=SHA_E,
                           design_hash=a['design_hash'], recorded_at=ts))
    before_w, before_r = sha(w), sha(rl)

    def rec(tid, desc, ok, note=''):
        out.append(row(tid, 'R-3.6/N08', 'RN-L35', 'N08', before_w, sha(w), desc + (f' · {note}' if note else ''), 'PRESERVED', [],
                       'PRESERVED' if ok else 'NOT_PRESERVED', [], '', 'RUN', 'PASS' if ok else 'FAIL', 'logs/mutation/mutation-logs.jsonl#N08', env_name, ts, 0))
    BS.sync(tpl, w)
    x = next(r for r in BS.read(w) if r['branch_id'] == 'TC-A01-P')
    rec('N08-01', 'التصميم اليدوي يبقى بعد إعادة التوليد', x['input'] == 'i' and x['design_status'] == 'DESIGNED' and sha(w) == before_w)
    rec('N08-02', 'النتيجة السابقة تبقى بعد إعادة التوليد', sha(rl) == before_r)
    t = BS.read(tpl)
    next(r for r in t if r['branch_id'] == 'TC-A01-P')['rule_version'] = '2'
    BS.atomic_write(tpl, BS._dump(t, BS.TEMPLATE_COLS))
    BS.sync(tpl, w)
    x = next(r for r in BS.read(w) if r['branch_id'] == 'TC-A01-P')
    rec('N08-03', 'تغيّر إصدار القاعدة يفرض إعادة التقييم دون محو التاريخ', x['reevaluation'] == 'REEVALUATION_REQUIRED' and x['input'] == 'i'
        and x['design_rule_version'] == '1' and sha(rl) == before_r)
    shutil.copy2(os.path.join(root, WORK), w); shutil.copy2(os.path.join(root, RUNLOG), rl)
    back = BS.rollback_401(w, rl).encode()
    arch = open(os.path.join(root, 'docs/project-history/strategy-2026-12/r401/vcgf-local-branch-register-4.0.1.csv'), 'rb').read()
    rec('N08-04', 'الرجوع إلى صيغة 4.0.1 بلا فقد', back == arch)
    lost = [dict(r) for r in BS.read(w)]
    lost0 = [dict(r) for r in lost]
    lost0[0]['input'] = 'manual'
    try:
        BS.check_preserved(lost0, lost)
        rec('N08-05', 'كشف الفقد المتعمد عند الدمج', False)
    except BS.DataLossError:
        rec('N08-05', 'كشف الفقد المتعمد عند الدمج', True, 'DataLossError')
    snap = sha(w)
    try:
        BS.atomic_write(w, 'garbage', _fail_before_replace=True)
    except KeyboardInterrupt:
        pass
    rec('N08-06', 'انقطاع أثناء الحفظ يترك الملف السابق سليمًا', sha(w) == snap)
    shutil.copy2(os.path.join(root, TPL), tpl)
    for _ in range(3):
        BS.sync(tpl, w)
    rows = BS.read(w)
    rec('N08-07', 'تكرار الدمج ثلاث مرات بلا تكرار ولا فقد', sha(w) == snap and len(rows) == 966 and len({r['branch_id'] for r in rows}) == 966)
    return out


def old_tests(old, tmp, env_name):
    """Reproduce the review's eight experiments on the 4.0.1 auditor (audit_r401.py)."""
    out = []
    ts = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds')
    exps = [
     ('O01', 'حذف جملة من دليل الجودة', lambda w: _ol(w, 'del_sq'), lambda a, c: a['unexplained_total'] > 0 and c == 0),
     ('O02', 'رابط إلى مرساة غير موجودة', lambda w: _ol(w, 'badlink'), lambda a, c: bool(a['checks']['missing_anchor_targets']) and c == 0),
     ('O03', 'تبديل Q016 وQ020 في الفهرس العكسي فقط', lambda w: _ol(w, 'swap'), lambda a, c: a['checks']['reverse_index']['equal_to_matrix'] is True and c == 0),
     ('O04', 'U24-core إلى U24-full في اعتماديات U49-full', lambda w: _ol(w, 'dep'), lambda a, c: a['checks']['dag']['acyclic'] and not a['checks']['dag']['phase_viol'] and c == 0),
     ('O05', 'تغيير مالك A01-P وبوابته وDESIGNED بلا مدخل وNOT_RUN مع PASS', lambda w: _ol(w, 'csv'), lambda a, c: a['checks']['branch_register'] == {'rows': 966, 'unique': 966, 'refs': 322} and c == 0),
     ('O06', 'تشغيل المدقق دون CSV', lambda w: _ol(w, 'nocsv'), lambda a, c: 'branch_register' not in a['checks'] and c == 0),
     ('O07', 'نوع سجل مجهول وphase_acceptance false', lambda w: _ol(w, 'json'), lambda a, c: all(x['ok'] for x in a['checks']['json_examples']) and c == 0),
     ('O08', 'مدخل يدوي في سجل الفروع داخل مجلد البناء ثم إعادة البناء', None, None)]
    for tid, desc, fn, reproduced in exps:
        w = os.path.join(tmp, tid)
        shutil.copytree(old, w)
        env = {'PATH': os.environ['PATH'], 'R4_WORKDIR': w, 'LC_ALL': 'C.UTF-8', 'PYTHONUTF8': '1'}
        docp = os.path.join(w, 'build', 'vcgf-unified-master-blueprint.ar.md')
        regp = os.path.join(w, 'build', 'vcgf-local-branch-register.csv')
        b = sha(docp) + '|' + sha(regp)
        if tid == 'O08':
            t = open(regp, encoding='utf-8').read().replace('TC-A01-P,A01,A,P,U24-full,GATE-4,NAMED,NOT_DESIGNED,PENDING,,',
                                                          'TC-A01-P,A01,A,P,U24-full,GATE-4,NAMED,NOT_DESIGNED,PENDING,manual-input,', 1)
            open(regp, 'w', encoding='utf-8', newline='').write(t)
            m = sha(docp) + '|' + sha(regp)
            p = subprocess.run([sys.executable, 'tools/build_r4.py'], cwd=w, env=env, capture_output=True, text=True, encoding='utf-8')
            ok = 'manual-input' not in open(regp, encoding='utf-8').read() and p.returncode == 0
            out.append(row(tid, 'R-4', 'RN-L35', tid, b, m, desc, 'DEFECT_REPRODUCED', [], 'DEFECT_REPRODUCED' if ok else 'NOT_REPRODUCED',
                           [], p.returncode, 'RUN', 'PASS' if ok else 'FAIL', f'logs/mutation/mutation-logs.jsonl#{tid}', env_name + ' · audit_r401', ts, 0))
            shutil.rmtree(w)
            continue
        fn(w)
        m = sha(docp) + '|' + sha(regp)
        t0 = time.time()
        p = subprocess.run([sys.executable, 'tools/audit_r401.py'], cwd=w, env=env, capture_output=True, text=True, encoding='utf-8')
        a = json.load(open(os.path.join(w, 'build', 'audit.json'), encoding='utf-8'))['data']
        ok = reproduced(a, p.returncode)
        out.append(row(tid, 'R-4', {'O01': 'RN-L28', 'O02': 'RN-L29', 'O03': 'RN-L30', 'O04': 'RN-L31', 'O05': 'RN-L32',
                                    'O06': 'RN-L33', 'O07': 'RN-L34'}[tid], tid, b, m, desc, 'DEFECT_REPRODUCED', [],
                       'DEFECT_REPRODUCED' if ok else 'NOT_REPRODUCED', [], p.returncode, 'RUN', 'PASS' if ok else 'FAIL',
                       f'logs/mutation/mutation-logs.jsonl#{tid}', env_name + ' · audit_r401', ts, round(time.time() - t0, 2)))
        shutil.rmtree(w)
    return out


def _ol(w, kind):
    docp = os.path.join(w, 'build', 'vcgf-unified-master-blueprint.ar.md')
    regp = os.path.join(w, 'build', 'vcgf-local-branch-register.csv')
    L = open(docp, encoding='utf-8').read().split('\n')
    if kind == 'del_sq':
        a = next(i for i, l in enumerate(L) if l.startswith('### 0.14 '))
        i = next(k for k in range(a + 1, len(L)) if len(L[k]) > 80 and not L[k].startswith(('|', '#', '-')))
        del L[i]
    elif kind == 'badlink':
        L[-2] = L[-2] + ' [x](#no-such-anchor-401)'
    elif kind == 'swap':
        i = next(k for k, l in enumerate(L) if l.startswith('| `U11-full` | 2 | 93 |')); L[i] = L[i].replace('Q016', 'Q020', 1)
        j = next(k for k, l in enumerate(L) if l.startswith('| `U24-full` | 4 | 38 |')); L[j] = L[j].replace('Q020، Q029', 'Q016، Q029', 1)
    elif kind == 'dep':
        i = next(k for k, l in enumerate(L) if l.startswith('| U49-full | 3 |')); L[i] = L[i].replace('U24-core |', 'U24-full |', 1)
    elif kind == 'csv':
        t = open(regp, encoding='utf-8').read()
        t = t.replace('TC-A01-P,A01,A,P,U24-full,GATE-4,NAMED,NOT_DESIGNED,PENDING,,',
                      'TC-A01-P,A01,A,P,U27,GATE-2,NAMED,DESIGNED,PENDING,,', 1)
        t = t.replace(',NOT_RUN,,,NOT_TESTED,\r\nTC-A01-N', ',NOT_RUN,PASS,,NOT_TESTED,\r\nTC-A01-N', 1)
        open(regp, 'w', encoding='utf-8', newline='').write(t)
    elif kind == 'nocsv':
        os.remove(regp)
    elif kind == 'json':
        i = next(k for k, l in enumerate(L) if l == '  "record_type": "local_trace_record",'); L[i] = '  "record_type": "mystery_record",'
        j = next(k for k, l in enumerate(L) if l == '  "phase_acceptance": "NOT_STARTED",'); L[j] = '  "phase_acceptance": false,'
    open(docp, 'w', encoding='utf-8', newline='\n').write('\n'.join(L))


def main(root, old, repo, outdir):
    os.makedirs(outdir, exist_ok=True)
    tmp = os.path.join(outdir, 'work'); shutil.rmtree(tmp, ignore_errors=True); os.makedirs(tmp)
    env_name = f'python {platform.python_version()} · {platform.system()} · pandoc {"yes" if shutil.which("pandoc") else "no"}'
    rows = old_tests(old, tmp, env_name)
    ts = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds')
    groups = sorted({t[1] for t in TESTS} | {'N12'})
    jobs = []
    with cf.ThreadPoolExecutor(max_workers=2) as ex:
        for g in groups:          # clean sample per group, built by the same fixture path
            jobs.append(ex.submit(lambda g=g: [_clean(root, tmp, repo, g, env_name)]))
        for t in TESTS + [COMPOSITE]:
            jobs.append(ex.submit(one, root, tmp, repo, t, env_name))
        res = [j.result() for j in jobs]
    for r in res:
        rows += r
    rows += n08(root, tmp, env_name)
    for tid, desc, exp, setup in N12:
        fx = fixture(root, tmp, tid)
        base = primary(fx)
        if setup is None:
            try:
                R(fx, 'نص غير موجود في الوثيقة 402-xyz', 'x')
                cls = 'MUTATION_APPLIED'
            except SetupError:
                cls = 'ENV_SETUP_FAILURE'
            rows.append(row(tid, 'R-6/N12', 'RN-L43', tid, base, base, desc, exp, [], cls, [], '', 'NOT_RUN',
                            'PASS' if cls == exp else 'FAIL', f'logs/mutation/mutation-logs.jsonl#{tid}', env_name, ts, 0))
            continue
        env, rep, to = setup(fx)
        cls, code, got, out, err, dur = run_validator(fx, repo, env_extra=env or {}, report=rep, timeout=to)
        json.dump({'stdout': out, 'stderr': err}, open(os.path.join(tmp, f'{tid}.log.json'), 'w'), ensure_ascii=False)
        rows.append(row(tid, 'R-6/N12', 'RN-L43', tid, base, primary(fx), desc, exp, [], cls, got, code, 'RUN',
                        'PASS' if cls == exp else 'FAIL', f'logs/mutation/mutation-logs.jsonl#{tid}', env_name, ts, dur))
    with open(os.path.join(outdir, 'revision-4.0.2-mutation-tests.csv'), 'w', encoding='utf-8', newline='') as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
    s = {'total': len(rows), 'pass': sum(r['Test Result'] == 'PASS' for r in rows), 'fail': sum(r['Test Result'] == 'FAIL' for r in rows),
         'not_run': sum(r['Execution Status'] == 'NOT_RUN' for r in rows)}
    faulty = [r for r in rows if r['Expected Result'] == 'REJECTED' or r['Expected Result'] == 'BLOCKED_MISSING_INPUT']
    s['faulty_samples'] = len(faulty)
    s['faulty_rejected_for_expected_reason'] = sum(r['Test Result'] == 'PASS' for r in faulty)
    s['faulty_passed_undetected'] = sum(r['Actual Result'] == 'PASSED_VALIDATION' for r in faulty)
    s['$comment'] = 'SPDX-FileCopyrightText: 2026 Eng. Hamada Sami; SPDX-License-Identifier: Apache-2.0'
    json.dump(s, open(os.path.join(outdir, 'mutation-summary.json'), 'w', encoding='utf-8', newline='\n'), indent=1)
    with open(os.path.join(outdir, 'mutation-logs.jsonl'), 'w', encoding='utf-8', newline='\n') as fh:
        for f in sorted(os.listdir(tmp)):
            if f.endswith('.log.json'):
                fh.write(json.dumps({'test': f[:-9], **json.load(open(os.path.join(tmp, f), encoding='utf-8'))}, ensure_ascii=False) + '\n')
    print(json.dumps(s))
    return 0 if s['fail'] == 0 else 1


def _clean(root, tmp, repo, g, env_name):
    tid = f'{g}-00'
    fx = fixture(root, tmp, tid)
    ts = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds')
    cls, code, got, out, err, dur = run_validator(fx, repo)
    r = row(tid, 'R-5', '', tid, primary(fx), primary(fx), f'عينة سليمة مقابلة للمجموعة {g}', 'PASSED_VALIDATION', [], cls, got, code,
            'RUN', 'PASS' if cls == 'PASSED_VALIDATION' else 'FAIL', f'logs/mutation/mutation-logs.jsonl#{tid}', env_name, ts, dur)
    shutil.rmtree(fx)
    return r


if __name__ == '__main__':
    sys.exit(main(*[os.path.abspath(x) for x in sys.argv[1:5]]))
