#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Eng. Hamada Sami
# SPDX-License-Identifier: Apache-2.0
"""Independent audit of Revision 4.0.1 against every source. Reads files only; runs no repository code.
Usage: R4_WORKDIR=<dir> python3 audit_r401.py [document]
<dir>/in holds the sources (see evidence README), <dir>/build/logs the build logs."""
import re, json, sys, os, collections, hashlib, csv, unicodedata
WORK = os.environ.get('R4_WORKDIR', '/home/claude/r4')
sys.path.insert(0, os.path.join(WORK, 'tools'))
import r3parse
DOC = sys.argv[1] if len(sys.argv) > 1 else WORK + '/build/vcgf-unified-master-blueprint.ar.md'
LOGS = WORK + '/build/logs/'
IN = WORK + '/in/'
T = open(DOC, encoding='utf-8').read()
D = T.split('\n')
if D and D[-1] == '': D = D[:-1]          # a line is one LF-terminated record (wc -l)
res = {'coverage': [], 'checks': {}, 'problems': []}

def hnorm(x):
    m = re.match(r'^#{1,6} (.*)$', x.rstrip())
    return m.group(1).strip() if m else None
def tsv(name):
    p = LOGS + name + '.tsv'
    return [l.split('\t') for l in open(p, encoding='utf-8').read().split('\n') if l] if os.path.exists(p) else []

changed = set(int(r[0]) for r in tsv('line_changed'))
dropped = {int(r[0]): r[1] for r in tsv('dropped')}
MERGED = set()
for a, b in r3parse.loadj(LOGS + 'merges.json'):
    MERGED |= set(range(a, b + 1))
PATCHED = set(x.rstrip() for x in r3parse.loadj(LOGS + 'master_patched.json'))
TITLE_EDITED = {1205, 5619, 7118}
CLOSURE = set(range(7492, 7517))
OPS_LINK = {17: 'C66', 727: 'C66'}

# R4 multisets
fence = False
RAW = collections.Counter(); HEAD = collections.Counter(); HEADTITLE = collections.Counter()
for x in D:
    RAW[x.rstrip()] += 1
    h = hnorm(x)
    if h is not None:
        HEAD[h] += 1
        HEADTITLE[re.sub(r'^(\d+(?:\.\d+)*\.?\s+)', '', h)] += 1
DTXT = T

def cell_preserved(line):
    parts = [c.strip() for c in line.strip().strip('|').split('|')] if line.lstrip().startswith('|') else [line.strip()]
    parts = [p for p in parts if len(p) >= 6 and not re.fullmatch(r':?-{3,}:?', p)]
    return bool(parts) and all(p in DTXT for p in parts)

CATS = ['identical', 'heading_level', 'heading_renumbered', 'link_anchor', 'corrected', 'justified', 'unexplained']
def cover(name, lines, classify=None):
    c = collections.Counter(); unexpl = []
    for n, x in lines:
        if not x.strip(): continue
        k = x.rstrip()
        if RAW[k] > 0:
            RAW[k] -= 1; c['identical'] += 1; continue
        h = hnorm(x)
        if h is not None and HEAD[h] > 0:
            HEAD[h] -= 1; c['heading_level'] += 1; continue
        if h is not None:
            t = re.sub(r'^(\d+(?:\.\d+)*\.?\s+)', '', h)
            if HEADTITLE[t] > 0:
                HEADTITLE[t] -= 1; c['heading_renumbered'] += 1; continue
        cat = classify(n, x) if classify else None
        if cat: c[cat] += 1
        else:
            c['unexplained'] += 1; unexpl.append((n, x[:120]))
    row = dict(src=name, total=sum(c.values()), **{k: c[k] for k in CATS})
    res['coverage'].append(row)
    if unexpl: res['problems'].append({name: unexpl[:40]})

# ---- INV payload (byte level)
inv_bytes = open(IN + 'demo.html', 'rb').read()
payload = None
m = re.search(r'\n````html\n(.*?)\n````\n', T, re.S)
if m: payload = (m.group(1) + ('\n' if inv_bytes.endswith(b'\n') else '')).encode('utf-8')
res['checks']['inv_payload_sha256'] = hashlib.sha256(payload).hexdigest() if payload else None
res['checks']['inv_source_sha256'] = hashlib.sha256(inv_bytes).hexdigest()
res['checks']['inv_payload_identical'] = payload == inv_bytes
res['checks']['inv_fenced'] = bool(m)

for key, fname, cls in (('INV', 'demo.html', None), ('SQ', 'quality.md', None), ('UX', 'adaptive.md', None),
                        ('PS', 'settings.md', None), ('OPS', 'ops.md', lambda n, x: 'link_anchor' if n in OPS_LINK else None)):
    cover(key, list(enumerate(open(IN + fname, encoding='utf-8').read().split('\n'), 1)), cls)

M = open(IN + 'master-1.1.0.md', encoding='utf-8').read().split('\n')
def m_classify(n, x):
    if n <= 25: return 'justified'
    if x.rstrip() in PATCHED: return 'corrected'
    if cell_preserved(x): return 'corrected'
    return None
cover('M110', list(enumerate(M, 1)), m_classify)

L, K, S, SEC = r3parse.load()
def r3_classify(n, x):
    if n in dropped: return 'justified'
    if re.fullmatch(r'[\s|:\-\[\]{},`]*', x): return 'justified'   # table separators and JSON brackets are regenerated
    if n in TITLE_EDITED: return 'corrected'
    if n in CLOSURE and (not x.strip() or x.startswith('<!--') or re.match(r'^#{1,6} |^\|-', x)): return 'justified'
    if n in MERGED and (re.match(r'^#{1,6} ', x) or (x.startswith('|') and n < len(L) and re.match(r'^\|\s*-', L[n]))): return 'justified'
    if n in changed: return 'corrected'
    if x.startswith('<!--'): return 'justified'
    if K[n-1] == 'R2APP' and x.startswith('|'):
        c = [z.strip() for z in x.strip().strip('|').split('|')]
        if re.match(r'^:?-{3,}', c[0]) or c[0] in ('U', 'WP', 'Gate'): return 'justified'
        if 5786 <= n <= 5840: return 'justified' if (c[-1] in DTXT or n in changed) else None
        if 6879 <= n <= 6966:
            if c[0] in ('U39', 'U41', 'U42', 'U46-core', 'U46-full'): return 'corrected' if c[3] in DTXT else None
            return 'corrected' if (c[3] in DTXT and (c[4] in DTXT or n in changed)) else None
        if 7004 <= n <= 7016: return 'corrected' if sum(1 for z in c if z in DTXT) >= len(c) - 2 else None
    if cell_preserved(x): return 'corrected'
    if re.match(r'^#{1,6} ', x):
        t = re.sub(r'^#{1,6} (\d+(?:\.\d+)*\s+)?', '', x).strip()
        if any(t in d for d in D if d.startswith('#')): return 'corrected'
    return None
cover('R3', [(n, L[n-1]) for n in range(1, len(L)+1) if K[n-1] in ('NOVEL', 'R2APP')], r3_classify)   # R3 copies of the ops annex are verified under OPS

# ---- structure
def slug(h):
    h = h.strip().lower()
    h = ''.join(ch for ch in h if ch in ' -_' or unicodedata.category(ch)[0] in 'LNM')
    return h.replace(' ', '-')
fence = False; prev = 1; jumps = []; anchors = collections.Counter(); heads = []
for i, x in enumerate(D, 1):
    if re.match(r'^(```|````)', x): fence = not fence; continue
    if fence: continue
    for a in re.findall(r'<a id="([^"]+)"></a>', x): anchors[a] += 1
    mm = re.match(r'^(#{1,6}) ', x)
    if mm:
        lv = len(mm.group(1))
        if lv > prev + 1: jumps.append((i, x[:70]))
        prev = lv; heads.append(x)
res['checks']['heading_jumps'] = len(jumps)
res['checks']['duplicate_anchors'] = [a for a, c in anchors.items() if c > 1]
for h in heads: anchors[slug(re.sub(r'^#+ ', '', h))] += 0
frag = set(re.findall(r'\]\(#([^)\s]+)\)', T))
res['checks']['missing_anchor_targets'] = sorted(f for f in frag if f not in anchors)
nums = collections.Counter(re.match(r'^#{2,4} (\d+(?:\.\d+)+) ', h).group(1) for h in heads if re.match(r'^#{2,4} (\d+(?:\.\d+)+) ', h))
res['checks']['duplicate_section_numbers_h2_h4'] = [k for k, v in nums.items() if v > 1]
fence = False; bad = 0; hdr = None
for x in D:
    if re.match(r'^(```|````)', x): fence = not fence; hdr = None; continue
    if fence: continue
    if x.startswith('|'):
        c = len(re.split(r'(?<!\\)\|', x.strip().strip('|')))
        if hdr is None: hdr = c
        elif c != hdr: bad += 1
    else: hdr = None
res['checks']['table_shape_errors'] = bad
pat = {'turn ref': r'turn\d{4,}', 'vcgf.io': r'vcgf\.io/', 'placeholder': r'\bTO' + r'DO\b|\bFIX' + r'ME\b|\bT' + r'BD\b'}
res['checks']['forbidden'] = {k: len(re.findall(v, T)) for k, v in pat.items()}
res['checks']['leftover_tokens'] = len(re.findall(r'⟦|[\x00-\x05]', T))

# ---- JSON examples
blocks = [b for b in re.findall(r'\n```json\n(.*?)\n```', T, re.S) if '"work_package' in b or '"rule_id"' in b]
jres = []
for bl in blocks:
    try:
        o = json.loads(bl); jres.append(dict(ok=True, record_type=o.get('record_type'), bad_flags=[k for k in ('release_authorized', 'deployment_authorized') if k in o]))
    except Exception as e:
        jres.append(dict(ok=False, err=str(e)[:80]))
res['checks']['json_examples'] = jres

# ---- plan integrity
import auth_blocks as AB, r401
nodes = AB.DAG['nodes']
def ph(w): return int(re.match(r'\d+', nodes[w]['phase']).group(0)) if w in nodes else None
rows = [x for x in D if x.startswith('|') and re.search(r'`TC-(Q\d{3}|A\d{2}|PS-\d{2}|AUD-\d{2}|BIN-\d{2}|API-\d{2}|IMP-\d{2}|NUM-\d{2}|T\d{2})`', x)]
viol = []; tcs = collections.Counter()
for x in rows:
    t = re.search(r'`TC-([A-Z]+-?\d+)`', x).group(1); tcs[t] += 1
    w = re.findall(r'\[`([UW]\d{2}(?:-core|-full)?)`\]', x); g = re.findall(r'GATE-(\d)', x)
    if w and g and ph(w[0]) is not None and ph(w[0]) > int(g[0]): viol.append((t, w[0], g[0]))
res['checks']['tc_rows'] = sum(1 for k in tcs if not k.startswith('T'))
res['checks']['tc_T_rows'] = sum(1 for k in tcs if k.startswith('T'))
res['checks']['tc_duplicates'] = [k for k, v in tcs.items() if v > 1]
res['checks']['phase_after_gate_violations'] = viol
# gate table: annex column package phases
gv = []
for x in D:
    mm = re.match(r'^\| (GATE-\d)\S* ', x)
    if not mm: continue
    gate = int(mm.group(1)[-1]); c = [z.strip() for z in x.strip().strip('|').split('|')]
    for w in re.findall(r'(?<![A-Za-z0-9-])(U\d\d(?:-core|-full)?)(?![\w-])', c[5]):
        if w in nodes and ph(w) > gate: gv.append((mm.group(1), w))
res['checks']['gate_annex_package_phase_violations'] = gv
# textual order assertions
WP = r'(?:W00|U\d\d(?:-core|-full)?)'
ov = []
for i, x in enumerate(D, 1):
    for a, rest in re.findall(r'(' + WP + r')\s+بعد\s+((?:' + WP + r'(?:\s*(?:،|و|,)\s*)?)+)', x):
        for b in re.findall(WP, rest):
            if a in nodes and b in nodes and ph(b) > ph(a): ov.append((i, a, 'بعد', b))
    for a, b in re.findall(r'(' + WP + r')\s+ثم\s+(?:' + r'[^|]{0,30}?)?(' + WP + r')', x):
        if a in nodes and b in nodes and ph(a) > ph(b): ov.append((i, a, 'ثم', b))
    if re.search(r'U49-full[^|.،]{0,40}بعد\s+(?:' + WP + r'\s*(?:و|،)\s*)*U24-full', x): ov.append((i, 'U49-full', 'بعد', 'U24-full'))
res['checks']['text_order_violations'] = ov
res['checks']['dag'] = dict(nodes=len(nodes), acyclic=AB.DAG['acyclic'], missing=AB.DAG['missing'], phase_viol=AB.DAG['phase_viol'], conditional=AB.DAG['research_dep'])
# reverse index equality
rsum = 0; rset = set()
sec = re.search(r'### \d+\.\d+ الفهرس العكسي.*?\n(\| حزمة الدليل.*?)\n\n', T, re.S)
if sec:
    for x in sec.group(1).split('\n')[2:]:
        c = [z.strip() for z in x.strip().strip('|').split('|')]
        rsum += int(c[2])
        for tok in c[3].split('، '):
            if tok == '—': continue
            rset |= set(r401.expand(tok))
res['checks']['reverse_index'] = dict(total=rsum, equal_to_matrix=rset == set(r401.MA))
_, bm, other = r401.batches_block()
allb = [k for v in bm.values() for k in v]
res['checks']['gate2_batches'] = dict(u11=len(allb), overlap=len(allb) - len(set(allb)), other=len(other), total=len(allb) + len(other))
br = os.path.join(os.path.dirname(DOC), 'vcgf-local-branch-register.csv')
if os.path.exists(br):
    rr = list(csv.DictReader(open(br, encoding='utf-8')))
    res['checks']['branch_register'] = dict(rows=len(rr), unique=len(set(r['branch_id'] for r in rr)), refs=len(set(r['ref'] for r in rr)))
# research qualifier and ids
fence = False; resrows = []
for i, x in enumerate(D, 1):
    if re.match(r'^(```|````)', x): fence = not fence; continue
    if fence or not x.startswith('|'): continue
    if re.search(r'(?<![A-Za-z0-9_])U4[12](?![\d-])', x) and not re.search(r'بحثي|RFC|^\| U4[12] \||N0[89]|`U4[12]` · GATE|Revision 3\.0|Revision 2\.0', x):
        resrows.append(i)
res['checks']['research_ids_in_tables_without_qualifier'] = resrows
res['checks']['bytes'] = len(T.encode()); res['checks']['lines'] = len(D)
res['checks']['sha256'] = hashlib.sha256(T.encode()).hexdigest()
res['unexplained_total'] = sum(r['unexplained'] for r in res['coverage'])
r3parse.dumpj(res, WORK + '/build/audit.json')
for r in res['coverage']: print(r)
for k, v in res['checks'].items():
    if k != 'sha256': print(k, ':', v if not isinstance(v, list) else (len(v), v[:8]))
for p in res['problems']:
    for k, v in p.items():
        print('UNEXPLAINED', k, len(v))
        for z in v[:15]: print('   ', z)
