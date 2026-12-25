# SPDX-FileCopyrightText: 2026 Eng. Hamada Sami
# SPDX-License-Identifier: Apache-2.0
# VCGF — Vibe Coding Governance Framework · Revision 4.0.1 evidence tool
# Revision 4.0.1: corrections for the independent audit findings D01–D30.
import os, re, json, collections, csv, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import r3parse
L, K, S, SEC = r3parse.load()
REV = '4.0.1'

def cells(line):
    return [c.strip() for c in line.strip().strip('|').split('|')]

# ------------------------------------------------------------------ text edits on R3-carried lines
LINE_EDITS = {
    49: [('**النسخة النافذة لهذه الخطة هي Revision 4.0.**', '**النسخة النافذة لهذه الخطة هي Revision 4.0.1، متى صدر قرار اعتمادها وفق ⟦a:decide⟧.**')],
    5859: [('| U24-core ثم U24-full وU41 |', '| U24-core ثم U49-full (المرحلة 3) ثم U24-full (المرحلة 4) |')],
    6173: [('ويستلم U41 بعد U15 وU24-full. يختبر U41 اختيار', 'ويستلم U49-full المرجعين A02 وA11 بعد U15 وU24-core، ثم يعيد U24-full إثبات رحلتيهما الموسعة في المرحلة 4. يختبر U49-full اختيار')],
    6977: [('| تُعالج الفجوات في U41 بعد U24-full |', '| تُعالج الفجوات في U49-full بعد U24-core، ويعيد U24-full إثبات الرحلة الموسعة في المرحلة 4 |')],
    6877: [('**قراءة عمود R3.**', '**قراءة عمود الملاحق.**')],
    7070: [('لا تُحوّل إلى نجاح.', 'لا تُحوّل إلى نجاح. ويُسجل تعذر التنفيذ في `execution_status` دون نتيجة اختبار، ولا يرقّي الضمان (⟦a:pnf⟧).')],
    7160: [('وافتح صف U وحزمته في 23.1، وبنود المصدر المنطبقة في 22.2 واشتراطات البوابة في 23.2.',
            'وافتح صف الحزمة في 23.1، ثم صفها في 22.2 إن كانت في المرحلتين 0 و1 أو في 22.3 إن كانت في المرحلة 2 فما بعدها، ثم المراجع المحلية المسندة إليها في ⟦a:rindex⟧ واشتراطات بوابتها في 23.2. لا تنفّذ حزمة بحثية دون قرار RFC مسجل، ولا تعامل W00 صفًا في U.')],
}
REF_KEEP = {(7160, '22.2'), (7160, '22.3'), (7160, '23.1'), (7160, '23.2')}
JSON_EDITS = {}   # filled by json_edits()

def json_edits():
    """Unify the two R3 JSON examples with the record schema in 24 (D09)."""
    e = {}
    for n in range(7189, 7300):
        l = L[n-1]
        if '"document_revision": "3.0"' in l:
            e[n] = [('"document_revision": "3.0",', '"record_type": "wp_record",\n  "record_schema_version": "1.0.0",\n  "document_revision": "4.0.1",')]
        if '"observed": null,' in l:
            e[n] = [('"observed": null,', '"test_result": null,\n      "observed_decision": null,\n      "observed": null,')]
        if '"release_authorized": false,' in l:
            e[n] = [('  "release_authorized": false,', '  "derived_flags_note": "release_authorized and deployment_authorized are computed from the authorization objects, never stored",')]
        if '"deployment_authorized": false,' in l and n < 7300:
            e[n] = [('  "deployment_authorized": false,', '  "decision_refs": [],')]
    for n in range(7310, 7345):
        l = L[n-1]
        if '"source": "OPS",' in l:
            e[n] = [('"source": "OPS",', '"record_type": "local_trace_record",\n  "record_schema_version": "1.0.0",\n  "source": "OPS",')]
        if '"source_revision": "3.0"' in l:
            e[n] = [('"source_revision": "3.0"', '"source_revision": "4.0.1"')]
        if '"test_execution": "NOT_RUN",' in l:
            e[n] = [('"test_execution": "NOT_RUN",', '"execution_status": "NOT_RUN",\n  "test_result": null,\n  "observed_decision": null,')]
        if '"conformance": "NOT_TESTED",' in l:
            e[n] = [('"conformance": "NOT_TESTED",', '"conformance_status": "NOT_TESTED",')]
        if '"release_authorized": false,' in l:
            e[n] = [('"release_authorized": false,', '"release_authorization": null,')]
        if '"deployment_authorized": false' in l:
            e[n] = [('"deployment_authorized": false', '"deployment_authorization": null')]
    return e
JSON_EDITS = json_edits()

GATE_FIX = {
    7011: [('passport بين تكاملين، drift وcontext integrity وinterop؛',
            'مقارنة قرارات وتقريرين على متجهات ثابتة عبر موصلين مع إعادة تقييم الأدلة، دون أي ادعاء جواز قبل اعتماد RFC البند U39؛ drift وcontext integrity؛ توافق المتجهات العامة الثابتة، واختبارات U46-core بعد RFC فقط؛')],
    7012: [('regression selection مع critical suite؛', 'regression selection يدوي يثبت فيه U26 وU43-full قائمة الأثر والمجموعة الحرجة قبل أي أتمتة U42، مع critical suite؛')],
    7013: [('dashboard/OPA كل منهما اختياري مستقل؛', 'dashboard/OPA كل منهما اختياري مستقل، وتأجيل اللوحة U28-full يؤجل U45-full أو يقصره على مؤشرات بلا لوحة مركزية بقرار معلل؛')],
}

# ------------------------------------------------------------------ data helpers
def matrix_assign():
    rows = r3parse.matrix_rows()
    a = {}
    for k, v in rows.items():
        wp = v[0]['wps'][0]; g = v[0]['gates'][0]
        if wp == 'U41': wp, g = 'U49-full', 'GATE-3'
        if wp == 'U42': wp, g = 'U43-full', 'GATE-4'
        a[k] = dict(wp=wp, gate=g, r3wp=v[0]['wps'][0], r3gate=v[0]['gates'][0])
    return a
MA = matrix_assign()

def expand(tok):
    m = re.match(r'^([A-Z]+-?)(\d+)–\1?(\d+)$', tok)
    if m:
        p, a, b = m.group(1), int(m.group(2)), int(m.group(3)); w = len(m.group(2))
        return ['%s%0*d' % (p, w, i) for i in range(a, b+1)]
    return [tok]

def t_rows():
    out = []
    for n in range(4711, 4735):
        l = L[n-1]
        m = re.search(r'`TC-(T\d\d)`', l)
        if not m: continue
        c = cells(l)
        rules = []
        for tok in re.findall(r'\[([A-Z]+-\d\d(?:–[A-Z]+-\d\d)?)\]\(#op-tc', c[1]):
            rules += expand(tok)
        wp = re.search(r'\[`([UW]\d\d(?:-core|-full)?)`\]', c[2]).group(1)
        g = re.search(r'GATE-\d', c[2]).group(0)
        r3wp, r3g = wp, g
        if wp == 'U41': wp, g = 'U49-full', 'GATE-3'
        out.append(dict(t=m.group(1), rules=rules, wp=wp, gate=g, r3wp=r3wp, r3gate=r3g))
    return out
TR = t_rows()

def x_rows():
    out = []
    for n in range(4606, 4616):
        l = L[n-1]
        if not l.startswith('| X'): continue
        c = cells(l)
        wps = [w.strip() for w in c[3].split('،')]
        wps = ['U49-full' if w == 'U41' else w for w in wps]
        out.append(dict(x=c[0], wps=wps))
    return out
XR = x_rows()

# ------------------------------------------------------------------ blocks
def rindex_block():
    by = collections.defaultdict(list)
    for k, v in MA.items(): by[v['wp']].append(k)
    tby = collections.defaultdict(list)
    for t in TR: tby[t['wp']].append(t['t'])
    xby = collections.defaultdict(list)
    for x in XR:
        for w in x['wps']: xby[w].append(x['x'])
    import auth_blocks as B
    def ph(w):
        n = B.DAG['nodes'].get(w)
        return n['phase'] if n else '—'
    keys = sorted(set(by) | set(tby) | set(xby), key=lambda w: (-len(by.get(w, [])), w))
    out = ['### ⟦new:rindex⟧ الفهرس العكسي: من حزمة الدليل إلى مراجعها', '',
           'يُولَّد هذا الفهرس من مصفوفات 22.6–22.11 وجدولي T وX، ويُعاد توليده عند كل تعديل فيها. يجب أن تتساوى المجموعتان في الاتجاهين: كل مرجع في المصفوفة يظهر هنا مرة واحدة تحت حزمة دليله الأساسية، ولا يظهر هنا مرجع ليس في المصفوفة. ظهور حزمة في عمود X يعني مشاركتها في رحلة تكامل، لا ملكية دليلها الأساسي.', '',
           '| حزمة الدليل | المرحلة | العدد | المراجع المحلية (الدليل الأساسي) | رحلات T | مشاركة في رحلات X |', '| --- | ---: | ---: | --- | --- | --- |']
    def compact(ids):
        def fam(i): return re.sub(r'\d+$', '', i)
        def num(i): return int(re.search(r'\d+$', i).group(0))
        ids = sorted(ids, key=lambda i: (fam(i), num(i)))
        res = []; i = 0
        while i < len(ids):
            j = i
            while j+1 < len(ids) and fam(ids[j+1]) == fam(ids[i]) and num(ids[j+1]) == num(ids[j]) + 1: j += 1
            res.append(ids[i] if i == j else '%s–%s' % (ids[i], ids[j])); i = j + 1
        return '، '.join(res)
    total = 0
    for w in keys:
        refs = by.get(w, []); total += len(refs)
        out.append('| `%s` | %s | %d | %s | %s | %s |' % (w, ph(w), len(refs), compact(refs) or '—', compact(tby.get(w, [])) or '—', compact(xby.get(w, [])) or '—'))
    out += ['', '**فحص الاتجاهين:** المجموع %d مرجعًا، يساوي عدد صفوف المصفوفات، وعدد حزم الدليل الأساسية %d حزمة. المرجعان A02 وA11 ملك U49-full في المرحلة 3، ويعيد U24-full إثبات رحلتيهما الموسعة في المرحلة 4 شاهدًا مستقلًا لا ينقل الملكية.' % (total, len(by)), '']
    return out

def transitions_block():
    out = ['### ⟦new:trans⟧ سجل انتقال الإسنادات الثلاثين من Revision 3.0', '',
           'هذه تسوية انتقال بين خطتين، لا تصحيح خطأ نُسب إلى Revision 3.0. فقد بنت Revision 3.0 على سجل Revision 2.0 الذي أدرج U41 وU42 حزمتين في المرحلة 4. ثم صنفهما المتن 1.1.0 (2026-12-13) بندين بحثيين في 15.4، وتعتمد هذه المراجعة ذلك التصنيف. يحفظ الجدول المرحلتين القديمة والجديدة لكل إسناد. نقل الدليل الأول من GATE-4 إلى GATE-3 يعني أن U49-full يقدّم متجهات وعينات اصطناعية في المرحلة 3، ولا يغني عن إثبات الرحلة على التطبيق المرجعي في المرحلة 4 حيث يلزم.', '',
           '| # | المرجع | في Revision 3.0 | في Revision %s | ما يبقى للمرحلة 4 |' % REV, '| ---: | --- | --- | --- | --- |']
    k = 0
    for ref, v in sorted(MA.items()):
        if v['r3wp'] in ('U41', 'U42'):
            k += 1
            later = 'إعادة إثبات الرحلة الموسعة في U24-full عند انطباقها' if v['r3wp'] == 'U41' else 'لا شيء؛ البوابة نفسها'
            out.append('| %d | %s | `%s` · %s | `%s` · %s | %s |' % (k, ref, v['r3wp'], v['r3gate'], v['wp'], v['gate'], later))
    for t in TR:
        if t['r3wp'] == 'U41':
            k += 1
            out.append('| %d | %s | `U41` · %s | `%s` · %s | حكم الرحلة الكاملة في ⟦a:ttime⟧ |' % (k, t['t'], t['r3gate'], t['wp'], t['gate']))
    out += ['', 'العدد %d إسنادًا. لو رُفض U49، تعود هذه البنود كلها عدا Q089 وQ091 بلا مالك، ويلزم إسنادها قبل GATE-3 (⟦a:u49⟧).' % k, '']
    return out

def ttime_block():
    gnum = lambda g: int(g.split('-')[1])
    out = ['### ⟦new:ttime⟧ توقيت إثبات رحلات العمليات T01–T24', '',
           'لكل رحلة حقلان منفصلان: **بوابة أول دليل** (الحزمة في 14.12.2)، و**حكم الرحلة الكاملة** الذي لا يصدر قبل أن يتوافر دليل كل قاعدة منطبقة مربوطة بها. القاعدة التي تقع بوابة دليلها الأول بعد بوابة الرحلة تُبقي حكم الرحلة معلقًا. ولا تولّد مرحلة متقدمة حكم قبول منتج تلقائيًا، فحكم المنتج في ⟦a:accept⟧.', '',
           '| الرحلة | حزمة أول دليل وبوابتها | قواعد يتأخر دليلها الأول | أبكر بوابة لحكم الرحلة الكاملة |', '| --- | --- | --- | --- |']
    late_links = 0; late_t = 0
    for t in TR:
        late = [r for r in t['rules'] if r in MA and gnum(MA[r]['gate']) > gnum(t['gate'])]
        mx = max([gnum(t['gate'])] + [gnum(MA[r]['gate']) for r in t['rules'] if r in MA])
        if late: late_t += 1; late_links += len(late)
        out.append('| %s | `%s` · %s | %s | GATE-%d |' % (t['t'], t['wp'], t['gate'],
                   '، '.join('%s (%s)' % (r, MA[r]['gate']) for r in late) or '—', mx))
    out += ['', '**النتيجة:** %d صلة في %d رحلة تسبق فيها بوابةُ الرحلة بوابةَ أول دليل لقاعدة مربوطة بها. هذا مسموح للدليل الجزئي فقط. مثال: T03 تبقى معلقة ما دام دليل AUD-12 أو AUD-30 المنطبق غائبًا، ولو حُفظ دليلها الأول.' % (late_links, late_t), '']
    return out

def batches_block():
    fam = lambda k: re.sub(r'[-\d]+$', '', k)
    def batch(k):
        f = fam(k)
        if f == 'Q': return 'B1'
        if f == 'PS': return 'B2' if int(k[3:]) <= 35 else 'B3'
        if f in ('AUD', 'BIN'): return 'B4'
        if f == 'API': return 'B5'
        return 'B6'
    g2 = {k: v for k, v in MA.items() if v['gate'] == 'GATE-2'}
    u11 = sorted(k for k, v in g2.items() if v['wp'] == 'U11-full')
    other = sorted(k for k, v in g2.items() if v['wp'] != 'U11-full')
    bmap = collections.defaultdict(list)
    for k in u11: bmap[batch(k)].append(k)
    desc = {'B1': 'عقود الجودة والمدخلات والحالة السلبية', 'B2': 'الإعدادات والنسخ والصلاحيات والهوية والطباعة (PS-01–PS-35)',
            'B3': 'الرسائل والدخول والرمز والاتحاد (PS-36–PS-64)', 'B4': 'التدقيق والسلة', 'B5': 'واجهة التكامل والحصص',
            'B6': 'سلامة الإدخال والكتابة والتزامن'}
    out = ['### ⟦new:batches⟧ دفعات GATE-2', '',
           'تضم GATE-2 %d مرجعًا، منها %d على U11-full. تُقسم مراجع U11-full إلى ست دفعات حصرية بحسب العائلة، وتسير المراجع الأخرى (%d) في مسار مستقل مع حزمها. في مشروع يقوده مؤسس واحد تكفي دفعة قيد التنفيذ ودفعة قيد المراجعة متى سمح حد العمل الجاري (17.4).' % (len(g2), len(u11), len(other)), '',
           '| الدفعة | ما تغطيه | العدد | المراجع |', '| --- | --- | ---: | --- |']
    for b in ('B1', 'B2', 'B3', 'B4', 'B5', 'B6'):
        out.append('| %s | %s | %d | %s |' % (b, desc[b], len(bmap[b]), '، '.join(bmap[b])))
    out.append('| مسار مستقل | حزم GATE-2 الأخرى | %d | %s |' % (len(other), '، '.join(other)))
    tot = sum(len(v) for v in bmap.values())
    out += ['', '**قواعد الإغلاق:** اتحاد الدفعات %d مرجعًا بلا تداخل، واتحاده مع المسار المستقل %d. تشترك الدفعات في المجموعة الحرجة نفسها، وتُعاد في كل دفعة. يُثبت SHA قبل تجميع النتائج، ولا تتجدد صلاحية نتيجة قديمة لاكتمال دفعة أخرى. لا تُقبل GATE-2 قبل اكتمال الدفعات الست والمسار المستقل بحكم واحد.' % (tot, tot + len(other)), '']
    return out, bmap, other

def branch_rows():
    rows = []
    for ref in sorted(MA, key=lambda k: (re.sub(r'[-\d]+$', '', k), int(re.search(r'\d+$', k).group(0)))):
        v = MA[ref]
        for b in ('P', 'N', 'F'):
            rows.append(dict(branch_id='TC-%s-%s' % (ref, b), ref=ref, family=re.sub(r'[-\d]+$', '', ref), branch=b,
                             evidence_wp=v['wp'], first_evidence_gate=v['gate'], definition_status='NAMED',
                             design_status='NOT_DESIGNED', applicability='PENDING', input='', runner='', expected_effect='',
                             prohibited_effect='', faulty_sample='', evidence_ref='', not_applicable_reason='',
                             execution_status='NOT_RUN', test_result='', observed_decision='', conformance_status='NOT_TESTED',
                             implementation_sha=''))
    return rows

def branch_block():
    rows = branch_rows()
    return ['### ⟦new:branches⟧ سجل الفروع الـ966 ومقاييس التغطية', '',
            'تعطي قاعدة ⟦a:pnf⟧ لكل مرجع ثلاثة فروع، فالمجموع %d فرعًا قبل حسم الانطباق. الاسم المولَّد لا يُحتسب اختبارًا. يبدأ كل فرع في [سجل الفروع](vcgf-local-branch-register.csv) بالحالة `NAMED` و`NOT_DESIGNED`، ويصير «مصممًا» فقط إذا اكتملت حقوله: المدخل، والمشغّل، والأثر المتوقع، والأثر الممنوع، والعينة المعيبة، ومرجع الدليل، أو سبب عدم الانطباق القابل للتحقق.' % len(rows), '',
            '| المقياس | التعريف | الحالة في Revision %s |' % REV, '| --- | --- | --- |',
            '| تغطية التصميم | الفروع المصممة ÷ الفروع المنطبقة | 0 من %d؛ الانطباق لم يُحسم |' % len(rows),
            '| تغطية التشغيل | الفروع ذات `execution_status = RUN` ÷ الفروع المنطبقة | 0 |',
            '| تغطية النجاح | الفروع ذات `test_result = PASS` ÷ الفروع المنطبقة | 0 |', '',
            'تُعرض المقاييس الثلاثة منفصلة ولا تُجمع. ترفض البوابة أي فرع إلزامي مفقود، أو غير مصمم، أو غير مشغّل، أو بلا دليل، أو بنتيجة `FAIL`. ويُربط كل تشغيل بـ `implementation_sha` محدد.', '']

def otp_block():
    return ['### ⟦new:otpsrc⟧ مصدر قيم رمز التحقق', '',
            'لا تتطابق قيم رمز التحقق كلها بين دليل الجودة وملحق الإعدادات. يُنسب كل رقم إلى مصدره قبل نقله إلى عقد منتج، وقيم الإعدادات قابلة للضبط ولا تُعمم على كل بيئة.', '',
            '| القيمة | دليل الجودة | ملحق الإعدادات 10.4 | الحكم |', '| --- | --- | --- | --- |',
            '| عمر الرمز | Q052: خمس دقائق | 300 ثانية من إنشاء التحدي | متفقان |',
            '| الاستعمال | Q052: استخدام واحد | يستهلك النجاح الرمز مرة واحدة (PS-55) | متفقان |',
            '| حد المحاولات الخاطئة | Q052: «حد للمحاولات» دون عدد | 5 محاولات قيمة بداية | العدد من الإعدادات وحدها |',
            '| طول الرمز | لا يذكره | 6 أرقام | من الإعدادات وحدها |',
            '| إعادة الطلب اليدوي | لا يذكرها | بعد 30 ثانية | من الإعدادات وحدها |',
            '| حدود بدء الدورات | Q053: 3 في 15 دقيقة و10 في 24 ساعة للوجهة في روابط التسجيل العامة | 3 في 15 دقيقة و10 في 24 ساعة لكل حساب ووجهة | الرقمان متفقان، والنطاق يختلف: يُطبق الأكثر تقييدًا |',
            '| مهلة المزوّد والتسوية | لا يذكرها | 8 ثوانٍ ثم 12 ثانية | من الإعدادات وحدها |', '']

def ops_note_block():
    return ['### ⟦new:opsnote⟧ قيد على تكليف التنفيذ المنقول في ⟦r3:17.5⟧', '',
            'نص ⟦r3:17.5⟧ منقول حرفيًا من ملحق العمليات، وفيه إسناد مباشر إلى U41 في البند 4 وإلى U42 في البند 6. يُقرأ البند 4 بإسناد العمل إلى U49-full وU24-full، والبند 6 بإسناده إلى U43-full وU26 وU44. ولا يُكلَّف أحد بـ U41 أو U42 قبل قرار RFC مسجل (⟦a:decide⟧).', '']

def response_rows():
    return [
        ('D01', 'P0', 'تعذر إثبات دعوى الحفظ الشامل', 'أُرشف المتن 1.1.0 خامًا (`.txt`) ببصمته، وأرفقت أداتا البناء والتدقيق وسجل مصدر كل سطر وسجل التحويلات في مجلد الأدلة. وقُيّد إعلان الاكتمال بما يعيد المراجع المستقل حسابه', '⟦a:log⟧ والأرشيف'),
        ('D02', 'P0', 'تعارض ترتيب المرحلتين 3 و4', 'يعتمد U49-full على U24-core، ويعيد U24-full إثبات الرحلة في المرحلة 4. صُححت ثلاثة نصوص كانت تشترط U24-full قبله، وأضيف فحص آلي لأوامر الترتيب النصية', '⟦a:dag⟧ و22.5 و22.7 و23.3'),
        ('D03', 'P0', 'بوابة الاتصال تشترط مخرجات بحثية', 'حلّت مقارنة قرارات على متجهات ثابتة عبر موصلين محل الجواز، وصار interop البحثي مشروطًا بـ RFC', '⟦a:gates⟧'),
        ('D04', 'P0', 'خلط نتيجة الاختبار بالمطابقة في حالة التعذر', 'فُصلت `execution_status` و`test_result` و`observed_decision` و`conformance_status`. حجب متوقع مثبت تحت عطل مقصود = `PASS`', '14.3 و⟦a:pnf⟧ و23.6'),
        ('D05', 'P1', 'تكليفان مختلفان للوكيل', 'تكليف واحد يبدأ من صف 23.1 ثم 22.2 أو 22.3 بحسب المرحلة ثم الفهرس العكسي، مع منع U41 وU42 دون RFC وإخراج W00 من صفوف U', '20.4 و⟦a:agent⟧ و⟦a:opsnote⟧'),
        ('D06', 'P1', 'اعتماديات بحثية في خريطة الحزم', 'تمييز الحافة المشروطة، وقائمة انتظار متعدية U36 وU37 وU38، ومقيّم مستقل نموذجي لكسر دور U46 وU36', '⟦a:dag⟧'),
        ('D07', 'P1', 'تفاوت وصف المراحل والخيارات', 'جدول 17.1 يُظهر U49 وU33 الموسعة وU38 في صف مستقل؛ وتصحيح رقم العمود في 23.2؛ وأثر تأجيل U28-full في U45-full؛ والاختيار اليدوي قبل U42', '17.1 و⟦a:gates⟧'),
        ('D08', 'P1', 'الاعتماد التحريري وصلاحية التنفيذ', 'سبعة قرارات منفصلة بسجل قرار له حقوله، ولا يغني أي منها عن غيره', '⟦a:decide⟧'),
        ('D09', 'P1', 'تعارض حقول سجل الحزمة', 'مخطط سجل موحد `1.0.0` بحقول وقيم مسموحة وجدول ترحيل، وتوحيد الأمثلة الثلاثة', '20.5 و⟦a:schema⟧'),
        ('D10', 'P1', 'عدد مالكي الأدلة وحدود U49', 'حدود مسؤولية U49 وحزم الدليل وU43، وبديل محدد إن رُفض U49', '⟦a:u49⟧'),
        ('D11', 'P1', 'الرابط العكسي ناقص', 'فهرس عكسي مولَّد بفحص الاتجاهين، وتمييز الملكية عن المشاركة', '⟦a:rindex⟧'),
        ('D12', 'P1', 'الفروع المخططة لا تكفي للقياس', 'سجل الفروع الـ966 بحالة `NAMED` و`NOT_DESIGNED`، وثلاثة مقاييس تغطية منفصلة', '⟦a:branches⟧'),
        ('D13', 'P1', 'نموذج HTML خام في الوثيقة', 'أُعيد سياج `html` من أربع علامات حول الحمولة، ويفحص المدقق بصمتها بين الحدين', '⟦r3:10.5.1⟧'),
        ('D14', 'P1', 'تفسير غير صحيح لـ INV-07', 'حد 625 يُختبر مقابل CSS، وحد 790 مقابل منطق JavaScript وحده، وأضيف حد 335', '⟦a:inv⟧'),
        ('D15', 'P1', 'نطاق التطبيع في INV-08', 'عقد بحث خاص بمعرّف الفاتورة، وفصل Q036 عن هوية الفاتورة، وحالة INV-09 للأصفار البادئة', '⟦a:inv⟧'),
        ('D16', 'P1', 'كشف تكرار مفاتيح الانطباق', 'توسيع G25: كشف التكرار على مستوى التحليل في التحقق والتحميل، وإزالة الكتلة الثانية بمقارنة قبل وبعد', '3 (G25)'),
        ('D17', 'P1', 'معنى حدود الاستيراد', 'توسيع G26: حدود منفصلة للملف والدفعة والعينة، واختبارات الحدود', '3 (G26)'),
        ('D18', 'P1', 'سلاسل سياسات غير مقيدة في مخطط الاستيراد', 'فجوة جديدة G27 مؤكدة ساكنًا', '3 (G27)'),
        ('D19', 'P1', 'استثناءات أهداف اللمس', 'صف المعيار في ⟦a:repo⟧ ينقل نطاق الشاشات والاستثناءات، ويفصل أي شرط محلي أشد', '⟦a:repo⟧'),
        ('D20', 'P1', 'حفظ الملاحق وتسمية المقاييس', 'مطابقة لكل مصدر لا تعيد استعمال السطر، وأعمدة منفصلة للبايت والنص والعنوان والرابط، وبصمة الحمولة وبصمة الملف', '⟦a:log⟧'),
        ('D21', 'P1', 'نسبة أخطاء التصنيف إلى Revision 3.0', 'أعيدت صياغة C51 وC52 وC64 تسويةَ انتقال، وسجل الإسنادات الثلاثين', '19 و⟦a:trans⟧'),
        ('D22', 'P1', 'تركيز الاختبارات في GATE-2', 'ست دفعات حصرية لـ U11-full ومسار مستقل، بقواعد إغلاق', '⟦a:batches⟧'),
        ('D23', 'P2', 'لغة فحوص المسارات والعلامات', 'فصل ما يُسقط مدققًا عما لا يُنقل وعن تفضيل المجلدات القائمة في C53 وC56', '19'),
        ('D24', 'P2', 'ترقيم العناوين ونطاق الرموز', 'عناوين محاور الجودة في المصفوفة صارت «المحور nn»، وأزيل الاختصار R3 من المتن، وأضيفت المفاتيح المركبة إلى ⟦a:ids⟧', '22.6 و⟦a:ids⟧'),
        ('D25', 'P2', 'عدد السطور ووزن التقييم', 'تعريف السطر (عدد فواصل LF) وأوزان التقييم منشورة في تقرير التدقيق، والبوابة مستقلة عن الدرجة', 'تقرير التدقيق'),
        ('D26', 'P2', 'توثيق خط الأساس', 'مصدر إشارات الموجّه في `runtime/router.py`، و239 من 395 بمسار سلبي، وإيداع نتيجة 20/20 منفصل عن إيداع القراءة', '2.2 و2.3'),
        ('D27', 'P1', 'توقيت إثبات رحلة العمليات', 'حقلان منفصلان لبوابة أول دليل وحكم الرحلة الكاملة، وجدول الصلات المتأخرة', '⟦a:ttime⟧'),
        ('D28', 'P1', 'دلالات الصيغ والاحتفاظ في عقد الاستيراد', 'فجوة جديدة G28 مؤكدة ساكنًا', '3 (G28)'),
        ('D29', 'P1', 'صلاحية تنبيهات الأمان أوسع من الوصف', 'تصحيح صف 2.2، وفجوة جديدة G29', '2.2 و3 (G29)'),
        ('D30', 'P2', 'مصدر قيم رمز التحقق', 'جدول ينسب كل قيمة إلى مصدرها', '⟦a:otpsrc⟧'),
    ]

def response_block():
    out = ['### ⟦new:dresp⟧ معالجة التدقيق المستقل لـ Revision 4.0 (D01–D30)', '',
           'اعتمد المؤسس الملاحظات الثلاثين كلها. لكل ملاحظة بند تصحيح في السجل أعلاه برقم C(66+n)، فـ D01 يقابل C67 وD30 يقابل C96. الجدول يربط الملاحظة بما تغيّر وموضعه. شرط إغلاق كل ملاحظة كما ورد في تقرير التدقيق المستقل، ونتيجة إعادة الفحص في تقرير مراجعة Revision %s.' % REV, '',
           '| الملاحظة | الأولوية | الموضوع | المعالجة | الموضع |', '| --- | --- | --- | --- | --- |']
    for r in response_rows():
        out.append('| %s |' % ' | '.join(r))
    out.append('')
    return out

def c_rows():
    return [('C%d' % (66 + int(r[0][1:])), 'تدقيق مستقل %s (%s): %s' % (r[0], r[1], r[2]), r[3] + '؛ ' + r[4]) for r in response_rows()]
