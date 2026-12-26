# VCGF — Vibe Coding Governance Framework
# SPDX-FileCopyrightText: 2026 Eng. Hamada Sami
# SPDX-License-Identifier: Apache-2.0
# Founder & Maintainer: Eng. Hamada Sami
"""Repository-rule checks on the delivery tree, re-implemented from the rules
observed in the VCGF repository (not by running its scripts): attribution in
text files, LF line endings, (.md .yaml .yml .json .py .cff .mdc .txt), JSON top-level $comment,
forbidden placeholder markers outside docs/project-history, relative links.

usage: lint402.py ROOT REPO OUT_JSON
"""
import json, os, re, sys, urllib.parse

EXT = ('.md', '.yaml', '.yml', '.json', '.py', '.cff', '.mdc', '.txt')
SPDX = ['SPDX-FileCopyrightText: 2026 Eng. Hamada Sami', 'SPDX-License-Identifier: Apache-2.0']
FORBID = [r'\bTO' + r'DO\b', r'\bFIX' + r'ME\b', r'\bT' + r'BD\b', 'Lo' + 'rem ipsum', 'Com' + 'ing soon']


def main(root, repo, out):
    errs, n = [], 0
    for dp, _, fs in os.walk(root):
        for f in sorted(fs):
            p = os.path.join(dp, f)
            rel = os.path.relpath(p, root).replace(os.sep, '/')
            if not f.endswith(('.csv', '.zip')):          # Git stores text with LF: CRLF here would change bytes on commit
                with open(p, 'rb') as fh:
                    if b'\r\n' in fh.read():
                        errs.append(f'{rel}: CRLF line endings')
            if not f.endswith(EXT) or f == 'SHA256SUMS.txt':
                continue
            n += 1
            t = open(p, encoding='utf-8').read()
            for s in SPDX:
                if s not in t:
                    errs.append(f'{rel}: missing {s}')
            if f.endswith('.json'):
                o = json.loads(t)
                if not isinstance(o, dict) or 'SPDX' not in str(o.get('$comment', '')):
                    errs.append(f'{rel}: JSON without top-level $comment SPDX')
            if not rel.startswith('docs/project-history/'):
                for pat in FORBID:
                    for m in re.finditer(pat, t, re.I):
                        errs.append(f'{rel}:{t[:m.start()].count(chr(10)) + 1}: forbidden marker')
            if f.endswith('.md'):
                body = re.sub(r'```.*?```', '', t, flags=re.S)
                for tgt in re.findall(r'\[[^\]]+\]\(([^)\s]+)\)', re.sub(r'`[^`]*`', '', body)):
                    if tgt.startswith(('#', 'http://', 'https://', 'mailto:')):
                        continue
                    raw = urllib.parse.unquote(tgt.split('#', 1)[0])
                    if not raw:
                        continue
                    loc = os.path.normpath(os.path.join(dp, raw))
                    sub = os.path.relpath(loc, root)
                    if sub.startswith('..'):
                        errs.append(f'{rel}: link escapes root: {tgt}')
                    elif not (os.path.exists(loc) or os.path.exists(os.path.join(repo, sub))):
                        errs.append(f'{rel}: broken link {tgt}')
    json.dump({'$comment': 'SPDX-FileCopyrightText: 2026 Eng. Hamada Sami; SPDX-License-Identifier: Apache-2.0',
               'files_checked': n, 'errors': errs, 'ok': not errs}, open(out, 'w', encoding='utf-8', newline='\n'), ensure_ascii=False, indent=1)
    print(f'{n} files; {len(errs)} errors'); print('\n'.join(errs[:20]))
    return 0 if not errs else 1


if __name__ == '__main__':
    sys.exit(main(*sys.argv[1:4]))
