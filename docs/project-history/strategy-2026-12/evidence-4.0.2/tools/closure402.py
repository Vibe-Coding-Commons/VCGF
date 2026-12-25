# VCGF — Vibe Coding Governance Framework
# SPDX-FileCopyrightText: 2026 Eng. Hamada Sami
# SPDX-License-Identifier: Apache-2.0
# Founder & Maintainer: Eng. Hamada Sami
"""Findings closure table for Revision 4.0.2.

Every non-heading, non-table-header line of the review notes gets a row (RN-Lnn).
D01-D30 get a regression row each; new gaps H01-H10 and repository gaps G25-G29
are listed too. A status of VERIFIED_FIXED is only kept when every cited test
passed on the final document; otherwise it is downgraded to
IMPLEMENTED_NOT_VERIFIED. AC-* tests come from independent/acceptance_r402.py, O* from the
first suite (defects of the 4.0.1 auditor), other names are checks of the independent validator.

usage: closure402.py ROOT MUTATION_CSV ACCEPTANCE_CSV VALIDATION_JSON OUT_CSV
"""
import csv, json, re, sys

# id: (note_type, requirement, status, where, corrections, tests, residual)
RN = {
 5: ('recommendation', '3.2', 'OPEN', '0.7.2', 'A05', 'decisions', 'اعتماد المحتوى للتخطيط وإقرار U49 وجرد W00 قرارات للمؤسس؛ لا سجل لها'),
 11: ('confirmation', '7', 'VERIFIED_FIXED', 'r401/ في الأرشيف', '', 'byte_restorability', ''),
 12: ('confirmation', '7', 'VERIFIED_FIXED', 'prepare_inputs.py', '', 'rebuild', ''),
 13: ('confirmation', '7', 'VERIFIED_FIXED', 'build402.py', '', 'rebuild', ''),
 14: ('confirmation', '1', 'PARTIALLY_FIXED', '19.3 دون تغيير', '', 'preservation', 'إصلاحات المستودع G25–G29 لم تُنفذ ولم تُختبر'),
 15: ('confirmation', '3.3', 'VERIFIED_FIXED', '23.1', 'K06 K09 K29', 'AC-N04-01 AC-N04-02 AC-N04-03 AC-N04-04 AC-N04-05 AC-N04-06 AC-N04-07 AC-N04-08 AC-N04-09 AC-N04-10 AC-N11-13', ''),
 16: ('confirmation', '7', 'VERIFIED_FIXED', '22.18 و22.20 و14.12.2 و14.13', '', 'AC-N03-01 AC-N03-02 AC-N09-01 AC-N09-02 AC-N09-03 AC-N09-04 AC-N09-05 AC-N09-06 AC-N09-07 AC-N09-08', ''),
 17: ('confirmation', '3.7', 'VERIFIED_FIXED', '22.17.1', 'A10', 'branch_register', ''),
 18: ('confirmation', '7', 'VERIFIED_FIXED', '10.x سياج النموذج', '', 'AC-N10-01 AC-N10-02 AC-N10-03', 'لم يُشغَّل النموذج في متصفح'),
 20: ('information', '11', 'NO_ACTION_REQUIRED', 'تقرير 4.0.2', '', '', 'استُعملت الأوزان نفسها في تقييم 4.0.2'),
 24: ('information', '5', 'NO_ACTION_REQUIRED', '', '', '', ''),
 28: ('tool_defect', '4/N01', 'VERIFIED_FIXED', 'المدققان', '', 'O01 AC-N01-01 AC-N01-02 AC-N01-03 AC-N01-04 AC-N01-05 AC-N01-06 AC-N01-07 AC-N01-08', ''),
 29: ('tool_defect', '4/N02', 'VERIFIED_FIXED', 'المدققان', '', 'O02 AC-N02-01 AC-N02-02 AC-N02-03 AC-N02-04 AC-N02-05 AC-N02-06', ''),
 30: ('tool_defect', '4/N03', 'VERIFIED_FIXED', 'المدققان', '', 'O03 AC-N03-01 AC-N03-02', ''),
 31: ('tool_defect', '4/N04', 'VERIFIED_FIXED', 'المدققان', '', 'O04 AC-N04-01 AC-N04-02 AC-N04-03 AC-N04-04 AC-N04-05 AC-N04-06 AC-N04-07 AC-N04-08 AC-N04-09 AC-N04-10', ''),
 32: ('tool_defect', '4/N05', 'VERIFIED_FIXED', 'المدققان', '', 'O05 AC-N05-01 AC-N05-02 AC-N05-03 AC-N05-04 AC-N05-05 AC-N05-06 AC-N05-07 AC-N05-08 AC-N05-09 AC-N05-10 AC-N05-11 AC-N05-12 AC-N05-13 AC-N05-14 AC-N05-15', ''),
 33: ('tool_defect', '4/N06', 'VERIFIED_FIXED', 'المدققان', '', 'O06 AC-N06-01 AC-N06-02 AC-N06-03 AC-N06-04 AC-N06-05 AC-N06-06', ''),
 34: ('tool_defect', '4/N07', 'VERIFIED_FIXED', 'المدققان والمخططات', '', 'O07 AC-N07-01 AC-N07-02 AC-N07-03 AC-N07-04 AC-N07-05 AC-N07-06 AC-N07-07 AC-N07-08 AC-N07-09 AC-N07-10 AC-N07-11 AC-N07-12 AC-N07-13 AC-N07-14 AC-N07-15 AC-N07-16 AC-N07-17 AC-N07-18 AC-N07-19 AC-N07-20', ''),
 35: ('tool_defect', '3.6/N08', 'VERIFIED_FIXED', 'branch_store.py و22.17.2', 'A10 K24', 'O08 AC-N08-01 AC-N08-02 AC-N08-03 AC-N08-04 AC-N08-05 AC-N08-06 AC-N08-07', ''),
 39: ('information', '4', 'NO_ACTION_REQUIRED', '', '', '', ''),
 41: ('tool_defect', '4', 'VERIFIED_FIXED', 'المدققان والمخططات', '', 'AC-N07-01 AC-N07-02 AC-N07-03 AC-N07-04 AC-N07-05', ''),
 42: ('tool_defect', '4', 'VERIFIED_FIXED', 'المدققان', '', 'AC-N03-01 AC-N04-01 AC-N05-01 AC-N09-03', ''),
 43: ('tool_defect', '4/N12', 'VERIFIED_FIXED', 'المدققان', '', 'AC-N12-01 AC-N12-02 AC-N12-03 AC-N12-04 AC-N12-05 AC-N12-06 AC-N12-07 AC-N12-08', ''),
 44: ('tool_defect', '3.6', 'VERIFIED_FIXED', 'build_r4.py (نسخة 4.0.2) وbranch_store.py', '', 'AC-N08-01 AC-N08-02', ''),
 50: ('document', '3.2', 'VERIFIED_FIXED', '0.7 و0.7.1 و0.7.2', 'K10 K11 K12 A04 A05', 'AC-N07-06 AC-N07-07 AC-N07-08 AC-N07-09 AC-N07-10 AC-N07-11 AC-N07-12 AC-N07-13 AC-N07-14 AC-N07-15 AC-N07-16 AC-N07-17 AC-N11-01 AC-N11-02 AC-N11-07 AC-N11-08 AC-N11-09', 'النموذج موثق ومتحقق في الوثيقة؛ لا آلية قرار في المستودع بعد'),
 51: ('document', '3.3', 'VERIFIED_FIXED', '15.9 و23.1 و23.2', 'K15 K30 A11 A12', 'AC-N11-03 AC-N11-04 AC-N11-11 AC-N11-12', ''),
 52: ('document', '3.4', 'DOCUMENTATION_FIXED', '20.7 والأمثلة', 'K16 K17 K18 K19 K20 K21 K31 K32 K33 K34 K35', 'AC-S-01 AC-N07-02', 'قاعدة ترحيل wp_record موثقة ومخططها منشور؛ أداة ترحيل wp_record لم تُكتب'),
 53: ('document', '3.5', 'DOCUMENTATION_FIXED', '14.3 و22.16 و22.16.1 و23.6', 'K14 K22 K23 A07 A08 A09 A13', 'AC-N05-10 AC-N05-11 AC-N05-12 AC-N05-13 AC-N05-14 AC-N05-15', 'منع استنتاج القرار من الأثر قاعدة موثقة؛ لا منتِج قرار حقيقي يُختبر'),
 54: ('document', '3.7', 'VERIFIED_FIXED', '12.1 و22.17 و22.17.1', 'K13 K24 K25 K26 K27 K28 A10', 'branch_register AC-S-04', ''),
 55: ('document', '3.1', 'DOCUMENTATION_FIXED', 'المقدمة و0.6 و24.7.1', 'K04 K05 K06 K08 K09 A03 A14', 'preservation', ''),
 56: ('document', '3.2', 'DOCUMENTATION_FIXED', '0.7.2 وتقرير 4.0.2', 'A04 A05', 'decisions', 'تقرير 4.0.1 المؤرشف لم يُعدل؛ التوضيح في تقرير 4.0.2'),
 60: ('assignment', 'كل الأقسام', 'IMPLEMENTED_NOT_VERIFIED', 'الحزمة كاملة', '', 'final_gate', 'يحسمها البوابة النهائية في تقرير 4.0.2'),
 62: ('limitation', '10', 'OPEN', '0.7.2', '', '', 'لم يُعيَّن مراجع بشري مستقل وفق 17.6'),
 64: ('confirmation', '1', 'VERIFIED_FIXED', 'build402.py وprepare_inputs.py', '', 'byte_restorability', ''),
}
H = {
 'H01': ('new_gap', '3.3', 'VERIFIED_FIXED', '23.1 (U40-full)', 'K29', 'AC-N04-07 AC-N11-13', ''),
 'H02': ('new_gap', '3.1', 'DOCUMENTATION_FIXED', '24.7.1', 'A14', 'rebuild', ''),
 'H03': ('new_gap', '3.2', 'DOCUMENTATION_FIXED', '0.8', 'K12', 'preservation', ''),
 'H04': ('new_gap', '4', 'VERIFIED_FIXED', 'المدققان', '', 'AC-N02-04 AC-N10-02', ''),
 'H05': ('new_gap', '3.4', 'VERIFIED_FIXED', '20.7', 'K36', 'AC-S-01', ''),
 'H06': ('new_gap', '3.8', 'VERIFIED_FIXED', '23.1 (U43-full)', 'K30', 'AC-S-03', ''),
 'H07': ('new_gap', '3.8', 'VERIFIED_FIXED', '0.8', 'A06', 'AC-S-02', ''),
 'H08': ('new_gap', '6', 'VERIFIED_FIXED', 'apply_to_repo.sh و.gitattributes وأدوات البناء', '', 'rebuild', 'إعادة توليد القوائم وسجل توافق جديد يعتمده صاحب المستودع قبل الإيداع'),
 'H09': ('new_gap', '2', 'VERIFIED_FIXED', 'r402.py وtrace402.py والمدقق الثاني', '', 'AC-N01-05', 'المدقق الأول ما زال يقارن مجموعات'),
 'H10': ('new_gap', '3.1', 'VERIFIED_FIXED', '24.11', 'A15', 'AC-S-05', ''),
}
G = {g: ('repository_gap', 'قيود التفويض', 'OPEN', 'المستودع', '', '', 'خارج التفويض: لا تعديل للمستودع') for g in ('G25', 'G26', 'G27', 'G28', 'G29')}
D_REPO = {'D16': 'G25', 'D17': 'G26', 'D18': 'G27', 'D28': 'G28', 'D29': 'G29'}
D_TEST = {'D02': 'AC-N04-01 AC-N04-05', 'D03': 'AC-N04-07 AC-N04-08', 'D04': 'AC-N05-10 AC-N05-13', 'D06': 'AC-N04-03', 'D09': 'AC-N07-01 AC-N07-02',
          'D10': 'AC-N11-03', 'D11': 'AC-N03-01', 'D12': 'AC-N05-01', 'D13': 'AC-N10-01 AC-N10-02', 'D22': 'AC-N09-01 AC-N09-02', 'D27': 'AC-N09-04'}
FIELDS = ['finding_id', 'source', 'source_line', 'note_type', 'summary', 'requirement', 'status', 'where_fixed',
          'correction_ids', 'test_ids', 'tests_passed', 'residual']


NOTES = 'docs/project-history/strategy-2026-12/r401/revision-4.0.1-review-notes.ar.md.txt'      # original text starts on line 12


def main(root, mut, acc, val, out):
    doc = f'{root}/docs/strategy/vcgf-unified-master-blueprint.ar.md'
    mt = {r['Test ID']: r['Test Result'] for r in csv.DictReader(open(mut, encoding='utf-8', newline='')) if r['Test ID'].startswith('O')}
    mt.update({r['test_id']: r['test_verdict'] for r in csv.DictReader(open(acc, encoding='utf-8', newline=''))})
    vj = json.load(open(val, encoding='utf-8'))
    checks = vj['validators']['independent-strict']['checks']
    special = {'preservation': vj['proofs']['in_body_completeness']['ok'] and checks['preservation'] == 'PASS',
               'byte_restorability': vj['proofs']['byte_restorability']['ok'],
               'rebuild': vj['rebuild']['identical'],
               'final_gate': vj['final_gate']['status'] == 'VERIFIED'}

    def passed(tests):
        res = []
        for t in tests.split():
            if t in mt:
                res.append(mt[t] == 'PASS')          # an AC test already includes its corrected sample
            elif t in special:
                res.append(special[t])
            elif t in checks:
                res.append(checks[t] == 'PASS')
            else:
                res.append(False)
        return all(res) if res else None

    rows = []

    def add(fid, src, ln, spec, summary):
        nt, req, st, where, corr, tests, resid = spec
        ok = passed(tests)
        if st == 'VERIFIED_FIXED' and ok is not True:
            st = 'IMPLEMENTED_NOT_VERIFIED'
        if st == 'IMPLEMENTED_NOT_VERIFIED' and fid == 'RN-L60' and ok:
            st = 'VERIFIED_FIXED'
        rows.append(dict(finding_id=fid, source=src, source_line=ln, note_type=nt, summary=summary[:160], requirement=req,
                         status=st, where_fixed=where, correction_ids=corr, test_ids=tests,
                         tests_passed='' if ok is None else ('yes' if ok else 'no'), residual=resid))
    L = open(f'{root}/{NOTES}', encoding='utf-8').read().split('\n')[11:]
    for i, l in enumerate(L, 1):
        s = l.strip()
        if not s or s.startswith('#') or re.fullmatch(r'\|[-| ]+\|', s) or s.startswith(('| الفحص |', '| التجربة |', '| الموضع |')) or i in (1, 3):
            continue
        if i not in RN:
            sys.exit(f'review-notes line {i} has no closure entry: {s[:60]}')
        add(f'RN-L{i:02d}', 'review-notes-4.0.1', i, RN[i], re.sub(r'[*`|]', '', s).strip())
    for k, v in H.items():
        add(k, 'revision-4.0.2', '', v, {'H01': 'حافة نصية ضمنية من U40-full إلى U39', 'H02': 'جدول 24.7 من مدقق يخرج بالرمز 0',
                                         'H03': 'عدد أنواع القرار في 0.8', 'H04': 'تعطل المدقق أمام جدول ناقص وقسم مفقود',
                                         'H05': 'إصدار المخطط في افتتاح 20.7 يناقض المخططات', 'H06': 'صف U43-full يغفل Q089 وQ091',
                                         'H07': 'نطاق الإضافات في 0.8 أقصر من المستعمل', 'H08': 'الدمج يُسقط أرشيفات ZIP ويغيّر بايتات CSV، والبناء يفشل على Windows',
                                         'H09': 'فحص الرموز الحرجة لا يرى حذف نفي من سطر فيه نفيان', 'H10': 'جدول أعداد الحفظ في 24.11 لا يُجمع'}[k])
    D = open(doc, encoding='utf-8').read().split('\n')
    for l in D:
        m = re.match(r'^\| (C\d\d) \| تدقيق مستقل (D\d\d) \((P\d)\): ([^|]+)\|', l)
        if not m:
            continue
        c, d, p, title = m.groups()
        if d in D_REPO:
            spec = ('regression', '1', 'PARTIALLY_FIXED', f'{c} في 19.3', '', 'preservation', f'الجزء التحريري بلا تراجع؛ إصلاح المستودع {D_REPO[d]} مفتوح')
        else:
            spec = ('regression', '1', 'VERIFIED_FIXED' if d in D_TEST else 'DOCUMENTATION_FIXED', f'{c} في 19.3', '',
                    ('preservation ' + D_TEST.get(d, '')).strip(), 'لا تراجع: صف التصحيح منقول حرفيًا')
        add(d, 'revision-4.0.1-audit', c, spec, f'{p} {title.strip()}')
    for k, v in G.items():
        add(k, 'repository', '', v, 'فجوة مستودع مؤكدة ساكنًا')
    with open(out, 'w', encoding='utf-8', newline='') as fh:
        w = csv.DictWriter(fh, fieldnames=FIELDS); w.writeheader(); w.writerows(rows)
    agg = {}
    for r in rows:
        agg[r['status']] = agg.get(r['status'], 0) + 1
    print(len(rows), agg)


if __name__ == '__main__':
    main(*sys.argv[1:6])
