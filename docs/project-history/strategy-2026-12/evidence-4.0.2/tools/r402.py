# VCGF — Vibe Coding Governance Framework
# SPDX-FileCopyrightText: 2026 Eng. Hamada Sami
# SPDX-License-Identifier: Apache-2.0
# Founder & Maintainer: Eng. Hamada Sami
"""Revision 4.0.2 generator stage.

Input : the 4.0.1 document produced by the 4.0.1 generator (pinned sha256).
Output: the 4.0.2 document, an edit log and a line map. Every change is a
declared edit (r402_text.EDITS) or insert (r402_blocks.INSERTS); the previous
text of each edited line is written verbatim into section 24.10.
Usage: r402.py BASE_MD OUT_DIR
"""
import collections, hashlib, json, os, re, sys, unicodedata
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import r402_text as T, r402_blocks as B

REV = '4.0.2'
HIST_AFTER = 8256          # blank line before «## ملحق: مسرد المصطلحات»
FENCE = '`````'


def sha(s):
    return hashlib.sha256(s.encode('utf-8')).hexdigest()


def slug(text):
    t = re.sub(r'^#+\s*', '', text).strip().lower()
    out = []
    for ch in t:
        c = unicodedata.category(ch)
        if ch in '-_' or ch == ' ' or c[0] in 'LMN':
            out.append(ch)
    return ''.join(out).replace(' ', '-')


def build(base_path, out_dir):
    raw = open(base_path, 'rb').read()
    if hashlib.sha256(raw).hexdigest() != B.R401_SHA:
        sys.exit(f'base sha mismatch: {base_path}')
    base = raw.decode('utf-8').split('\n')
    assert base[-1] == ''
    base = base[:-1]
    edits = {e['line']: e for e in T.EDITS}
    assert len(edits) == len(T.EDITS), 'two edits on one line'
    ins = {}
    for a in B.INSERTS:
        ins.setdefault(a['after'], []).append(a)
    out, src, log = [], [], []          # src[i] = (kind, base_line, id)
    for n, line in enumerate(base, 1):
        e = edits.get(n)
        if e is None:
            out.append(line); src.append(('IDENTICAL', n, ''))
        else:
            if e['kind'] == 'sub':
                assert line.count(e['old']) == 1, (e['id'], n)
                new = [line.replace(e['old'], e['new'])]
            else:
                new = list(e['new'])
            if line.startswith('#'):
                assert new[0].startswith('#') and slug(new[0]) != slug(line)
                out += [f'<a id="{slug(line)}"></a>', '']
                src += [('ADDED_COMPAT_ANCHOR', n, e['id'])] * 2
            first = len(out) + 1
            for j, nl in enumerate(new):
                out.append(nl); src.append(('EDITED_IN_PLACE' if j == 0 else 'EDITED_CONTINUATION', n, e['id']))
            dropped = set(crit(line) - crit(' '.join(new)))
            assert dropped <= set(e.get('drops', [])), (e['id'], dropped)
            assert set(e.get('drops', [])) <= dropped, (e['id'], 'declared but not dropped')
            log.append(dict(id=e['id'], finding=e['f'], drops=sorted(dropped), base_line=n, base_sha256=sha(line), old=line,
                            new_first_line=first, new_lines=len(new), new=new, why=e['why'], kind=e['kind']))
        for a in ins.get(n, []):
            if a['must'] == '':
                assert line == '', (a['id'], n, line[:40])
            else:
                assert a['must'] in line, (a['id'], n)
            for nl in a['lines']:
                out.append(nl); src.append(('ADDED', n, a['id']))
        if n == HIST_AFTER:
            assert line == '' and base[n] == '## ملحق: مسرد المصطلحات'
            tail = history_block(log) + B.S2411 + B.S2412
            for nl in tail:
                out.append(nl); src.append(('ADDED', n, 'A15' if nl in B.S2411 else 'A16' if nl in B.S2412 else 'A17'))
    assert sorted(e['id'] for e in log) == sorted(e['id'] for e in T.EDITS)
    edited = len(log)
    fill = {'@@COMPAT@@': str(sum(1 for k in src if k[0] == 'ADDED_COMPAT_ANCHOR')), '@@IDENT@@': str(len(base) - edited), '@@EDITED@@': str(edited), '@@TOTAL@@': str(len(out)),
            '@@ADDED@@': str(len(out) - len(base) - sum(e['new_lines'] - 1 for e in log)
                             - sum(1 for k in src if k[0] == 'ADDED_COMPAT_ANCHOR'))}
    out = [_fill(x, fill) for x in out]
    os.makedirs(out_dir, exist_ok=True)
    txt = '\n'.join(out) + '\n'
    with open(os.path.join(out_dir, 'vcgf-unified-master-blueprint.ar.md'), 'w', encoding='utf-8', newline='\n') as fh:
        fh.write(txt)
    json.dump({'$comment': 'SPDX-FileCopyrightText: 2026 Eng. Hamada Sami; SPDX-License-Identifier: Apache-2.0', 'base_sha256': B.R401_SHA, 'edits': log},
              open(os.path.join(out_dir, 'r402-edits.json'), 'w', encoding='utf-8', newline='\n'), ensure_ascii=False, indent=1)
    json.dump({'$comment': 'SPDX-FileCopyrightText: 2026 Eng. Hamada Sami; SPDX-License-Identifier: Apache-2.0',
               'map': [[i + 1, k, b, x] for i, (k, b, x) in enumerate(src)]},
              open(os.path.join(out_dir, 'r402-linemap.json'), 'w', encoding='utf-8', newline='\n'), ensure_ascii=False)
    print('r402:', len(base), '->', len(out), 'lines;', edited, 'edits;', len(txt.encode()), 'bytes', sha(txt))


CRIT = re.compile(r'(?<![A-Za-z0-9_-])(?:Q\d{3}|(?:[ATX]|(?:PS|AUD|BIN|API|IMP|NUM|OTP|INV)-)\d{2}|U\d{2}(?:-core|-full)?|W00|GATE-\d\+?)(?![A-Za-z0-9_-])'
                  r'|\b(?:لا|ليس|ليست|لن|لم|غير|دون|بلا|بدون|ولا|ولم|ولن|وليس|NOT|not)\b|(?<![A-Za-z0-9_])[A-Z][A-Z_]{3,}(?![A-Za-z0-9_])|\d+(?:[.,]\d+)*')


def crit(s):
    """Critical tokens whose loss must be declared: IDs, negations, enum values, numbers.

    Counted, not a set: dropping one of two negations in a line is a loss too (H09). Tokens do not
    overlap, so Q016 is one token and not also the number 016 (same rule as independent/CONTRACT.md).
    """
    return collections.Counter(CRIT.findall(s))


def _fill(s, fill):
    for k, v in fill.items():
        s = s.replace(k, v)
    return s


def history_block(log):
    L = ['### 24.10 سجل النصوص السابقة في Revision 4.0.2', '', B.mark('A17', 'سجل تاريخي'), '',
         'لكل موضع عُدّل في 4.0.2 مدخل هنا: معرّف التصحيح، والملاحظة التي يعالجها، ورقم السطر في 4.0.1 وبصمته، وموضع النص النافذ في 4.0.2، والسبب، ثم النص السابق حرفيًا داخل سياج `text`. النص داخل السياج تاريخي ولا يسري (0.6، القاعدة 10).', '']
    for e in log:
        assert FENCE not in e['old']
        dr = (' الرموز المسقطة عمدًا: ' + '، '.join(f'`{x}`' for x in e['drops']) + '.') if e['drops'] else ''
        L.append(f'**{e["id"]} · {e["finding"]} · 4.0.1 السطر {e["base_line"]} (`{e["base_sha256"][:16]}`) ← 4.0.2 السطر @@L{e["id"]}@@.** {e["why"]}{dr}')
        L += ['', FENCE + 'text', e['old'], FENCE, '']
    return L


def finalize_line_refs(out_dir):
    """Replace @@Lid@@ with the actual 4.0.2 line of each edit (known after assembly)."""
    p = os.path.join(out_dir, 'vcgf-unified-master-blueprint.ar.md')
    txt = open(p, encoding='utf-8').read()
    log = json.load(open(os.path.join(out_dir, 'r402-edits.json'), encoding='utf-8'))['edits']
    for e in log:
        txt = txt.replace(f'@@L{e["id"]}@@', str(e['new_first_line']))
    assert '@@' not in txt
    open(p, 'w', encoding='utf-8', newline='\n').write(txt)
    print('final sha256', sha(txt))


if __name__ == '__main__':
    build(sys.argv[1], sys.argv[2])
    finalize_line_refs(sys.argv[2])
