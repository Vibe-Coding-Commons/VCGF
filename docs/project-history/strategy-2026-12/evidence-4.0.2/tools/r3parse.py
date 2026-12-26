# Parse R3 operative text into typed lines. Read-only helper for the R4 builder.
import re, os, json
WORK = os.environ.get('R4_WORKDIR', '/home/claude/r4')
R3 = WORK + '/in/r3.md'
SPDX = 'SPDX-FileCopyrightText: 2026 Eng. Hamada Sami; SPDX-License-Identifier: Apache-2.0; VCGF Revision 4.0.1 evidence'

def dumpj(obj, path):
    json.dump({'$comment': SPDX, 'data': obj}, open(path, 'w', encoding='utf-8', newline='\n'), ensure_ascii=False, indent=0)

def loadj(path):
    o = json.load(open(path, encoding='utf-8'))
    return o['data'] if isinstance(o, dict) and 'data' in o and '$comment' in o else o

def matrix_rows():
    """Parse the 322 local-reference rows of Revision 3.0 (section 22.2) into {ref: [{line, wps, gates}]}."""
    L = open(R3, encoding='utf-8').read().split('\n')[:OPER_END]
    rows = {}
    for i, line in enumerate(L[5775:6850], start=5776):
        if not line.startswith('|'): continue
        m = re.search(r'`TC-(Q\d{3}|A\d{2}|PS-\d{2}|AUD-\d{2}|BIN-\d{2}|API-\d{2}|IMP-\d{2}|NUM-\d{2})`', line)
        if not m: continue
        rows.setdefault(m.group(1), []).append(dict(line=i, wps=re.findall(r'\[`([UW]\d{2}(?:-core|-full)?)`\]', line), gates=re.findall(r'GATE-\d\+?', line)))
    return rows
OPER_END = 7892

def load():
    L = open(R3, encoding='utf-8').read().split('\n')[:OPER_END]
    kinds, src = [], []
    state = None; ops = False; ops_rng = None
    for l in L:
        m = re.match(r'<!-- VCGF-SOURCE (\S+) (\d+) (\d+) (\S+) -->', l)
        if m:
            state = (m.group(1), int(m.group(2)), int(m.group(3)), m.group(4)); kinds.append('MARK'); src.append(None); continue
        if l.startswith('<!-- VCGF-END'):
            state = None; kinds.append('MARK'); src.append(None); continue
        if l.startswith('<!-- OPS-SOURCE-END'):
            ops = False; kinds.append('MARK'); src.append(None); continue
        m = re.match(r'<!-- OPS-SOURCE (\d+) (\d+) -->', l)
        if m:
            ops = True; ops_rng = (int(m.group(1)), int(m.group(2))); kinds.append('MARK'); src.append(None); continue
        if l.startswith('<!-- OPS-INSERT') or l.startswith('<!-- OPS-END'):
            kinds.append('MARK'); src.append(None); continue
        if state:
            s, a, b, mode = state
            if mode in ('raw', 'html'):
                kinds.append('R2' if s == 'R2' else s); src.append(state); continue
            kinds.append('R2APP'); src.append(state); continue
        if ops:
            kinds.append('OPS'); src.append(ops_rng); continue
        kinds.append('NOVEL'); src.append(None)
    # section of each line
    sec = []; cur = 'H'
    for l in L:
        m = re.match(r'<a id="r3-s(\d+)"></a>', l)
        if m: cur = int(m.group(1))
        sec.append(cur)
    return L, kinds, src, sec
