# VCGF — Vibe Coding Governance Framework
# SPDX-FileCopyrightText: 2026 Eng. Hamada Sami
# SPDX-License-Identifier: Apache-2.0
# Founder & Maintainer: Eng. Hamada Sami
"""Assemble the 4.0.2 delivery tree (repository layout).

usage: assemble402.py BUILD_WORK PKG401_DIR ARCHIVE_INPUTS_DIR TOOLS_DIR OUT_ROOT
ARCHIVE_INPUTS_DIR holds: VCGF-docs-strategy-2026-12-r4.zip, VCGF_401_AR.zip,
review-notes.md, brief-4.0.2.txt (original bytes; checked by sha below).
"""
import hashlib, os, shutil, sys

H = 'docs/project-history/strategy-2026-12'
PINNED = {'VCGF-docs-strategy-2026-12-r4.zip': '5061505b8e0f590f7b5f57282ebe2a56113e64a96e870ace435435aba77c440b',
          'VCGF_401_AR.zip': 'e9c2be36d5a87c525e9271161e528df6dfe9d74f1e231dc6d37f5c6c9ce9d237'}
HDR = ['<!--', 'VCGF — Vibe Coding Governance Framework', 'SPDX-FileCopyrightText: 2026 Eng. Hamada Sami',
       'SPDX-License-Identifier: Apache-2.0', 'Founder & Maintainer: Eng. Hamada Sami', 'Email: i@hamada.io',
       'GitHub: https://github.com/Vibe-Coding-Commons']


def sha(p):
    return hashlib.sha256(open(p, 'rb').read()).hexdigest()


def archive_text(src, dst, label):
    b = open(src, 'rb').read()
    head = HDR + [f'{label} (raw text, not rendered): original bytes start on line 12 of this file and are unchanged.',
                  f'Verify: tail -n +12 <this file> | sha256sum  ->  {hashlib.sha256(b).hexdigest()}', '-->', '']
    open(dst, 'wb').write(('\n'.join(head) + '\n').encode() + b)


def main(work, pkg, arch, tools, out):
    if os.path.exists(out):
        sys.exit('out exists')
    for root, _, files in os.walk(pkg):
        for f in files:
            rel = os.path.relpath(os.path.join(root, f), pkg)
            if rel.startswith('docs/strategy/'):
                continue                      # replaced by 4.0.2; 4.0.1 copies go to r401/
            os.makedirs(os.path.dirname(os.path.join(out, rel)), exist_ok=True)
            shutil.copy2(os.path.join(root, f), os.path.join(out, rel))
    shutil.copytree(os.path.join(work, 'out', 'docs', 'strategy'), os.path.join(out, 'docs', 'strategy'))
    r = os.path.join(out, H, 'r401')
    os.makedirs(r)
    for n, s in PINNED.items():
        assert sha(os.path.join(arch, n)) == s, n
        shutil.copy2(os.path.join(arch, n), os.path.join(r, n))
    archive_text(os.path.join(pkg, 'docs/strategy/vcgf-unified-master-blueprint.ar.md'),
                 os.path.join(r, 'revision-4.0.1.ar.md.txt'), 'Archived Revision 4.0.1')
    shutil.copy2(os.path.join(pkg, 'docs/strategy/vcgf-local-branch-register.csv'),
                 os.path.join(r, 'vcgf-local-branch-register-4.0.1.csv'))
    archive_text(os.path.join(arch, 'review-notes.md'), os.path.join(r, 'revision-4.0.1-review-notes.ar.md.txt'),
                 'Archived independent review notes on Revision 4.0.1')
    archive_text(os.path.join(arch, 'brief-4.0.2.txt'), os.path.join(r, 'revision-4.0.2-brief.ar.txt'),
                 'Archived Revision 4.0.2 task brief')
    ev = os.path.join(out, H, 'evidence-4.0.2')
    shutil.copytree(tools, os.path.join(ev, 'tools'), ignore=shutil.ignore_patterns('__pycache__', '*.pyc'))
    shutil.copytree(os.path.join(work, 'logs'), os.path.join(ev, 'logs', 'build'))
    shutil.copy(os.path.join(tools, 'docs', 'EVIDENCE-README.md'), os.path.join(ev, 'README.md'))
    print('assembled', out)


if __name__ == '__main__':
    main(*[os.path.abspath(x) for x in sys.argv[1:6]])
