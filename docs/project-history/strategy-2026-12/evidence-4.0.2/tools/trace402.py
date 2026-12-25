# VCGF — Vibe Coding Governance Framework
# SPDX-FileCopyrightText: 2026 Eng. Hamada Sami
# SPDX-License-Identifier: Apache-2.0
# Founder & Maintainer: Eng. Hamada Sami
"""Bidirectional source traceability for Revision 4.0.2, and two separate proofs:
in-body completeness (4.0.1 rebuilt from the 4.0.2 body alone) and byte-level
restorability (4.0.1 bytes from the archive).

usage: trace402.py ROOT LINEMAP_JSON PROVENANCE_401_CSV OUT_CSV OUT_JSON
"""
import collections, csv, difflib, hashlib, json, os, re, sys

DOC = 'docs/strategy/vcgf-unified-master-blueprint.ar.md'
ARCH = 'docs/project-history/strategy-2026-12/r401/revision-4.0.1.ar.md.txt'
ZIP = 'docs/project-history/strategy-2026-12/r401/VCGF-docs-strategy-2026-12-r4.zip'
BASE_SHA = 'f0d0b5469b6beb8a2c04a612650684658994068ae62ffd3e3167b9e5b71e96e6'
ZIP_SHA = '5061505b8e0f590f7b5f57282ebe2a56113e64a96e870ace435435aba77c440b'
CRIT = re.compile(r'(?<![A-Za-z0-9_-])(?:Q\d{3}|(?:[ATX]|(?:PS|AUD|BIN|API|IMP|NUM|OTP|INV)-)\d{2}|U\d{2}(?:-core|-full)?|W00|GATE-\d\+?)(?![A-Za-z0-9_-])'
                  r'|\b(?:لا|ليس|ليست|لن|لم|غير|دون|بلا|بدون|ولا|ولم|ولن|وليس|NOT|not)\b|(?<![A-Za-z0-9_])[A-Z][A-Z_]{3,}(?![A-Za-z0-9_])|\d+(?:[.,]\d+)*')


def h(s):
    return hashlib.sha256(s.encode('utf-8')).hexdigest()


def crit(s):
    """Counted, non-overlapping tokens; same rule as r402.py and independent/CONTRACT.md."""
    return collections.Counter(CRIT.findall(s))


def cells(row):
    t = re.sub(r'`[^`]*`', lambda m: m.group(0).replace('|', '¦'), row.strip()).replace('\\|', '¦')
    p = t.split('|')
    return [x.strip() for x in p[1:-1]] if len(p) > 2 else [t]


def main(root, linemap, prov, out_csv, out_json):
    new = open(f'{root}/{DOC}', encoding='utf-8').read().split('\n')[:-1]
    arch = open(f'{root}/{ARCH}', 'rb').read().split(b'\n')
    base_bytes = b'\n'.join(arch[11:])
    base = base_bytes.decode('utf-8').split('\n')[:-1]
    lm = json.load(open(linemap, encoding='utf-8'))['map']
    pv = {int(r['r4_line']): r['provenance'] for r in csv.DictReader(open(prov, encoding='utf-8'))}
    # history entries in the 4.0.2 body (24.10)
    hist = {}
    for i, l in enumerate(new):
        m = re.match(r'^\*\*(K\d\d) · ([^·]+) · 4\.0\.1 السطر (\d+) \(`([0-9a-f]{16})`\) ← 4\.0\.2 السطر (\d+)\.\*\* (.*)$', l)
        if m and new[i + 2] == '`````text' and new[i + 4] == '`````':
            drops = re.findall(r'`([^`]+)`', m.group(6).split('الرموز المسقطة عمدًا:', 1)[1]) if 'الرموز المسقطة عمدًا:' in m.group(6) else []
            hist[int(m.group(3))] = dict(k=m.group(1), f=m.group(2).strip(), dest=int(m.group(5)), old=new[i + 3],
                                         why=m.group(6).split(' الرموز المسقطة')[0], drops=drops, hl=i + 4)
    fwd = {}
    for nl, kind, bl, xid in lm:
        if kind in ('IDENTICAL', 'EDITED_IN_PLACE'):
            fwd[bl] = (nl, kind, xid)
    repl = collections.defaultdict(list)          # only the lines that replace a corrected line, never its neighbours
    for nl, kind, bl, xid in lm:
        if kind in ('EDITED_IN_PLACE', 'EDITED_CONTINUATION'):
            repl[bl].append(new[nl - 1])
    rows = []
    restored = []
    for bl, text in enumerate(base, 1):
        nl, kind, xid = fwd[bl]
        e = hist.get(bl)
        if kind == 'IDENTICAL':
            assert new[nl - 1] == text, bl
            restored.append(new[nl - 1])
            tok = ''
            reason = ''
        else:
            assert e and e['k'] == xid and e['old'] == text, bl
            restored.append(e['old'])
            miss = sorted(crit(text) - crit(' '.join(repl[bl])))
            tok = 'kept' if not miss else ('declared-drop:' + ' '.join(miss) if set(miss) <= set(e['drops']) else 'UNDECLARED:' + ' '.join(miss))
            reason = e['why']
        rows.append(dict(direction='FWD', granularity='line', r401_line=bl, r401_sha256=h(text), r402_line=nl,
                         r402_sha256=h(new[nl - 1]), transformation=kind, correction_id=xid,
                         finding_id=e['f'] if e else '', reason=reason, origin=pv.get(bl, ''),
                         history_line=e['hl'] if e else '', critical_tokens=' '.join(sorted(crit(text)))[:300],
                         tokens_status=tok))
        if e and text.startswith('|'):
            oc, nc = cells(text), cells(new[nl - 1])
            for ci, c in enumerate(oc):
                st = 'same' if ci < len(nc) and nc[ci] == c else 'changed'
                rows.append(dict(direction='FWD', granularity='cell', r401_line=bl, r401_sha256=h(c), r402_line=nl,
                                 r402_sha256=h(nc[ci]) if ci < len(nc) else '', transformation=f'CELL_{st.upper()}:{ci + 1}',
                                 correction_id=xid, finding_id=e['f'], reason=reason, origin=pv.get(bl, ''),
                                 history_line=e['hl'], critical_tokens=' '.join(sorted(crit(c)))[:300], tokens_status=''))
    for nl, kind, bl, xid in lm:
        rows.append(dict(direction='REV', granularity='line', r401_line=bl if kind in ('IDENTICAL', 'EDITED_IN_PLACE', 'EDITED_CONTINUATION') else '',
                         r401_sha256='', r402_line=nl, r402_sha256=h(new[nl - 1]), transformation=kind,
                         correction_id=xid, finding_id='', reason='', origin='4.0.1' if kind == 'IDENTICAL' else '4.0.2',
                         history_line='', critical_tokens='', tokens_status=''))
    rtxt = '\n'.join(restored) + '\n'
    sm = difflib.SequenceMatcher(None, base, new, autojunk=False)
    diff_changed = sorted({bl for op, a1, a2, _, _ in sm.get_opcodes() if op != 'equal' for bl in range(a1 + 1, a2 + 1)})
    zip_sha = hashlib.sha256(open(f'{root}/{ZIP}', 'rb').read()).hexdigest() if os.path.isfile(f'{root}/{ZIP}') else None
    proof = {
        '$comment': 'SPDX-FileCopyrightText: 2026 Eng. Hamada Sami; SPDX-License-Identifier: Apache-2.0',
        'in_body_completeness': {'method': '4.0.1 rebuilt from the 4.0.2 body: identical lines by the line map, edited lines from the 24.10 history fences',
                                 'restored_sha256': h(rtxt), 'expected_sha256': BASE_SHA, 'ok': h(rtxt) == BASE_SHA},
        'byte_restorability': {'archive_body_sha256': hashlib.sha256(base_bytes).hexdigest(),
                               'zip_sha256': zip_sha,        # None inside the repository, which does not accept ZIP files (ARCHIVES-OUTSIDE-REPO.md)
                               'ok': hashlib.sha256(base_bytes).hexdigest() == BASE_SHA and
                               zip_sha in (None, ZIP_SHA)},
        'cross_check': {'edited_lines_by_line_map': sorted(hist), 'changed_lines_by_independent_diff': diff_changed,
                        'ok': sorted(hist) == diff_changed},
        'undeclared_token_losses': [r for r in rows if r['tokens_status'].startswith('UNDECLARED')],
        'counts': {'r401_lines': len(base), 'r402_lines': len(new), 'identical': sum(1 for r in rows if r['direction'] == 'FWD' and r['transformation'] == 'IDENTICAL'),
                   'edited': len(hist), 'rows': len(rows)}}
    with open(out_csv, 'w', encoding='utf-8', newline='') as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader(); w.writerows(rows)
    json.dump(proof, open(out_json, 'w', encoding='utf-8', newline='\n'), ensure_ascii=False, indent=1)
    print(json.dumps({k: v.get('ok') if isinstance(v, dict) else len(v) if isinstance(v, list) else v for k, v in proof.items() if k != '$comment'}, ensure_ascii=False))
    return 0 if all(proof[k]['ok'] for k in ('in_body_completeness', 'byte_restorability', 'cross_check')) and not proof['undeclared_token_losses'] else 1


if __name__ == '__main__':
    sys.exit(main(*sys.argv[1:6]))
