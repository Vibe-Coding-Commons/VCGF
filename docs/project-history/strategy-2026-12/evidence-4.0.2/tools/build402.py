# VCGF — Vibe Coding Governance Framework
# SPDX-FileCopyrightText: 2026 Eng. Hamada Sami
# SPDX-License-Identifier: Apache-2.0
# Founder & Maintainer: Eng. Hamada Sami
"""Full Revision 4.0.2 rebuild in a clean folder.

usage: build402.py SRC WORK
  SRC  holds in/ (sources, archived 4.0.1 register, optional work/ register) and tools/
  WORK must not exist; it receives the copies, the base 4.0.1 build, and out/ with the 4.0.2 files.
Steps: 4.0.1 generator twice with its audit (base must equal the pinned 4.0.1 sha),
r402 stage, branch-register migration or merge, schemas.
"""
import hashlib, os, shutil, subprocess, sys

R401_DOC = 'f0d0b5469b6beb8a2c04a612650684658994068ae62ffd3e3167b9e5b71e96e6'
R401_REG = '08265e272c31d3a9ed2c4b7305f00d39f47098f1358f9ada7d740d1eba3fb881'


def h(p):
    return hashlib.sha256(open(p, 'rb').read()).hexdigest()


def run(args, work):
    env = {'PATH': os.environ.get('PATH', '/usr/bin:/bin'), 'R4_WORKDIR': work, 'LC_ALL': 'C.UTF-8',
           'PYTHONHASHSEED': '0', 'PYTHONDONTWRITEBYTECODE': '1', 'PYTHONUTF8': '1'}
    r = subprocess.run([sys.executable] + args, cwd=work, env=env, capture_output=True, text=True, encoding='utf-8')
    log = os.path.join(work, 'logs', 'build-steps.log')
    with open(log, 'a', encoding='utf-8') as fh:
        fh.write(f'$ {" ".join(args)}\n[exit {r.returncode}]\n{r.stdout}{r.stderr}\n')
    if r.returncode != 0:
        sys.exit(f'step failed: {args} (exit {r.returncode}); see {log}')
    return r.stdout


def main(src, work):
    if os.path.exists(work):
        sys.exit(f'{work} exists; give a new folder')
    os.makedirs(os.path.join(work, 'logs'))
    shutil.copytree(os.path.join(src, 'in'), os.path.join(work, 'in'))
    shutil.copytree(os.path.join(src, 'tools'), os.path.join(work, 'tools'),
                    ignore=shutil.ignore_patterns('__pycache__'))
    os.makedirs(os.path.join(work, 'build'))
    for _ in range(2):                    # 24.7 reads the previous audit.json (H02)
        run(['tools/build_r4.py'], work)
        run(['tools/audit_r401.py'], work)
    base = os.path.join(work, 'build', 'vcgf-unified-master-blueprint.ar.md')
    if h(base) != R401_DOC:
        sys.exit('base 4.0.1 rebuild does not match the pinned sha')
    if h(os.path.join(work, 'build', 'base-r401-format-branch-register.csv')) != R401_REG:
        sys.exit('base 4.0.1 register does not match the pinned sha')
    out = os.path.join(work, 'out', 'docs', 'strategy')
    os.makedirs(os.path.join(out, 'branch-register'))
    run(['tools/r402.py', base, os.path.join(work, 'logs', 'r402')], work)
    shutil.move(os.path.join(work, 'logs', 'r402', 'vcgf-unified-master-blueprint.ar.md'), out)
    sys.path.insert(0, os.path.join(work, 'tools'))
    import branch_store as BS
    tpl = os.path.join(out, 'branch-register', 'vcgf-branch-template.csv')
    wrk = os.path.join(out, 'vcgf-local-branch-register.csv')
    rlog = os.path.join(out, 'branch-register', 'vcgf-branch-run-log.csv')
    prior = os.path.join(work, 'in', 'work')
    if os.path.isdir(prior):              # later builds: keep manual data, merge only
        shutil.copy(os.path.join(prior, 'vcgf-local-branch-register.csv'), wrk)
        shutil.copy(os.path.join(prior, 'vcgf-branch-run-log.csv'), rlog)
        rows = BS.read(os.path.join(work, 'build', 'base-r401-format-branch-register.csv'))
        BS.atomic_write(tpl, BS._dump(BS.template_from_r401(rows), BS.TEMPLATE_COLS))
        BS.sync(tpl, wrk)
        mode = 'merge'
    else:                                 # first build: migrate the archived 4.0.1 register
        BS.migrate_401(os.path.join(work, 'in', 'branch-register-4.0.1.csv'), tpl, wrk, rlog)
        mode = 'migrate'
    if BS.rollback_401(wrk, rlog).encode() != open(os.path.join(work, 'in', 'branch-register-4.0.1.csv'), 'rb').read():
        sys.exit('register rollback to 4.0.1 format is not lossless')
    shutil.copytree(os.path.join(work, 'tools', 'schemas'), os.path.join(out, 'schemas'))
    shutil.copy(os.path.join(work, 'tools', 'docs', 'MIGRATION-4.0.2.md'), os.path.join(out, 'branch-register', 'MIGRATION-4.0.2.md'))
    with open(os.path.join(work, 'logs', 'build-summary.log'), 'w', encoding='utf-8') as fh:
        fh.write(f'register_mode={mode}\n')
        for root, _, files in sorted(os.walk(os.path.join(work, 'out'))):
            for f in sorted(files):
                p = os.path.join(root, f)
                fh.write(f'{h(p)}  {os.path.relpath(p, os.path.join(work, "out")).replace(os.sep, "/")}\n')
    print(open(os.path.join(work, 'logs', 'build-summary.log'), encoding='utf-8').read())


if __name__ == '__main__':
    main(os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2]))
