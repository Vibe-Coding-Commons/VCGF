# VCGF — Vibe Coding Governance Framework
# SPDX-FileCopyrightText: 2026 Eng. Hamada Sami
# SPDX-License-Identifier: Apache-2.0
# Founder & Maintainer: Eng. Hamada Sami
"""Recreate the build inputs (SRC/in and SRC/tools) from a delivered 4.0.2 tree.

usage: prepare_inputs.py ROOT SRC
Archived sources carry an 11-line attribution header; their original bytes start on
line 12 and are checked against the pinned hashes before use.
"""
import hashlib, os, shutil, sys

H = 'docs/project-history/strategy-2026-12'
SOURCES = {  # target name: (archived file, sha256 of original bytes)
    'r3.md': ('revision-3.0.ar.md', '1476440db0d59b10357f6ebaf3594715b57658755b7946ff9d1bb75579ecb4df'),
    'r2.md': ('revision-2.0.ar.md', '629e9c71caf58d75f23f0ebe37a196ae2058b2e6b3171df59e2d935c3e7e6385'),
    'quality.md': ('annex-software-quality.ar.md', 'b8050808ac27d501d88aa29a26f71de99b0c6dac1cb4798fbd0f680a26e4fb87'),
    'adaptive.md': ('annex-adaptive-ux.ar.md', 'a674f078cd4e89d7e40cf1438d1083b4f64f6ff8f2b45f14e0defaa09ecb2bd9'),
    'settings.md': ('annex-platform-settings.ar.md', 'd7c164079f1ebf18f95cc5a71d78024daa9357b0c6572ae3425c2815483a17e1'),
    'ops.md': ('annex-operations-governance.ar.md', '2b4ac24ec8d35cb085b09ebd03e95d93b8e3770157fe0a9b39521ce08040b19a'),
    'demo.html': ('annex-invoice-ux-demo.html', '22ca574b9e9acfefd35194ba8e6b0f023fc4466a3e7480cf49302d94497aaf1b'),
    'master-1.1.0.md': ('master-blueprint-1.1.0.ar.md.txt', 'b597f25b35cf859f58bb57631f956af85777328d0403af46693cd238d5f4b603'),
}
REG401 = ('r401/vcgf-local-branch-register-4.0.1.csv', '08265e272c31d3a9ed2c4b7305f00d39f47098f1358f9ada7d740d1eba3fb881')


def body(path):
    raw = open(path, 'rb').read()
    lines = raw.split(b'\n')
    return b'\n'.join(lines[11:])


def main(root, src):
    os.makedirs(os.path.join(src, 'in'))
    for name, (arch, want) in SOURCES.items():
        b = body(os.path.join(root, H, arch))
        got = hashlib.sha256(b).hexdigest()
        if not got.startswith(want[:16]) or (len(want) == 64 and got != want):
            sys.exit(f'{arch}: sha {got} != {want}')
        open(os.path.join(src, 'in', name), 'wb').write(b)
    b = open(os.path.join(root, H, REG401[0]), 'rb').read()
    if hashlib.sha256(b).hexdigest() != REG401[1]:
        sys.exit('4.0.1 register sha mismatch')
    open(os.path.join(src, 'in', 'branch-register-4.0.1.csv'), 'wb').write(b)
    os.makedirs(os.path.join(src, 'in', 'work'))
    shutil.copy(os.path.join(root, 'docs/strategy/vcgf-local-branch-register.csv'), os.path.join(src, 'in', 'work'))
    shutil.copy(os.path.join(root, 'docs/strategy/branch-register/vcgf-branch-run-log.csv'), os.path.join(src, 'in', 'work'))
    shutil.copytree(os.path.join(root, H, 'evidence-4.0.2', 'tools'), os.path.join(src, 'tools'),
                    ignore=shutil.ignore_patterns('__pycache__'))
    print('inputs ready in', src)


if __name__ == '__main__':
    main(os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2]))
