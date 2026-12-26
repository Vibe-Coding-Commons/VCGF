# VCGF — Vibe Coding Governance Framework
# SPDX-FileCopyrightText: 2026 Eng. Hamada Sami
# SPDX-License-Identifier: Apache-2.0
# Founder & Maintainer: Eng. Hamada Sami
"""Independent validator for Revision 4.0.2 (section 24.12).

Reads only the delivered files under ROOT and the archived 4.0.1 baseline. It
imports nothing from the generator; every expectation below is its own
specification, taken from the 4.0.2 brief and the review notes.

usage: validate_r402.py ROOT --mode strict|report --report OUT.json [--repo REPO] [--as-of YYYY-MM-DD]
exit : 0 pass | 10 data rejected | 11 mandatory check undecided | 12 input missing
       | 13 report not written | anything else = tool failure
"""
import argparse, csv, datetime, difflib, hashlib, json, os, re, shutil, subprocess, sys, time, unicodedata

VERSION = '4.0.2-validator-1'
DOC = 'docs/strategy/vcgf-unified-master-blueprint.ar.md'
WORK = 'docs/strategy/vcgf-local-branch-register.csv'
TPL = 'docs/strategy/branch-register/vcgf-branch-template.csv'
RUNLOG = 'docs/strategy/branch-register/vcgf-branch-run-log.csv'
SCHEMAS = 'docs/strategy/schemas'
BASELINE = 'docs/project-history/strategy-2026-12/r401/revision-4.0.1.ar.md.txt'
BASE_SHA = 'f0d0b5469b6beb8a2c04a612650684658994068ae62ffd3e3167b9e5b71e96e6'
INV_SHA = '22ca574b9e9acfefd35194ba8e6b0f023fc4466a3e7480cf49302d94497aaf1b'

# ---- specification (independent of the generator) ----
FAMILIES = {'Q': 126, 'A': 12, 'PS': 64, 'AUD': 30, 'BIN': 20, 'API': 30, 'IMP': 25, 'NUM': 15}
N_REFS, N_BRANCH, N_T, N_TLINKS, N_X, N_WP, N_RESEARCH = 322, 966, 24, 184, 10, 66, 5
RESEARCH = {'U39', 'U41', 'U42', 'U46-core', 'U46-full'}
ALLOWED_COND = {('U36', 'U46-full'), ('U37', 'U46-full'), ('U40-full', 'U39')}
REQUIRED_DEPS = {'U49-full': {'U49-core', 'U11-full', 'U15', 'U24-core'}, 'U49-core': {'U43-core', 'U17'}}
BATCH_SPEC = {'B1': 25, 'B2': 14, 'B3': 17, 'B4': 15, 'B5': 8, 'B6': 14, 'IND': 73}
REASSIGNED = ('Q015 Q017 Q031 Q037 Q041 Q055 Q064 Q067 Q114 A02 A11 PS-31 PS-35 PS-36 PS-37 AUD-15 AUD-16 '
              'AUD-17 BIN-17 IMP-02 NUM-02 NUM-13').split()
MANDATORY_SECTIONS = ['0.6', '0.7', '0.7.1', '0.7.2', '12.1', '14.3', '15.9', '20.7', '22.16', '22.16.1', '22.17',
                      '22.17.1', '22.17.2', '22.18', '22.20', '23.1', '23.2', '23.6', '24.7', '24.7.1', '24.10',
                      '24.11', '24.12']
TEMPLATE_COLS = ['branch_id', 'ref', 'family', 'branch', 'evidence_wp', 'first_evidence_gate', 'rule_version']
WORK_REQ = TEMPLATE_COLS + ['definition_status', 'applicability', 'not_applicable_reason', 'design_status', 'input',
                            'runner', 'expected_effect', 'prohibited_effect', 'faulty_sample', 'evidence_plan',
                            'design_hash', 'design_rule_version', 'reevaluation']
DESIGN_FIELDS = ['input', 'runner', 'expected_effect', 'prohibited_effect', 'faulty_sample', 'evidence_plan']
RUN_REQ = ['branch_id', 'rule_version', 'implementation_sha', 'environment_id', 'attempt', 'execution_status',
           'test_result', 'observed_decision', 'enforcement_outcome', 'observed_effect', 'evidence_validity',
           'conformance_status', 'evidence_ref', 'evidence_sha256', 'design_hash', 'recorded_at']
DEC_TYPES = {'annex_content_acceptance', 'document_adoption', 'u49_decision', 'phase_acceptance',
             'release_authorization', 'deployment_authorization', 'research_promotion', 'remediation_approval',
             'exception_grant'}
NEG = {'لا', 'ليس', 'ليست', 'لن', 'لم', 'غير', 'دون', 'بلا', 'بدون', 'ولا', 'ولم', 'ولن', 'وليس', 'NOT', 'not'}
GATE_RANK = {'GATE-0': 0, 'GATE-1': 1, 'GATE-2': 2, 'GATE-3': 3, 'GATE-4': 4, 'GATE-5': 5, 'GATE-6': 6, 'GATE-6+': 7}
REFRX = r'(?:Q\d{3}|A\d{2}|PS-\d{2}|AUD-\d{2}|BIN-\d{2}|API-\d{2}|IMP-\d{2}|NUM-\d{2})'
WPRX = r'(?:W00|U\d{2}(?:-core|-full)?)'


class Ctx:
    def __init__(self, root, file_rel):
        self.errors, self.checks, self.root = [], {}, root

    def err(self, check, code, file, line, ident, expected, observed):
        self.errors.append(dict(check=check, code=code, file=file, line=line, id=ident,
                                expected=str(expected)[:300], observed=str(observed)[:300]))

    def done(self, check, status=None):
        n = sum(1 for e in self.errors if e['check'] == check)
        self.checks[check] = dict(status=status or ('FAIL' if n else 'PASS'), errors=n)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def slug(text):
    t = re.sub(r'^#+\s*', '', text).strip().lower()
    return ''.join(ch for ch in t if ch in '-_ ' or unicodedata.category(ch)[0] in 'LMN').replace(' ', '-')


def ref_key(r):
    m = re.match(r'([A-Z]+)-?(\d+)$', r)
    return m.group(1), int(m.group(2))


def fmt_ref(fam, n):
    return f'{fam}{n:03d}' if fam == 'Q' else f'{fam}{n:02d}' if fam == 'A' else f'{fam}-{n:02d}'


def expand(text):
    """Expand ID lists with ranges such as 'API-02–API-05' or 'Q029–Q030'."""
    out = []
    for m in re.finditer(rf'({REFRX})(?:\s*[–-]\s*({REFRX}))?', text):
        a, b = m.group(1), m.group(2)
        if b and ref_key(a)[0] == ref_key(b)[0]:
            fam, x = ref_key(a)
            out += [fmt_ref(fam, i) for i in range(x, ref_key(b)[1] + 1)]
        else:
            out.append(a)
            if b:
                out.append(b)
    return out


def expand_tx(text, p):
    out = []
    for m in re.finditer(rf'{p}(\d\d)(?:\s*[–-]\s*{p}(\d\d))?', text):
        a = int(m.group(1)); b = int(m.group(2)) if m.group(2) else a
        out += [f'{p}{i:02d}' for i in range(a, b + 1)]
    return out


def cells(row):
    t = re.sub(r'`[^`]*`', lambda m: m.group(0).replace('|', '¦'), row.strip())
    t = t.replace('\\|', '¦')
    parts = t.split('|')
    if parts and parts[0] == '':
        parts = parts[1:]
    if parts and parts[-1] == '':
        parts = parts[:-1]
    return [p.strip() for p in parts]


class Doc:
    def __init__(self, lines):
        self.lines = lines
        self.fenced = [False] * len(lines)
        f = None
        for i, l in enumerate(lines):
            m = re.match(r'^(`{3,}|~{3,})', l)
            if f is None and m:
                f = m.group(1); self.fenced[i] = True; continue
            if f is not None:
                self.fenced[i] = True
                if l.startswith(f) and l.strip() == f:
                    f = None
        self.heads = [(i, len(re.match(r'#+', l).group(0)), l) for i, l in enumerate(lines)
                      if not self.fenced[i] and re.match(r'#{1,6} ', l)]

    def section(self, num):
        """Line range of the heading whose number is num, until the next heading of same or higher level."""
        for k, (i, lv, l) in enumerate(self.heads):
            if re.match(rf'#+ {re.escape(num)} ', l):
                end = len(self.lines)
                for j, lv2, _ in self.heads[k + 1:]:
                    if lv2 <= lv:
                        end = j; break
                return i, end
        return None

    def tables(self, a, b):
        out, cur = [], []
        for i in range(a, b):
            l = self.lines[i]
            if l.startswith('|') and not self.fenced[i]:
                cur.append(i)
            else:
                if cur:
                    out.append(cur)
                cur = []
        if cur:
            out.append(cur)
        return out


# ------------------------------------------------------------------ checks
def check_preservation(C, d, base, root):
    ck = 'preservation'
    new = d.lines
    hist = {}
    sec = d.section('24.10')
    if sec is None:
        C.err(ck, 'E-PRES-HISTORY-MISSING', DOC, 0, '24.10', 'history section', 'absent'); C.done(ck); return {}
    i = sec[0]
    while i < sec[1]:
        m = re.match(r'^\*\*(K\d\d) · ([^·]+) · 4\.0\.1 السطر (\d+) \(`([0-9a-f]{16})`\) ← 4\.0\.2 السطر (\d+)\.\*\*', new[i])
        if m:
            j = i + 1
            while j < sec[1] and not new[j].startswith('`````'):
                j += 1
            old = new[j + 1] if j + 2 < len(new) and new[j + 2] == '`````' else None
            drops = re.findall(r'`([^`]+)`', new[i].split('الرموز المسقطة عمدًا:', 1)[1]) if 'الرموز المسقطة عمدًا:' in new[i] else []
            hist[int(m.group(3))] = dict(k=m.group(1), sha16=m.group(4), dest=int(m.group(5)), old=old, line=i + 1, drops=drops)
            i = j + 3
            continue
        i += 1
    for bl, h in hist.items():
        if bl < 1 or bl > len(base) or h['old'] != base[bl - 1]:
            C.err(ck, 'E-HIST-MISMATCH', DOC, h['line'], h['k'], 'verbatim 4.0.1 line %d' % bl, (h['old'] or '')[:80])
        elif sha(base[bl - 1].encode())[:16] != h['sha16']:
            C.err(ck, 'E-HIST-SHA', DOC, h['line'], h['k'], sha(base[bl - 1].encode())[:16], h['sha16'])
    sm = difflib.SequenceMatcher(None, base, new, autojunk=False)
    marker_ok = set()
    hist_lo = sec[0]
    for op, a1, a2, b1, b2 in sm.get_opcodes():
        if op in ('delete', 'replace'):
            rep = ' '.join(new[b1:b2])
            for bl in range(a1 + 1, a2 + 1):
                h = hist.get(bl)
                if h is None:
                    C.err(ck, 'E-PRES-LOST', DOC, b1 + 1, f'4.0.1:{bl}', base[bl - 1][:120], 'absent or altered without history')
                    continue
                if not (b1 + 1 <= h['dest'] <= max(b2, b1 + 1)):
                    C.err(ck, 'E-PRES-DEST', DOC, b1 + 1, h['k'], h['dest'], f'{b1 + 1}-{b2}')
                for tok in crit_tokens(base[bl - 1]):
                    if tok not in crit_tokens(rep) and tok not in h['drops']:
                        C.err(ck, 'E-PRES-TOKEN-DROP', DOC, b1 + 1, h['k'], tok, 'missing in active text')
        if op in ('insert', 'replace'):
            for j in range(b1, b2):
                marker_ok.add(j)
    # every inserted run must be a declared edit, a compat anchor, inside 24.10-24.12, or carry a 4.0.2 mark
    runs, cur = [], []
    for j in sorted(marker_ok):
        if cur and j != cur[-1] + 1:
            runs.append(cur); cur = []
        cur.append(j)
    if cur:
        runs.append(cur)
    dests = {h['dest'] - 1 for h in hist.values()}
    end2412 = d.section('24.12')[1] if d.section('24.12') else hist_lo
    for r in runs:
        txt = '\n'.join(new[j] for j in r)
        if r[0] >= hist_lo and r[-1] < end2412:
            continue
        if 'إضافة 4.0.2' in txt or any(j in dests for j in r):
            continue
        if all(re.match(r'^(<a id="[^"]+"></a>|)$', new[j]) for j in r):
            continue
        C.err(ck, 'E-PRES-UNMARKED-ADD', DOC, r[0] + 1, '', 'marked 4.0.2 addition', new[r[0]][:80])
    C.done(ck)
    return hist


def crit_tokens(s):
    toks = set(re.findall(r'\d+(?:[.,]\d+)*', s))
    toks |= {w for w in re.findall(r'[\w\u0600-\u06FF]+', s) if w in NEG}
    toks |= set(re.findall(rf'{REFRX}|{WPRX}|GATE-\d\+?|[A-Z][A-Z_]{{3,}}', s))
    return toks


def check_structure(C, d, base_doc, repo, root):
    ck = 'structure'
    slugs, seen = set(), {}
    for i, lv, l in d.heads:
        s = slug(l)
        n = seen.get(s, 0)
        slugs.add(s if n == 0 else f'{s}-{n}')
        seen[s] = n + 1
    anchors = {}
    for i, l in enumerate(d.lines):
        if d.fenced[i]:
            continue
        for a in re.findall(r'<a id="([^"]+)"></a>', l):
            if a in anchors or a in slugs:
                C.err(ck, 'E-STRUCT-ANCHOR-DUP', DOC, i + 1, a, 'unique anchor', 'duplicate')
            anchors[a] = i
    targets = slugs | set(anchors)
    prev = None
    for i, lv, l in d.heads:
        if prev is not None and lv > prev + 1:
            C.err(ck, 'E-STRUCT-HEADING-JUMP', DOC, i + 1, l[:40], f'level <= {prev + 1}', lv)
        prev = lv
    # numbered h2/h3/h4 order inside the main numbering
    last = {}
    for i, lv, l in d.heads:
        m = re.match(r'#{2,4} (\d+(?:\.\d+)*) ', l)
        if not m or lv - 1 != m.group(1).count('.') + 1:
            continue
        parts = tuple(int(x) for x in m.group(1).split('.'))
        par = parts[:-1]
        if par in last and parts[-1] <= last[par]:
            C.err(ck, 'E-STRUCT-HEADING-ORDER', DOC, i + 1, m.group(1), f'> {par}.{last[par]}', m.group(1))
        last[par] = parts[-1]
    for num in MANDATORY_SECTIONS:
        if d.section(num) is None:
            C.err(ck, 'E-STRUCT-SECTION-MISSING', DOC, 0, num, 'present', 'absent')
    for t in d.tables(0, len(d.lines)):
        w = len(cells(d.lines[t[0]]))
        for i in t[1:]:
            if len(cells(d.lines[i])) != w:
                C.err(ck, 'E-STRUCT-TABLE-SHAPE', DOC, i + 1, '', w, len(cells(d.lines[i])))
    file_links_undecided = False
    docdir = os.path.dirname(os.path.join(root, DOC))
    for i, l in enumerate(d.lines):
        if d.fenced[i]:
            continue
        for tgt in re.findall(r'\]\(([^)\s]+)\)', re.sub(r'`[^`]*`', '', l)):
            if tgt.startswith('#'):
                if tgt[1:] not in targets:
                    C.err(ck, 'E-STRUCT-LINK-BROKEN', DOC, i + 1, tgt, 'existing anchor', 'missing')
            elif not re.match(r'^(https?:|mailto:)', tgt):
                p = tgt.split('#')[0]
                if not p:
                    continue
                local = os.path.normpath(os.path.join(docdir, p))
                if os.path.exists(local):
                    continue
                if repo is None:
                    file_links_undecided = True
                    continue
                rel = os.path.relpath(local, root)
                if not os.path.exists(os.path.join(repo, rel)):
                    C.err(ck, 'E-STRUCT-FILE-LINK', DOC, i + 1, tgt, 'existing file', 'missing')
    bd = Doc(base_doc)
    bslugs, seen = set(), {}
    for i, lv, l in bd.heads:
        s = slug(l); n = seen.get(s, 0); bslugs.add(s if n == 0 else f'{s}-{n}'); seen[s] = n + 1
    for i, l in enumerate(base_doc):
        if not bd.fenced[i]:
            bslugs |= set(re.findall(r'<a id="([^"]+)"></a>', l))
    for s in sorted(bslugs - targets):
        C.err(ck, 'E-STRUCT-ANCHOR-COMPAT', DOC, 0, s, 'anchor kept from 4.0.1', 'missing')
    C.done(ck)
    if file_links_undecided:
        C.checks['file_links'] = dict(status='UNDECIDED', errors=0, note='repository path not given')
    else:
        C.checks['file_links'] = dict(status='PASS' if not any(e['code'] == 'E-STRUCT-FILE-LINK' for e in C.errors) else 'FAIL', errors=0)


def parse_matrix(C, d):
    ck = 'matrix'
    m = {}
    for i, l in enumerate(d.lines):
        if d.fenced[i] or not l.startswith('|'):
            continue
        c = cells(l)
        if not c:
            continue
        r = re.search(rf'`TC-({REFRX})`', c[0])
        if not r or re.search(r'TC-[A-Z]+-?\d+-[PNF]', c[0]):
            continue
        o = re.search(rf'`({WPRX})`\]?(?:\([^)]*\))?\s*·\s*\[?(GATE-[0-6]\+?)', l)
        if not o:
            continue
        ref = r.group(1)
        if ref in m:
            C.err(ck, 'E-MATRIX-DUP', DOC, i + 1, ref, 'one row', 'duplicate')
        m[ref] = (o.group(1), o.group(2), i + 1)
    fam = {}
    for ref in m:
        fam[ref_key(ref)[0]] = fam.get(ref_key(ref)[0], 0) + 1
    for f, n in FAMILIES.items():
        if fam.get(f, 0) != n:
            C.err(ck, 'E-MATRIX-COUNT', DOC, 0, f, n, fam.get(f, 0))
    C.done(ck)
    return m


def parse_plan(C, d):
    ck = 'dependencies'
    sec = need(C, d, '23.1', ck)
    wps = {}
    if sec is None:
        C.done(ck); return wps
    for t in d.tables(*sec):
        hdr = cells(d.lines[t[0]])
        for i in t[2:]:
            c = cells(d.lines[i])
            if len(c) < 3 or not re.fullmatch(WPRX, c[0]):
                continue
            ph = re.match(r'(\d)(\+)?', c[1])
            deps, trans = [], set()
            dc = c[2]
            for pm in re.finditer(r'\(([^)]*متع[^)]*)\)', dc):
                trans |= set(re.findall(WPRX, pm.group(1)))
            dc = re.sub(r'\([^)]*متع[^)]*\)', '', dc)
            for mm in re.finditer(rf'({WPRX})(\s*\(حافة مشروطة)?', dc):
                deps.append((mm.group(1), bool(mm.group(2))))
            wps[c[0]] = dict(phase=int(ph.group(1)) + (0.5 if ph.group(2) or 'اختياري' in c[1] else 0),
                             deps=deps, trans=trans, line=i + 1, text=' | '.join(c[3:]), raw=c)
    nonres = [w for w in wps if w not in RESEARCH]
    if len(nonres) != N_WP or len([w for w in wps if w in RESEARCH]) != N_RESEARCH:
        C.err(ck, 'E-DEP-WP-COUNT', DOC, sec[0] + 1, '23.1', f'{N_WP}+{N_RESEARCH}', f'{len(nonres)}+{len(wps) - len(nonres)}')
    for w, v in wps.items():
        for dep, cond in v['deps']:
            if dep not in wps:
                C.err(ck, 'E-DEP-UNKNOWN', DOC, v['line'], w, 'known package', dep); continue
            if w in RESEARCH:
                continue
            if dep in RESEARCH and not cond:
                C.err(ck, 'E-DEP-RESEARCH-MANDATORY', DOC, v['line'], w, 'conditional edge', dep)
            if dep in RESEARCH and cond and (w, dep) not in ALLOWED_COND:
                C.err(ck, 'E-DEP-COND-UNDECLARED', DOC, v['line'], w, sorted(ALLOWED_COND), dep)
            if dep not in RESEARCH and wps[dep]['phase'] > v['phase']:
                C.err(ck, 'E-DEP-ORDER', DOC, v['line'], w, f'dep phase <= {v["phase"]}', f'{dep}:{wps[dep]["phase"]}')
        for rid in RESEARCH:
            if w in RESEARCH:
                break
            for s in re.split(r'[؛.]', v['text']):
                if re.search(rf'(?:بعد|يعتمد على|ينتظر|يتطلب|يشترط)\s+(?:\S+\s+){{0,2}}{re.escape(rid)}(?![\w-])', s) \
                        and not re.search(r'RFC|مشروط', s):
                    C.err(ck, 'E-DEP-TEXT-IMPLICIT', DOC, v['line'], w, f'{rid} with RFC/conditional qualifier', s.strip()[:80])
    cond_of = {w: {x for x, c in v['deps'] if c and x in RESEARCH} for w, v in wps.items()}

    def waits(w, seen=()):
        r = set(cond_of.get(w, ()))
        for x, c in wps.get(w, {}).get('deps', []):
            if not c and x in wps and x not in seen and x not in RESEARCH:
                r |= waits(x, seen + (w,))
        return r
    for w, v in wps.items():
        if w in RESEARCH:
            continue
        need_w = waits(w) - cond_of.get(w, set())
        for r in sorted(need_w - v['trans']):
            C.err(ck, 'E-DEP-TRANSITIVE-UNDECLARED', DOC, v['line'], w, f'transitive wait on {r} noted', 'absent')
        for r in sorted(v['trans'] - need_w - cond_of.get(w, set())):
            C.err(ck, 'E-DEP-TRANSITIVE-SPURIOUS', DOC, v['line'], w, 'no such transitive wait', r)
    for w, req in REQUIRED_DEPS.items():
        have = {x for x, _ in wps.get(w, {}).get('deps', [])}
        for r in sorted(req - have):
            C.err(ck, 'E-DEP-INVARIANT', DOC, wps.get(w, {}).get('line', 0), w, r, 'missing')
    for variant in ('accept', 'reject'):
        g = {w: {x for x, c in v['deps'] if not c and x in wps} for w, v in wps.items()}
        ph = {w: v['phase'] for w, v in wps.items()}
        if variant == 'reject':
            g['ALT-REG'], ph['ALT-REG'] = {'U43-core', 'U17'}, 2
            for w in list(g):
                g[w] = {('ALT-REG' if x == 'U49-core' else x) for x in g[w] if x != 'U49-full'}
            g.pop('U49-core', None); g.pop('U49-full', None)
        cyc = find_cycle(g)
        if cyc:
            C.err(ck, 'E-DEP-CYCLE', DOC, sec[0] + 1, variant, 'acyclic', ' -> '.join(cyc))
        for w, ds in g.items():
            for x in ds:
                if x in ph and w in ph and x not in RESEARCH and w not in RESEARCH and ph[x] > ph[w]:
                    if variant == 'reject':
                        C.err(ck, 'E-DEP-VARIANT-REJECT', DOC, 0, w, f'dep phase <= {ph[w]}', x)
    # dependency claims in prose: "A يعتمد على B"
    for i, l in enumerate(d.lines):
        if d.fenced[i] or l.startswith('|') or (d.section('24.10') and d.section('24.10')[0] <= i < d.section('24.10')[1]):
            continue
        for mm in re.finditer(rf'({WPRX}) (?:يعتمد|تعتمد) على ({WPRX})', l):
            a, b = mm.group(1), mm.group(2)
            if a in wps and b in wps and b not in RESEARCH and wps[b]['phase'] > wps[a]['phase']:
                C.err(ck, 'E-DEP-TEXT-CLAIM', DOC, i + 1, a, f'{b} not later than {a}', f'{b}:{wps[b]["phase"]}')
    # rejection path for U49 (15.9)
    s159 = need(C, d, '15.9', ck)
    para = next((d.lines[i] for i in range(*s159) if d.lines[i].startswith('**إن رُفض U49.**')), '') if s159 else ''
    if not ('U43-core' in para and 'GATE-2' in para and 'GATE-3' in para and all(r in para for r in REASSIGNED)
            and re.search(r'Q089.*U43-full', para) and 'لا يصلح بديلًا' in para):
        C.err(ck, 'E-U49-FALLBACK', DOC, (s159 or (0,))[0] + 1, '15.9', 'U43-core or early package before GATE-2; 22 refs and 6 journeys before GATE-3', para[:100])
    C.done(ck)
    return wps


def need(C, d, num, ck):
    s = d.section(num)
    if s is None:
        C.err(ck, 'E-STRUCT-SECTION-MISSING', DOC, 0, num, 'section present', 'absent')
    return s


def find_cycle(g):
    state, stack = {}, []

    def visit(n):
        state[n] = 1; stack.append(n)
        for x in sorted(g.get(n, ())):
            if state.get(x) == 1:
                return stack[stack.index(x):] + [x]
            if x in g and not state.get(x):
                r = visit(x)
                if r:
                    return r
        state[n] = 2; stack.pop()
        return None
    for n in sorted(g):
        if not state.get(n):
            r = visit(n)
            if r:
                return r
    return None


def check_gates(C, d):
    ck = 'gates'
    sec = need(C, d, '23.2', ck)
    if sec is None:
        C.done(ck); return
    for t in d.tables(*sec):
        for i in t[2:]:
            c = cells(d.lines[i])
            if not c or not c[0].startswith('GATE'):
                continue
            for cell in c[3:]:
                for seg in re.split(r'[؛]', cell):
                    if re.search(r'(?<![\w-])(U39|U41|U42|U46(?:-core|-full)?)(?![\w-])|جواز', seg) and \
                            not re.search(r'RFC|بحث|مشروط|خارج البوابة|قبل أي أتمتة', seg):
                        C.err(ck, 'E-GATE-RESEARCH', DOC, i + 1, c[0].split()[0], 'research condition only after RFC', seg.strip()[:90])
    C.done(ck)


def check_rindex(C, d, m, wps):
    ck = 'reverse_index'
    sec = need(C, d, '22.18', ck)
    if sec is None:
        C.done(ck); return {}
    owners = {}
    for ref, (w, g, _) in m.items():
        owners.setdefault(w, set()).add(ref)
    seen = {}
    rows = {}
    for t in d.tables(*sec):
        for i in t[2:]:
            c = cells(d.lines[i])
            if len(c) < 6:
                continue
            w = re.search(rf'`({WPRX})`', c[0])
            if not w:
                continue
            w = w.group(1)
            refs = expand(c[3])
            rows[w] = (c, i + 1)
            for r in refs:
                if r in seen:
                    C.err(ck, 'E-RINDEX-DUP', DOC, i + 1, r, 'one package', f'{seen[r]},{w}')
                seen[r] = w
            if set(refs) != owners.get(w, set()):
                C.err(ck, 'E-RINDEX-MEMBERS', DOC, i + 1, w, sorted(owners.get(w, set()) - set(refs)), sorted(set(refs) - owners.get(w, set())))
            if c[2].strip() != str(len(refs)) or len(refs) != len(owners.get(w, ())):
                C.err(ck, 'E-RINDEX-COUNT', DOC, i + 1, w, len(owners.get(w, ())), c[2])
            if w in wps and str(int(wps[w]['phase'])) != c[1].strip():
                C.err(ck, 'E-RINDEX-PHASE', DOC, i + 1, w, int(wps[w]['phase']), c[1])
    for w in owners:
        if w not in rows:
            C.err(ck, 'E-RINDEX-MISSING', DOC, sec[0] + 1, w, 'row present', 'absent')
    C.done(ck)
    return rows


def check_batches(C, d, m):
    ck = 'batches'
    sec = need(C, d, '22.20', ck)
    if sec is None:
        C.done(ck); return
    u11 = sorted(r for r, (w, g, _) in m.items() if w == 'U11-full')
    g2o = sorted(r for r, (w, g, _) in m.items() if g == 'GATE-2' and w != 'U11-full')
    fam = lambda r: ref_key(r)
    spec = {'B1': [r for r in u11 if fam(r)[0] == 'Q'],
            'B2': [r for r in u11 if fam(r)[0] == 'PS' and fam(r)[1] <= 35],
            'B3': [r for r in u11 if fam(r)[0] == 'PS' and fam(r)[1] >= 36],
            'B4': [r for r in u11 if fam(r)[0] in ('AUD', 'BIN')],
            'B5': [r for r in u11 if fam(r)[0] == 'API'],
            'B6': [r for r in u11 if fam(r)[0] in ('IMP', 'NUM')], 'IND': g2o}
    got, where = {}, {}
    for t in d.tables(*sec):
        for i in t[2:]:
            c = cells(d.lines[i])
            if len(c) < 4:
                continue
            k = c[0] if re.fullmatch(r'B\d', c[0]) else 'IND' if 'مستقل' in c[0] else None
            if not k:
                continue
            refs = expand(c[3])
            for r in refs:
                if r in where:
                    C.err(ck, 'E-BATCH-DUP', DOC, i + 1, r, 'one batch', f'{where[r]},{k}')
                where[r] = k
            got[k] = (refs, i + 1, c[2])
    for k, n in BATCH_SPEC.items():
        refs, ln, cnt = got.get(k, ([], sec[0] + 1, ''))
        if set(refs) != set(spec[k]):
            C.err(ck, 'E-BATCH-MEMBERS', DOC, ln, k, sorted(set(spec[k]) - set(refs)), sorted(set(refs) - set(spec[k])))
        if len(spec[k]) != n or cnt != str(n) or len(refs) != n:
            C.err(ck, 'E-BATCH-COUNT', DOC, ln, k, n, f'spec={len(spec[k])} cell={cnt} listed={len(refs)}')
    C.done(ck)


def check_tx(C, d, m, rows):
    ck = 'journeys'
    s, s13, s11, s19 = (need(C, d, n, ck) for n in ('14.12.2', '14.13', '14.11.2', '22.19'))
    if None in (s, s13, s11, s19):
        C.done(ck); return
    links, towner = {}, {}
    for t in d.tables(*s):
        for i in t[2:]:
            c = cells(d.lines[i])
            if len(c) < 3:
                continue
            tid = re.search(r'TC-(T\d\d)', c[0])
            if not tid:
                continue
            rr = expand(c[1])
            links[tid.group(1)] = set(rr)
            o = re.search(rf'`({WPRX})`\]?(?:\([^)]*\))?\s*·\s*\[?(GATE-[0-6]\+?)', c[2])
            towner[tid.group(1)] = (o.group(1), o.group(2), i + 1) if o else None
    n_links = sum(len(v) for v in links.values())
    if len(links) != N_T or n_links != N_TLINKS:
        C.err(ck, 'E-TX-LINKS', DOC, s[0] + 1, '14.12.2', f'{N_T} journeys, {N_TLINKS} links', f'{len(links)}, {n_links}')
    for tid, rs in links.items():
        for r in rs:
            if r not in m:
                C.err(ck, 'E-TX-UNKNOWN-REF', DOC, s[0] + 1, tid, 'known ref', r)
    for t in d.tables(*s13):
        for i in t[2:]:
            c = cells(d.lines[i])
            if len(c) < 4 or not re.fullmatch(r'T\d\d', c[0]):
                continue
            tid = c[0]
            o = re.search(rf'`({WPRX})` · (GATE-[0-6]\+?)', c[1])
            if not towner.get(tid) or not o or (o.group(1), o.group(2)) != towner[tid][:2]:
                C.err(ck, 'E-TX-OWNER', DOC, i + 1, tid, towner.get(tid, ('?', '?'))[:2], c[1])
                continue
            g = GATE_RANK[o.group(2)]
            late = {r for r in links.get(tid, ()) if r in m and GATE_RANK[m[r][1]] > g}
            listed = set(expand(c[2]))
            if late != listed:
                C.err(ck, 'E-TX-TIMING', DOC, i + 1, tid, sorted(late), sorted(listed))
            full = max([g] + [GATE_RANK[m[r][1]] for r in links.get(tid, ()) if r in m])
            if GATE_RANK.get(c[3].strip(), -1) != full:
                C.err(ck, 'E-TX-FULL-GATE', DOC, i + 1, tid, [k for k, v in GATE_RANK.items() if v == full][0], c[3])
    tpkg = {}
    for w, (c, ln) in rows.items():
        for tid in expand_tx(c[4], 'T'):
            tpkg.setdefault(tid, []).append(w)
            if towner.get(tid) and towner[tid][0] != w:
                C.err(ck, 'E-TX-RINDEX', DOC, ln, tid, towner[tid][0], w)
    for tid in links:
        if len(tpkg.get(tid, [])) != 1:
            C.err(ck, 'E-TX-RINDEX', DOC, s[0] + 1, tid, 'one owner row', tpkg.get(tid))
    xp = {}
    for t in d.tables(*s11):
        for i in t[2:]:
            c = cells(d.lines[i])
            if len(c) >= 4 and re.fullmatch(r'X\d\d', c[0]):
                xp[c[0]] = (set(re.findall(WPRX, c[3])), i + 1)
                for r in expand(c[2]):
                    if r not in m:
                        C.err(ck, 'E-TX-UNKNOWN-REF', DOC, i + 1, c[0], 'known ref', r)
    if len(xp) != N_X:
        C.err(ck, 'E-TX-X-COUNT', DOC, s11[0] + 1, 'X', N_X, len(xp))
    for w, (c, ln) in rows.items():
        for x in expand_tx(c[5], 'X'):
            if x in xp and w not in xp[x][0]:
                C.err(ck, 'E-TX-X-MEMBERS', DOC, ln, x, sorted(xp[x][0]), w)
    for x, (ps, ln) in xp.items():
        for w in ps:
            if w in rows and x not in expand_tx(rows[w][0][5], 'X'):
                C.err(ck, 'E-TX-X-MEMBERS', DOC, ln, x, f'{x} listed for {w}', 'absent in 22.18')
    for i in range(*s19):
        if re.search(r'قبول نهائي|يقبل الرحلة|قبول الرحلة كاملة', d.lines[i]) and 'U49' in d.lines[i]:
            C.err(ck, 'E-TX-OWNERSHIP-AS-ACCEPTANCE', DOC, i + 1, '22.19', 'partial evidence ownership', d.lines[i][:80])
    C.done(ck)


def read_csv(path, C, ck, cols):
    with open(path, encoding='utf-8', newline='') as fh:
        rd = csv.DictReader(fh)
        rows = list(rd)
        hdr = rd.fieldnames or []
    for c in cols:
        if c not in hdr:
            C.err(ck, 'E-REG-COLUMN', os.path.basename(path), 1, c, 'column present', 'missing')
    return rows, hdr


def check_registers(C, root, m, d):
    ck = 'branch_register'
    want = {f'TC-{r}-{b}': r for r in m for b in 'PNF'}
    tpl, _ = read_csv(os.path.join(root, TPL), C, ck, TEMPLATE_COLS)
    work, wh = read_csv(os.path.join(root, WORK), C, ck, WORK_REQ)
    runs, _ = read_csv(os.path.join(root, RUNLOG), C, ck, RUN_REQ)
    if any(e['code'] == 'E-REG-COLUMN' for e in C.errors):
        C.done(ck); return
    for name, rows, f in (('template', tpl, TPL), ('work', work, WORK)):
        ids = [r['branch_id'] for r in rows if r.get('reevaluation') != 'ORPHANED']
        dup = {x for x in ids if ids.count(x) > 1} if len(ids) != len(set(ids)) else set()
        for x in sorted(dup):
            C.err(ck, 'E-REG-DUP', f, 0, x, 'unique', 'duplicate')
        for x in sorted(set(ids) - set(want)):
            C.err(ck, 'E-REG-UNKNOWN', f, 0, x, 'branch of a known ref', 'unknown')
        for x in sorted(set(want) - set(ids)):
            C.err(ck, 'E-REG-MISSING-BRANCH', f, 0, x, 'present', 'absent')
        if len(ids) != N_BRANCH:
            C.err(ck, 'E-REG-COUNT', f, 0, name, N_BRANCH, len(ids))
        for n, r in enumerate(rows, 2):
            b = r['branch_id']
            if b not in want:
                continue
            ref = want[b]
            if r['ref'] != ref:
                C.err(ck, 'E-REG-REF', f, n, b, ref, r['ref'])
            if r['evidence_wp'] != m[ref][0]:
                C.err(ck, 'E-REG-OWNER', f, n, b, m[ref][0], r['evidence_wp'])
            if r['first_evidence_gate'] != m[ref][1]:
                C.err(ck, 'E-REG-GATE', f, n, b, m[ref][1], r['first_evidence_gate'])
    wk = {r['branch_id']: r for r in work}
    for n, r in enumerate(work, 2):
        b = r['branch_id']
        if r['applicability'] not in ('PENDING', 'APPLICABLE', 'NOT_APPLICABLE'):
            C.err(ck, 'E-REG-STATE', WORK, n, b, 'PENDING|APPLICABLE|NOT_APPLICABLE', r['applicability'])
        if r['design_status'] not in ('NOT_DESIGNED', 'DESIGNED'):
            C.err(ck, 'E-REG-STATE', WORK, n, b, 'NOT_DESIGNED|DESIGNED', r['design_status'])
        if r['design_status'] == 'DESIGNED' and any(not r[k].strip() for k in DESIGN_FIELDS):
            C.err(ck, 'E-REG-DESIGN-INCOMPLETE', WORK, n, b, 'all design fields', [k for k in DESIGN_FIELDS if not r[k].strip()])
        if r['design_status'] == 'DESIGNED' and r['applicability'] != 'APPLICABLE':
            C.err(ck, 'E-REG-DESIGN-NOT-APPLICABLE', WORK, n, b, 'APPLICABLE before design', r['applicability'])
        if r['applicability'] == 'NOT_APPLICABLE' and not r['not_applicable_reason'].strip():
            C.err(ck, 'E-REG-NA-REASON', WORK, n, b, 'verifiable reason', 'empty')
        dh = hashlib.sha256('\x1f'.join(r[k] for k in DESIGN_FIELDS).encode()).hexdigest() if r['design_status'] == 'DESIGNED' else ''
        if r['design_hash'] != dh:
            C.err(ck, 'E-REG-DESIGN-HASH', WORK, n, b, dh[:16], r['design_hash'][:16])
    keys = set()
    for n, r in enumerate(runs, 2):
        b = r['branch_id']
        k = tuple(r[c] for c in RUN_REQ[:5])
        if k in keys:
            C.err(ck, 'E-RUN-DUP-KEY', RUNLOG, n, b, 'unique key', k)
        keys.add(k)
        if b not in wk:
            C.err(ck, 'E-RUN-UNKNOWN', RUNLOG, n, b, 'known branch', 'unknown'); continue
        if r['execution_status'] not in ('NOT_RUN', 'RUN', 'SKIPPED', 'ENV_UNAVAILABLE'):
            C.err(ck, 'E-RUN-STATE', RUNLOG, n, b, 'execution enum', r['execution_status'])
        if r['execution_status'] != 'RUN' and (r['test_result'] or r['observed_decision']):
            C.err(ck, 'E-RUN-NOTRUN-RESULT', RUNLOG, n, b, 'empty result when not run', r['test_result'])
        if r['test_result'] in ('PASS', 'FAIL'):
            if not r['evidence_ref'].strip() or not re.fullmatch(r'[0-9a-f]{64}', r['evidence_sha256']):
                C.err(ck, 'E-RUN-NO-EVIDENCE', RUNLOG, n, b, 'evidence_ref and sha256', r['evidence_ref'])
            if not re.fullmatch(r'[0-9a-f]{40}|[0-9a-f]{64}', r['implementation_sha']):
                C.err(ck, 'E-RUN-NO-IMPL-SHA', RUNLOG, n, b, 'commit or artifact sha', r['implementation_sha'])
        if r['execution_status'] == 'RUN':
            w = wk[b]
            if w['design_status'] != 'DESIGNED' or r['design_hash'] != w['design_hash']:
                C.err(ck, 'E-RUN-DESIGN-MISMATCH', RUNLOG, n, b, w['design_hash'][:16] or 'DESIGNED', r['design_hash'][:16])
    # coverage claims in 22.17.1 must equal computed values
    cur = [r for r in work if r.get('reevaluation') != 'ORPHANED']
    runs_cur = {r['branch_id'] for r in runs if r['execution_status'] == 'RUN' and r['rule_version'] == wk.get(r['branch_id'], {}).get('rule_version')}
    pas = {r['branch_id'] for r in runs if r['test_result'] == 'PASS' and r['rule_version'] == wk.get(r['branch_id'], {}).get('rule_version')}
    comp = {'التسمية': len(cur), 'حسم الانطباق': sum(r['applicability'] != 'PENDING' for r in cur),
            'عدم الانطباق': sum(r['applicability'] == 'NOT_APPLICABLE' for r in cur),
            'التصميم': sum(r['design_status'] == 'DESIGNED' for r in cur), 'التشغيل': len(runs_cur), 'النجاح': len(pas)}
    s = need(C, d, '22.17.1', ck)
    for t in (d.tables(*s) if s else []):
        for i in t[2:]:
            c = cells(d.lines[i])
            if len(c) >= 3 and c[0] in comp:
                got = re.match(r'\d+', c[2])
                if not got or int(got.group(0)) != comp[c[0]]:
                    C.err(ck, 'E-COV-MISMATCH', DOC, i + 1, c[0], comp[c[0]], c[2])
    pending = sum(r['applicability'] == 'PENDING' for r in cur)
    for num in ('22.17', '22.17.1'):
        if d.section(num) is None:
            continue
        a, b = d.section(num)
        for i in range(a, b):
            if pending and re.search(r'\d+(?:\.\d+)?\s?%', d.lines[i]) and d.lines[i].startswith('|'):
                C.err(ck, 'E-COV-PERCENT', DOC, i + 1, num, 'no ratio while applicability is pending', d.lines[i][:80])
    C.done(ck)


def check_json(C, d, root, as_of, decisions):
    ck = 'json_contracts'
    import jsonschema
    sch = {}
    for n in ('wp_record', 'local_trace_record', 'decision_record'):
        sch[n] = json.load(open(os.path.join(root, SCHEMAS, n + '.schema.json'), encoding='utf-8'))
        jsonschema.Draft202012Validator.check_schema(sch[n])
    blocks, i = [], 0
    L = d.lines
    while i < len(L):
        if L[i].strip() == '```json':
            j = i + 1
            while L[j].strip() != '```':
                j += 1
            blocks.append((i + 1, '\n'.join(L[i + 1:j])))
            i = j
        i += 1
    recs = []
    for ln, txt in blocks:
        try:
            obj = json.loads(txt)
        except json.JSONDecodeError as e:
            C.err(ck, 'E-JSON-PARSE', DOC, ln, '', 'valid JSON', str(e)); continue
        if isinstance(obj, dict) and 'record_type' in obj:
            recs.append((ln, obj))
    decs = dict(decisions)
    for ln, o in recs:
        if o['record_type'] == 'decision_record':
            decs[o.get('decision_id')] = dict(type=o.get('decision_type'), verdict=o.get('verdict'),
                                              status=o.get('effect_status'), expires=o.get('expires_at'),
                                              revoked=o.get('revoked_by'), line=ln, scope=o.get('scope', {}))
    for ln, o in recs:
        rt = o['record_type']
        if rt not in sch:
            C.err(ck, 'E-JSON-RECORD-TYPE', DOC, ln, rt, sorted(sch), rt); continue
        if isinstance(o.get('phase_acceptance'), bool):
            C.err(ck, 'E-JSON-PHASE-BOOL', DOC, ln, o.get('work_package_id'), 'null or decision ref', o['phase_acceptance'])
        for e in sorted(jsonschema.Draft202012Validator(sch[rt]).iter_errors(o), key=lambda e: list(e.path)):
            C.err(ck, 'E-JSON-SCHEMA', DOC, ln, '/'.join(map(str, e.path)), e.validator, e.message[:120])
        tests = o.get('tests', [o] if rt == 'local_trace_record' else [])
        for t in tests:
            ex, tr = t.get('execution_status'), t.get('test_result')
            if ex != 'RUN' and (tr is not None or t.get('observed_decision') is not None):
                C.err(ck, 'E-SEM-NOTRUN', DOC, ln, t.get('id', t.get('test_id')), 'null result when not run', tr)
            if tr is not None and (ex != 'RUN' or not (t.get('evidence_ref') or t.get('evidence_refs'))):
                C.err(ck, 'E-SEM-RESULT-NO-EVIDENCE', DOC, ln, t.get('id', t.get('test_id')), 'RUN with evidence', f'{ex}/{t.get("evidence_ref")}')
        if rt == 'wp_record' and o.get('status') == 'ACCEPTED' and not o.get('phase_acceptance'):
            C.err(ck, 'E-SEM-ACCEPT-NO-DECISION', DOC, ln, o.get('work_package_id'), 'phase_acceptance decision', None)
        for fld, typ in (('phase_acceptance', 'phase_acceptance'), ('release_authorization', 'release_authorization'),
                         ('deployment_authorization', 'deployment_authorization')):
            ref = o.get(fld)
            if not isinstance(ref, str):
                continue
            dd = decs.get(ref)
            if dd is None:
                C.err(ck, 'E-SEM-AUTH-UNKNOWN', DOC, ln, ref, 'existing decision', 'unknown'); continue
            if dd['type'] != typ:
                C.err(ck, 'E-SEM-AUTH-WRONG-TYPE', DOC, ln, ref, typ, dd['type']); continue
            if not effective(dd, as_of):
                C.err(ck, 'E-SEM-AUTH-NOT-EFFECTIVE', DOC, ln, ref, 'APPROVED and EFFECTIVE', f'{dd["verdict"]}/{dd["status"]}')
        if rt == 'decision_record' and o.get('effect_status') == 'EFFECTIVE' and o.get('expires_at') and o['expires_at'][:10] < as_of:
            C.err(ck, 'E-DEC-EXPIRED-EFFECTIVE', DOC, ln, o.get('decision_id'), f'expired before {as_of}', o['expires_at'])
        if rt == 'decision_record' and o.get('effect_status') == 'EFFECTIVE' and o.get('revoked_by'):
            C.err(ck, 'E-DEC-REVOKED-EFFECTIVE', DOC, ln, o.get('decision_id'), 'REVOKED', 'EFFECTIVE with revoked_by')
    C.done(ck)
    return recs, decs


def effective(dd, as_of):
    return (dd['verdict'] == 'APPROVED' and dd['status'] == 'EFFECTIVE' and not dd.get('revoked')
            and not (dd.get('expires') and dd['expires'][:10] < as_of))


def parse_decisions(C, d):
    ck = 'decisions'
    s = need(C, d, '0.7.2', ck)
    out = {}
    for t in (d.tables(*s) if s else []):
        hdr = cells(d.lines[t[0]])
        if hdr[:2] != ['decision_id', 'decision_type']:
            continue
        for i in t[2:]:
            c = cells(d.lines[i])
            if len(c) < 7:
                continue
            did = c[0].strip('`')
            types = re.findall(r'`([a-z_0-9]+)`', c[1])
            verdict, status = c[2].strip('`'), c[3].strip('`')
            appr, rev = c[4].strip('`'), c[5].strip('`')
            for ty in types:
                if ty not in DEC_TYPES:
                    C.err(ck, 'E-DEC-ENUM', DOC, i + 1, did, 'known decision type', ty)
            if did == '—':
                if verdict != 'لا سجل':
                    C.err(ck, 'E-DEC-NO-ID', DOC, i + 1, types, 'decision_id for a recorded verdict', verdict)
                continue
            if not re.fullmatch(r'DEC-\d{4}-\d{3}', did):
                C.err(ck, 'E-DEC-ENUM', DOC, i + 1, did, 'DEC-YYYY-nnn', did)
            if verdict not in ('APPROVED', 'REJECTED', 'DEFERRED') or status not in ('EFFECTIVE', 'PENDING_CONDITIONS', 'EXPIRED', 'REVOKED', 'SUPERSEDED'):
                C.err(ck, 'E-DEC-ENUM', DOC, i + 1, did, 'verdict and effect status', f'{verdict}/{status}')
            ty = types[0] if types else ''
            if ty in ('document_adoption', 'phase_acceptance') and verdict == 'APPROVED' and (rev in ('', '—') or rev == appr):
                C.err(ck, 'E-DEC-NO-REVIEWER', DOC, i + 1, did, 'independent reviewer', rev or '—')
            out[did] = dict(type=ty, verdict=verdict, status=status, expires=None, revoked=None, line=i + 1, scope={'text': c[6]})
    C.done(ck)
    return out


def check_governance(C, d, m, decs, recs, as_of):
    ck = 'governance'
    for did, dd in decs.items():
        if dd['type'] == 'u49_decision' and dd['verdict'] == 'REJECTED' and dd['status'] == 'EFFECTIVE':
            for r, (w, g, ln) in m.items():
                if w.startswith('U49'):
                    C.err(ck, 'E-DEC-U49-REJECTED-OWNER', DOC, ln, r, 'owner reassigned after U49 rejection', w)
        if dd['type'] == 'research_promotion' and dd['verdict'] != 'APPROVED' and 'U46' in json.dumps(dd['scope'], ensure_ascii=False):
            for ln, o in recs:
                if o.get('work_package_id') in ('U36', 'U37', 'U38') and o.get('status') == 'ACCEPTED':
                    C.err(ck, 'E-DEC-RESEARCH-DEPENDENT', DOC, ln, o['work_package_id'], 'not accepted before U46 RFC', 'ACCEPTED')
        if dd['type'] == 'exception_grant' and dd['status'] == 'EFFECTIVE' and dd.get('expires') and dd['expires'][:10] < as_of:
            C.err(ck, 'E-DEC-EXPIRED-EFFECTIVE', DOC, dd['line'], did, f'expired before {as_of}', dd['expires'])
    C.done(ck)


def check_inv(C, d, root):
    ck = 'invoice_demo'
    L = d.lines
    starts = [i for i, l in enumerate(L) if l.strip() == '````html']
    if len(starts) != 1:
        C.err(ck, 'E-INV-FENCE', DOC, 0, 'INV', 'one ````html fence', len(starts)); C.done(ck); return
    a = starts[0]
    b = next((j for j in range(a + 1, len(L)) if L[j] == '````'), None)
    if b is None:
        C.err(ck, 'E-INV-FENCE', DOC, a + 1, 'INV', 'closing fence', 'absent'); C.done(ck); return
    payload = '\n'.join(L[a + 1:b])
    if sha(payload.encode()) != INV_SHA:
        C.err(ck, 'E-INV-PAYLOAD', DOC, a + 1, 'INV', INV_SHA, sha(payload.encode()))
    if shutil.which('pandoc') is None:
        C.checks['invoice_render'] = dict(status='UNDECIDED', errors=0, note='pandoc missing')
    else:
        lo = max([h for h, _, _ in d.heads if h < a] or [0])
        snippet = '\n'.join(L[lo:b + 1]) + '\n'
        r = subprocess.run(['pandoc', '-f', 'gfm', '-t', 'html'], input=snippet, capture_output=True, text=True, encoding='utf-8', timeout=60)
        if r.returncode != 0:
            C.checks['invoice_render'] = dict(status='UNDECIDED', errors=0, note='pandoc failed')
        else:
            for tag in ('<script', '<style', '<button', '<input', '<form', '<iframe'):
                if tag in r.stdout:
                    C.err(ck, 'E-INV-EXEC', DOC, a + 1, 'INV', 'escaped payload', tag)
            C.checks['invoice_render'] = dict(status='PASS' if not any(e['code'] == 'E-INV-EXEC' for e in C.errors) else 'FAIL', errors=0)
    C.done(ck)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('root'); ap.add_argument('--mode', choices=['strict', 'report'], required=True)
    ap.add_argument('--report', required=True); ap.add_argument('--repo'); ap.add_argument('--as-of', default='2026-12-25')
    a = ap.parse_args()
    fault = os.environ.get('VCGF_VALIDATOR_FAULT')     # documented test hook for N12
    if fault == 'crash':
        raise RuntimeError('injected validator crash (N12)')
    if fault == 'hang':
        time.sleep(3600)
    t0 = time.time()
    root = os.path.abspath(a.root)
    C = Ctx(root, DOC)
    need = [DOC, WORK, TPL, RUNLOG, BASELINE] + [f'{SCHEMAS}/{n}.schema.json' for n in ('wp_record', 'local_trace_record', 'decision_record')]
    missing = [p for p in need if not os.path.isfile(os.path.join(root, p))]
    inputs = {p: sha(open(os.path.join(root, p), 'rb').read()) for p in need if p not in missing}
    if missing:
        for p in missing:
            C.err('inputs', 'E-INPUT-MISSING', p, 0, p, 'file present', 'missing')
        return finish(C, a, inputs, 12, t0)
    braw = open(os.path.join(root, BASELINE), 'rb').read().decode('utf-8').split('\n')
    if braw[0] == '<!--' and len(braw) > 11 and braw[9] == '-->' and braw[10] == '':
        braw = braw[11:]
    btxt = '\n'.join(braw)
    if sha(btxt.encode()) != BASE_SHA:
        C.err('inputs', 'E-PRES-BASELINE', BASELINE, 0, '4.0.1', BASE_SHA, sha(btxt.encode()))
        return finish(C, a, inputs, 10, t0)
    base = btxt.split('\n')[:-1]
    raw = open(os.path.join(root, DOC), 'rb').read().decode('utf-8')
    d = Doc(raw.split('\n')[:-1] if raw.endswith('\n') else raw.split('\n'))
    check_preservation(C, d, base, root)
    check_structure(C, d, base, a.repo, root)
    m = parse_matrix(C, d)
    wps = parse_plan(C, d)
    check_gates(C, d)
    rows = check_rindex(C, d, m, wps)
    check_batches(C, d, m)
    check_tx(C, d, m, rows)
    check_registers(C, root, m, d)
    decisions = parse_decisions(C, d)
    recs, decs = check_json(C, d, root, a.as_of, decisions)
    check_governance(C, d, m, decs, recs, a.as_of)
    check_inv(C, d, root)
    C.checks['counts'] = dict(status='INFO', refs=len(m), packages=len([w for w in wps if w not in RESEARCH]),
                              research=len([w for w in wps if w in RESEARCH]), doc_lines=len(d.lines))
    undecided = [k for k, v in C.checks.items() if v['status'] in ('UNDECIDED', 'SKIPPED')]
    code = 10 if C.errors else (11 if undecided else 0)
    if a.mode == 'report' and code in (10, 11):
        code = 0
    return finish(C, a, inputs, code, t0)


def finish(C, a, inputs, code, t0):
    verdict = {0: 'PASS', 10: 'REJECTED', 11: 'BLOCKED_UNDECIDED', 12: 'BLOCKED_MISSING_INPUT'}.get(code, 'TOOL_FAILURE')
    if a.mode == 'report' and code == 0:
        verdict = 'REPORT_ONLY' if (C.errors or any(v['status'] == 'UNDECIDED' for v in C.checks.values())) else 'PASS'
    rep = {'$comment': 'SPDX-FileCopyrightText: 2026 Eng. Hamada Sami; SPDX-License-Identifier: Apache-2.0', 'tool': VERSION, 'mode': a.mode, 'as_of': a.as_of,
           'inputs': inputs, 'checks': C.checks, 'error_count': len(C.errors),
           'error_codes': sorted({e['code'] for e in C.errors}), 'errors': C.errors,
           'verdict': verdict, 'exit_code': code, 'seconds': round(time.time() - t0, 2)}
    try:
        with open(a.report, 'w', encoding='utf-8', newline='\n') as fh:
            json.dump(rep, fh, ensure_ascii=False, indent=1)
    except OSError as e:
        print(f'cannot write report: {e}', file=sys.stderr)
        return 13
    print(f'{verdict}: {len(C.errors)} errors; codes={rep["error_codes"]}; checks={ {k: v["status"] for k, v in C.checks.items()} }')
    return code


if __name__ == '__main__':
    sys.exit(main())
