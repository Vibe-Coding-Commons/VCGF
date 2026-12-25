# SPDX-FileCopyrightText: 2026 Eng. Hamada Sami
# SPDX-License-Identifier: Apache-2.0
# VCGF — Vibe Coding Governance Framework · Revision 4.0.1 evidence tool
#!/usr/bin/env python3
"""Build VCGF Unified Master Blueprint Revision 4.0 from master 1.1.0 + R3.0 + annexes.
Reads input files only; executes no repository code."""
import re, json, sys, hashlib, collections, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import r3parse
import r4_auth as AUTH

WORK = os.environ.get('R4_WORKDIR', '/home/claude/r4')
IN = WORK + '/in/'
MASTER = IN + 'master-1.1.0.md'
OUT = WORK + '/build/vcgf-unified-master-blueprint.ar.md'
LOGDIR = WORK + '/build/logs/'
os.makedirs(LOGDIR, exist_ok=True)

L, K, S, SEC = r3parse.load()
def r3(n): return L[n-1]
ANNEX_FILES = {'SQ': 'quality.md', 'UX': 'adaptive.md', 'PS': 'settings.md', 'INV': 'demo.html'}
ANN = {k: open(IN+v, encoding='utf-8').read().split('\n') for k, v in ANNEX_FILES.items()}
M = open(MASTER, encoding='utf-8').read().split('\n')

LOG = collections.defaultdict(list)
def log(kind, *a): LOG[kind].append('\t'.join(str(x) for x in a))

# ------------------------------------------------------------------ units
units = []
i = 1
while i <= len(L):
    k = K[i-1]; s = S[i-1]
    j = i
    while j+1 <= len(L) and K[j] == k and S[j] == s and SEC[j] == SEC[i-1]:
        j += 1
    units.append(dict(kind=k, src=s, a=i, b=j, sec=SEC[i-1]))
    i = j+1

# ------------------------------------------------------------------ control tables
DROP = {}   # r3 line -> reason
def drop(a, b, why):
    for n in range(a, b+1): DROP[n] = why
drop(1, 12, 'عنوان R3 وروابط التنقل: حل محلها رأس Revision 4.0')
drop(18, 19, 'علامة دمج')
drop(35, 37, 'دليل أقسام R3: حلت محله خريطة 0.5 المحدثة')
drop(5758, 5758, 'عنوان القسم 22 في R3: القسم 22 قائم في المتن')
drop(7490, 7491, 'فاصل')
drop(7517, 7892, 'سجل إغلاق R3 وحفظه وصيغ R2 السابقة: استُبدلت بسجل Revision 4.0 في 24، والأصل محفوظ بايتيًا في الأرشيف')
for n, l in enumerate(L, 1):
    if l.strip() == '[العودة إلى دليل القراءة](#r3-start)': DROP[n] = 'رابط تنقل مكرر'
    if re.fullmatch(r'<a id="r3-s\d+"></a>', l.strip()) and K[n-1] == 'NOVEL': DROP[n] = 'مرساة قسم يعيد البناء وضعها تحت عنوان القسم'
CONSUMED = set()  # lines emitted by generators elsewhere
for n in (6863, 6877, 6992, 7002): CONSUMED.add(n)
for n in range(7492, 7517): CONSUMED.add(n)

VIRTUAL = {  # r3 line -> heading title (new subsection inserted before the line)
    14: 'قرار الاعتماد وحدود التسليم كما أقرته Revision 3.0، محدثًا',
    22: 'دليل القراءة حسب الدور',
    49: 'النسخة النافذة وتفسير النصوص المنقولة',
    5760: 'دليل قراءة مصفوفات الملاحق',
    7189: 'مثال سجل حزمة عمل منقّح: U24-core',
}
FORCE_TOP = {74}   # unnumbered R3 heading promoted to a numbered subsection

MERGES = AUTH.MERGES   # list of dicts: parts=[(a,b)], first line, generator

# ------------------------------------------------------------------ helpers
HEAD = re.compile(r'^(#{1,6}) (.*)$')
NUMH = re.compile(r'^(\d+(?:\.\d+)+|\d+\.)\s+(.*)$')
def master_sections():
    sec_start = {}
    for n, l in enumerate(M):
        m = re.match(r'^## (\d+)\. ', l)
        if m: sec_start[int(m.group(1))] = n
    return sec_start
def master_max_sub(sec):
    st = master_sections()
    a = st[sec]; b = min([v for v in st.values() if v > a] + [len(M)])
    gl = [n for n, l in enumerate(M) if l.startswith('## ملحق')]
    if gl: b = min(b, gl[0]) if gl[0] > a else b
    mx = 0
    for l in M[a:b]:
        m = re.match(r'^### %d\.(\d+) ' % sec, l)
        if m: mx = max(mx, int(m.group(1)))
    return mx

R3NEW = {}   # r3 number -> r3 line
fence = False
for n, l in enumerate(L, 1):
    if re.match(r'^(```|````)', l): fence = not fence; continue
    if fence: continue
    if K[n-1] in ('NOVEL', 'OPS'):
        m = HEAD.match(l)
        if m:
            mm = re.match(r'^(\d+\.\d+(?:\.\d+)*)\s', m.group(2))
            if mm: R3NEW[mm.group(1)] = n

# ------------------------------------------------------------------ pass 1: emit per section
NUMAP = {}          # r3 number -> r4 number
SECMAP = []         # rows for 24.x map
emitted_r3 = set()

def emit_section_stream(sec, counter, out):
    """Emit R3 non-R2 content of section `sec`. Returns updated counter."""
    st = dict(counter=counter, r4_parent_level=3, r3_parent_level=2, r4_parent_num=None)
    sub_counters = collections.defaultdict(int)
    fence = False
    merge_first = {m['first']: m for m in MERGES}
    merge_lines = set()
    for m in MERGES:
        for a, b in m['parts']:
            merge_lines |= set(range(a, b+1))
    for u in units:
        if u['sec'] != sec and not (sec == 0 and u['sec'] == 'H'):
            continue
        if u['kind'] in ('R2', 'R2APP', 'MARK'):
            continue
        if u['kind'] in ('SQ', 'UX', 'PS', 'INV'):
            src = u['src']; a, b = src[1], src[2]
            block = ANN[u['kind']][a-1:b]
            for n in range(u['a'], u['b']+1): emitted_r3.add(n)
            if u['kind'] == 'INV':
                out.append('````html')
                out.extend(x + '\x04INV:%d' % (a + i) for i, x in enumerate(block))
                out.append('````'); continue
            lv = [len(HEAD.match(x).group(1)) for x in block if HEAD.match(x)]
            shift = (st['r4_parent_level'] + 1 - min(lv)) if lv else 0
            infence = False
            for i, x in enumerate(block):
                ptag = '\x04%s:%d' % (u['kind'], a + i)
                if re.match(r'^(```|````)', x): infence = not infence
                hm = HEAD.match(x)
                if hm and not infence:
                    nl = min(6, len(hm.group(1)) + shift)
                    out.append('#'*nl + ' ' + hm.group(2) + ptag)
                    if len(hm.group(1)) + shift > 6: log('level_cap', u['kind'], x[:60])
                else:
                    out.append(x + ptag)
            log('annex_block', u['kind'], a, b, 'shift', shift)
            continue
        # NOVEL / OPS lines
        for n in range(u['a'], u['b']+1):
            if n in DROP:
                log('dropped', n, DROP[n], L[n-1][:80]); continue
            if n in CONSUMED: continue
            if n in merge_lines:
                if n in merge_first:
                    mg = merge_first[n]
                    st['counter'] += 1
                    r4n = '%d.%d' % (sec, st['counter'])
                    for r3n in mg['r3nums']: NUMAP[r3n] = r4n
                    out.extend(mg['gen'](r4n, L))
                    st.update(r4_parent_level=3, r3_parent_level=2, r4_parent_num=r4n)
                    SECMAP.append((', '.join(mg['r3nums']), r4n, 'دمج تعزيزي'))
                    for a, b in mg['parts']:
                        for x in range(a, b+1): emitted_r3.add(x)
                continue
            l = L[n-1]
            if n in VIRTUAL:
                st['counter'] += 1
                r4n = '%d.%d' % (sec, st['counter'])
                out.append('### %s %s' % (r4n, VIRTUAL[n])); out.append('')
                st.update(r4_parent_level=3, r3_parent_level=2, r4_parent_num=r4n)
                SECMAP.append(('—', r4n, 'عنوان مضاف لنص R3 بلا عنوان'))
            if re.match(r'^(```|````)', l): fence = not fence
            hm = HEAD.match(l) if not fence else None
            if hm:
                lvl = len(hm.group(1)); body = hm.group(2)
                mm = re.match(r'^(\d+\.\d+(?:\.\d+)*)\s+(.*)$', body)
                if mm:
                    r3n, title = mm.group(1), AUTH.correct_title(mm.group(1), mm.group(2))
                    parent = r3n.rsplit('.', 1)[0]
                    if r3n.count('.') == 1 or parent not in R3NEW:
                        st['counter'] += 1
                        r4n = '%d.%d' % (sec, st['counter'])
                    else:
                        r4n = NUMAP[parent] + '.' + r3n.rsplit('.', 1)[1]
                    NUMAP[r3n] = r4n
                    nl = r4n.count('.') + 2
                    out.append('#'*min(6, nl) + ' ' + r4n + ' ' + title + '\x05%d' % n)
                    st.update(r4_parent_level=nl, r3_parent_level=lvl, r4_parent_num=r4n)
                    SECMAP.append((r3n, r4n, title[:70]))
                    emitted_r3.add(n); continue
                if n in FORCE_TOP:
                    st['counter'] += 1
                    r4n = '%d.%d' % (sec, st['counter'])
                    out.append('### %s %s' % (r4n, body) + '\x05%d' % n)
                    st.update(r4_parent_level=3, r3_parent_level=lvl, r4_parent_num=r4n)
                    SECMAP.append(('—', r4n, body[:70])); emitted_r3.add(n); continue
                body = re.sub(r'^(\d\d) · \[', r'المحور \1 · [', body)
                nl = st['r4_parent_level'] + (lvl - st['r3_parent_level'])
                nl = max(st['r4_parent_level'] + 1, min(6, nl))
                out.append('#'*nl + ' ' + body + '\x05%d' % n); emitted_r3.add(n); continue
            out.append(('\x00%d\x00' % n) + l)   # tag for pass 2
            emitted_r3.add(n)
    return st['counter']

def norm_blank(lines):
    res = []
    for x in lines:
        if x == '' and res and res[-1] == '': continue
        res.append(x)
    return res

# assemble
sec_start = master_sections()
glossary = [n for n, l in enumerate(M) if l.startswith('## ملحق')][0]
order = sorted(sec_start)
body = []
header_end = sec_start[0]
body.extend(AUTH.header())
for idx, s in enumerate(order):
    a = sec_start[s]
    b = sec_start[order[idx+1]] if idx+1 < len(order) else glossary
    chunk = [x + '\x03%d' % (a + i + 1) for i, x in enumerate(M[a:b])]
    chunk = AUTH.patch_master_section(s, chunk)
    body.append(chunk[0]); body.append(''); body.append('<a id="r3-s%d"></a>' % s)
    body.extend(chunk[1:])
    counter = master_max_sub(s)
    pre = AUTH.pre(s, counter)
    counter += pre['used']; body.extend(pre['lines'])
    stream = []
    counter = emit_section_stream(s, counter, stream)
    body.extend(stream)
    post = AUTH.post(s, counter, NUMAP)
    body.extend(post['lines'])
import r4_verify
r4_verify.SECMAP_LIVE = SECMAP
for s in (23, 24):
    body.extend(AUTH.new_section_head(s))
    body.append('<a id="r3-s%d"></a>' % s)
    counter = 0
    pre = AUTH.pre(s, counter); counter += pre['used']; body.extend(pre['lines'])
    stream = []
    counter = emit_section_stream(s, counter, stream)
    body.extend(stream)
    post = AUTH.post(s, counter, NUMAP); body.extend(post['lines'])
gl = AUTH.patch_glossary([x + '\x03%d' % (glossary + i + 1) for i, x in enumerate(M[glossary:])])
body.extend(gl)

# ------------------------------------------------------------------ pass 2: corrections + cross-refs on R3 lines
REFPAT = re.compile(r'(?<![\d.,٫A-Za-z])(\d{1,2}\.\d{1,2}(?:\.\d{1,2}){0,2})(?![\d.]*\d)')
final = []; PROV = []
fence = False
def strip_suffix(x):
    m = re.search(r'\x03(\d+)$', x)
    if m: return x[:m.start()], 'M110:%s' % m.group(1)
    m = re.search(r'\x04([A-Z]+):(\d+)$', x)
    if m: return x[:m.start()], '%s:%s' % (m.group(1), m.group(2))
    m = re.search(r'\x05(\d+)$', x)
    if m: return x[:m.start()], 'R3:%s' % m.group(1)
    return x, 'authored'
for x in body:
    x, prov = strip_suffix(x)
    m = re.match(r'^[\x00\x01](\d+)[\x00\x01](.*)$', x, re.S)
    if not m:
        final.append(x); PROV.append(prov); continue
    n, l = int(m.group(1)), m.group(2)
    orig = l
    if n == 0:
        final.append(l); PROV.append('authored'); continue
    if re.match(r'^(```|````)', l): fence = not fence
    l = AUTH.correct_line(n, l, fence, log)
    if not fence and K[n-1] in ('NOVEL', 'R2APP') and not (7008 <= n <= 7015):
        def rep(mo):
            ref = mo.group(1)
            key = (n, ref)
            if key in AUTH.REF_KEEP or ref in AUTH.REF_IGNORE: return ref
            if key in AUTH.REF_EXPLICIT: new = AUTH.REF_EXPLICIT[key]
            elif ref in AUTH.R2REF: new = AUTH.R2REF[ref]
            elif ref in NUMAP: new = NUMAP[ref]
            else:
                log('ref_unmapped', n, ref, l[max(0, mo.start()-30):mo.end()+10]); return ref
            if new != ref: log('ref', n, ref, new)
            return new
        l = REFPAT.sub(rep, l)
    if l != orig: log('line_changed', n)
    final.append(l); PROV.append('R3:%d%s' % (n, '*' if x.startswith('\x01') else ''))

def tok(mo):
    kind, key = mo.group(1), mo.group(2)
    if kind == 'a' and key == 'accept': return NUMAP['23.2.1']
    if kind == 'a': return AUTH.AUTHNUM[key]
    return NUMAP[key]
final = [re.sub(r'⟦(a|r3):([\w.]+)⟧', tok, x) for x in final]
# split multi-line replacements and normalise blank lines while keeping provenance
F2, P2 = [], []
for x, p in zip(final, PROV):
    for part in x.split('\n'):
        if part == '' and F2 and F2[-1] == '': continue
        F2.append(part); P2.append(p)
final, PROV = F2, P2
while final and final[-1] == '': final.pop(); PROV.pop()
txt = '\n'.join(final) + '\n'
import csv as _csv
with open(LOGDIR + 'line-provenance.csv', 'w', encoding='utf-8', newline='') as fh:
    w = _csv.writer(fh); w.writerow(['r4_line', 'provenance', 'text_prefix'])
    for i, (x, p) in enumerate(zip(final, PROV), 1): w.writerow([i, p, x[:60]])
open(OUT, 'w', encoding='utf-8', newline='\n').write(txt)
r3parse.dumpj(NUMAP, LOGDIR+'numap.json')
r3parse.dumpj([re.sub(r'\x03\d+$', '', x) for x in AUTH.B.PATCHED], LOGDIR+'master_patched.json')
r3parse.dumpj([[a, b] for m in AUTH.MERGES for a, b in m['parts']], LOGDIR+'merges.json')
r3parse.dumpj(SECMAP, LOGDIR+'secmap.json')
r3parse.dumpj(sorted(emitted_r3), LOGDIR+'emitted.json')
for k, v in LOG.items():
    open(LOGDIR+k+'.tsv', 'w', encoding='utf-8', newline='\n').write('\n'.join(v)+'\n')
import r401 as _r401
# 4.0.2: the generator writes only a regenerable 4.0.1-format base file; manual work data lives in the
# work register, which branch_store.py merges and never overwrites (RN-L44).
with open(WORK + '/build/base-r401-format-branch-register.csv', 'w', encoding='utf-8', newline='') as fh:
    _rows = _r401.branch_rows(); _w = _csv.DictWriter(fh, fieldnames=list(_rows[0].keys())); _w.writeheader(); _w.writerows(_rows)
print('written', OUT, len(final), 'lines', len(txt.encode()), 'bytes')
print({k: len(v) for k, v in LOG.items()})
