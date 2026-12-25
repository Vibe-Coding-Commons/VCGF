# VCGF — Vibe Coding Governance Framework
# SPDX-FileCopyrightText: 2026 Eng. Hamada Sami
# SPDX-License-Identifier: Apache-2.0
# Founder & Maintainer: Eng. Hamada Sami
"""Reproduce every 4.0.2 result from a delivered tree, in one command.

usage: finalize402.py ROOT REPO WORK [--write]

ROOT  delivered tree (docs/strategy and docs/project-history/strategy-2026-12)
REPO  checkout of the VCGF repository, used to resolve file links and repository rules
WORK  new folder for builds, samples and logs
--write copies results and logs into ROOT/.../evidence-4.0.2/{results,logs}. Without it nothing in ROOT changes.

Exit 0 only when the final gate is VERIFIED. A step that could not run is reported as such, never as a pass.
"""
import csv, hashlib, json, os, platform, re, shutil, subprocess, sys

H = 'docs/project-history/strategy-2026-12'
NOTE = {'$comment': 'SPDX-FileCopyrightText: 2026 Eng. Hamada Sami; SPDX-License-Identifier: Apache-2.0'}
# The archived 4.0.1 tools write text without fixing the newline. They are history and stay untouched, so on
# Windows they run behind this shim, which gives text writes the LF behaviour they had where they were written.
SHIM = ('import builtins, runpy, sys\n_o = builtins.open\n'
        'def open(f, mode="r", buffering=-1, encoding=None, errors=None, newline=None, closefd=True, opener=None):\n'
        '    if newline is None and "b" not in mode and set(mode) & set("wax"): newline = ""\n'
        '    return _o(f, mode, buffering, encoding, errors, newline, closefd, opener)\n'
        'builtins.open = open\nsys.argv = sys.argv[1:]\nsys.path.insert(0, "tools")\nrunpy.run_path(sys.argv[0], run_name="__main__")\n')


def sha(p):
    with open(p, 'rb') as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def tree(root):
    out = {}
    for d, dirs, files in os.walk(root):
        dirs.sort()
        for f in files:
            if f != '.gitattributes':
                p = os.path.join(d, f)
                out[os.path.relpath(p, root).replace(os.sep, '/')] = sha(p)
    return out


def main(root, repo, work, write):
    if os.path.exists(work):
        sys.exit(f'{work} exists; give a new folder')
    os.makedirs(os.path.join(work, 'logs'))
    ev = os.path.join(root, H, 'evidence-4.0.2')
    tools, ind = os.path.join(ev, 'tools'), os.path.join(ev, 'independent')
    env = dict(os.environ, PYTHONUTF8='1', PYTHONDONTWRITEBYTECODE='1', PYTHONHASHSEED='0')
    res, steps = os.path.join(work, 'results'), []
    os.makedirs(res)
    W = lambda *p: os.path.join(work, *p)

    def run(name, *args, cwd=None, extra=None):
        p = subprocess.run([sys.executable, *args], cwd=cwd, env={**env, **(extra or {})}, capture_output=True, text=True, encoding='utf-8', errors='replace')
        shown = [a if len(a) < 200 and '\n' not in a else '<shim>' for a in args]
        shown = [a.replace(work, '<work>').replace(root, '<root>').replace(repo, '<repo>').replace(os.sep, '/') for a in shown]
        steps.append(dict(step=name, command=' '.join(['python', *shown]), exit=p.returncode))
        with open(W('logs', f'{name}.log'), 'w', encoding='utf-8', newline='\n') as fh:
            fh.write(f'$ {steps[-1]["command"]}\n[exit {p.returncode}]\n{p.stdout}{p.stderr}')
        print(f'{name}: exit {p.returncode}', flush=True)
        return p

    def load(p):
        try:
            with open(p, encoding='utf-8') as fh:
                return json.load(fh)
        except (OSError, ValueError):
            return {}

    # 1. two clean builds from the archived sources
    for n in 'ab':
        run(f'prepare-{n}', os.path.join(tools, 'prepare_inputs.py'), root, W('src-' + n))
        run(f'build-{n}', os.path.join(tools, 'build402.py'), W('src-' + n), W('build-' + n))
    a, b, d = tree(W('build-a', 'out')), tree(W('build-b', 'out')), {f'docs/strategy/{k}': v for k, v in tree(os.path.join(root, 'docs/strategy')).items()}
    rebuild = dict(clean_build_1_vs_2=bool(a) and a == b, delivered_vs_build=bool(a) and a == d, files=len(a), identical=bool(a) and a == b == d)
    # 2. line map in both directions
    run('trace', os.path.join(tools, 'trace402.py'), root, W('build-a', 'logs', 'r402', 'r402-linemap.json'),
        os.path.join(root, H, 'evidence-4.0.1/logs/line-provenance.csv'), os.path.join(res, 'revision-4.0.2-source-traceability.csv'),
        os.path.join(res, 'trace-proofs.json'))
    proofs = load(os.path.join(res, 'trace-proofs.json'))
    # 3. validators, each as a separate process
    v2, v1 = os.path.join(ind, 'verify_r402_independent.py'), os.path.join(tools, 'validate_r402.py')
    rep = {}
    for name, tool, args in (('independent-strict', v2, ['--mode', 'strict', '--repo', repo]), ('independent-report', v2, ['--mode', 'report', '--repo', repo]),
                             ('independent-strict-without-repo', v2, ['--mode', 'strict']), ('first-strict', v1, ['--mode', 'strict', '--repo', repo])):
        p = run(name, tool, root, *args, '--report', W('logs', name + '.json'))
        j = load(W('logs', name + '.json'))
        rep[name] = dict(verdict=j.get('verdict'), exit_code=p.returncode, error_codes=j.get('error_codes'),
                         checks={k: v['status'] for k, v in j.get('checks', {}).items()})
    strict = load(W('logs', 'independent-strict.json'))
    shutil.copyfile(W('logs', 'independent-strict.json'), os.path.join(res, 'revision-4.0.2-independent-validation.json'))
    # 4. unit tests of the independent validator, where they live: the package laid over a copy of the repository
    over = W('overlay')
    shutil.copytree(repo, over, ignore=shutil.ignore_patterns('.git', '__pycache__', '.pytest_cache'))
    for sub in ('docs/strategy', H, 'docs/kickoff'):
        if os.path.isdir(os.path.join(root, sub)):
            shutil.copytree(os.path.join(root, sub), os.path.join(over, sub), dirs_exist_ok=True)
    p = run('unit-tests', '-m', 'pytest', f'{H}/evidence-4.0.2/independent/tests', '-q', '-p', 'no:cacheprovider', cwd=over)
    m = re.search(r'(\d+) passed', p.stdout)
    unit = dict(exit=p.returncode, passed=int(m.group(1)) if m else 0, summary=re.sub(r' in [\d.]+s.*$', '', p.stdout.strip().split('\n')[-1]))
    # 5. acceptance samples, with the first validator alongside for comparison
    run('acceptance', os.path.join(ind, 'acceptance_r402.py'), root, repo, W('acceptance'), '--first', v1)
    for f in ('revision-4.0.2-acceptance-tests.csv', 'acceptance-summary.json'):
        shutil.copyfile(W('acceptance', f), os.path.join(res, f))
    acc = load(os.path.join(res, 'acceptance-summary.json'))
    # 6. first suite, on a 4.0.1 folder made by the archived 4.0.1 tools
    old = W('r401')
    os.makedirs(os.path.join(old, 'logs')); os.makedirs(os.path.join(old, 'build'))
    shutil.copytree(W('src-a', 'in'), os.path.join(old, 'in'))
    shutil.copytree(os.path.join(root, H, 'evidence-4.0.1/tools'), os.path.join(old, 'tools'))
    for n in (1, 2):
        run(f'r401-build-{n}', '-c', SHIM, 'tools/build_r4.py', cwd=old, extra={'R4_WORKDIR': old})
        run(f'r401-audit-{n}', '-c', SHIM, 'tools/audit_r401.py', cwd=old, extra={'R4_WORKDIR': old})
    run('first-suite', os.path.join(tools, 'mutate_r402.py'), root, old, repo, W('first-suite'))
    for f in ('revision-4.0.2-mutation-tests.csv', 'mutation-summary.json'):
        shutil.copyfile(W('first-suite', f), os.path.join(res, f))
    first = load(os.path.join(res, 'mutation-summary.json'))
    pandoc = shutil.which('pandoc') is not None
    blocked = 0
    with open(os.path.join(res, 'revision-4.0.2-mutation-tests.csv'), encoding='utf-8', newline='') as fh:
        rows = list(csv.DictReader(fh))
    fails = [r for r in rows if r['Test Result'] == 'FAIL']
    if not pandoc:                       # these can only be decided with pandoc: undecided clean samples, and the render check itself
        blocked = sum(r['Actual Result'] == 'BLOCKED_UNDECIDED' or r['Test ID'] == 'N10-04' for r in fails)
    # 7. repository rules
    run('lint', os.path.join(tools, 'lint402.py'), root, repo, W('logs', 'lint.json'))
    lint = load(W('logs', 'lint.json'))
    meas = {k: v['measured'] for k, v in strict.get('checks', {}).items()}
    recount = dict(references=meas.get('matrix', {}).get('references'), branches=meas.get('branch_template', {}).get('named'), t_journeys=meas.get('journeys', {}).get('t'),
                   t_rule_links=meas.get('journeys', {}).get('t_rule_edges'), x_journeys=meas.get('journeys', {}).get('x'), otp=meas.get('journeys', {}).get('otp'),
                   packages=meas.get('packages', {}).get('packages'), research=meas.get('packages', {}).get('research'), gate2=meas.get('batches', {}).get('references'))
    want = dict(references=322, branches=966, t_journeys=24, t_rule_links=184, x_journeys=10, otp=17, packages=66, research=5, gate2=166)
    conditions = {
        'clean_tree_passes_independent_strict': rep['independent-strict']['exit_code'] == 0 and strict.get('verdict') == 'PASS',
        'undecidable_check_blocks': rep['independent-strict-without-repo']['exit_code'] == 11,
        'every_faulty_sample_rejected_for_expected_reason': acc.get('fail') == 0 and acc.get('faulty_samples') == acc.get('faulty_rejected_for_expected_reason'),
        'unit_tests_pass': unit['exit'] == 0 and unit['passed'] > 0,
        'content_preserved_in_body': proofs.get('in_body_completeness', {}).get('ok') is True and not proofs.get('undeclared_token_losses', ['?']),
        'history_bytes_restorable': proofs.get('byte_restorability', {}).get('ok') is True,
        'build_reproducible': rebuild['identical'],
        'first_suite_has_no_undetected_defect': first.get('faulty_passed_undetected') == 0 and len(fails) == blocked,
        'repository_rules': lint.get('ok') is True,
        'recount_matches': recount == want,
    }
    out = dict(NOTE, revision='4.0.2', document_sha256=sha(os.path.join(root, 'docs/strategy/vcgf-unified-master-blueprint.ar.md')),
               environment=dict(python=platform.python_version(), system=f'{platform.system()} {platform.release()}', pandoc=pandoc),
               validators=rep, unit_tests=unit, acceptance={k: v for k, v in acc.items() if k != '$comment'},
               first_suite=dict({k: v for k, v in first.items() if k != '$comment'}, undecidable_without_pandoc=blocked),
               rebuild=rebuild, proofs={k: v for k, v in proofs.items() if k != '$comment'}, lint=dict(files_checked=lint.get('files_checked'), errors=lint.get('errors')),
               recount=recount, steps=steps,
               not_run=['الفروع الـ966 في منتج', 'إصلاحات G25–G29 في المستودع', 'أداة ترحيل wp_record من 1.0.0 إلى 2.0.0']
               + ([] if pandoc else ['فحص invoice_render في المدقق الأول، لأن pandoc غير مثبت في بيئة التشغيل؛ يغطيه المدقق الثاني بقراءة السياج مباشرة']),
               final_gate=dict(conditions=conditions, status='VERIFIED' if all(conditions.values()) else 'BLOCKED',
                               scope='تحقق تقني من الوثيقة وأدواتها. لا يعتمد النسخة ولا يقبل مرحلة ولا يحل محل المراجع البشري (17.6)'))
    with open(os.path.join(res, 'revision-4.0.2-validation-results.json'), 'w', encoding='utf-8', newline='\n') as fh:
        json.dump(out, fh, ensure_ascii=False, indent=1)
    # 8. closure table, downgraded automatically when a cited test failed
    run('closure', os.path.join(tools, 'closure402.py'), root, os.path.join(res, 'revision-4.0.2-mutation-tests.csv'),
        os.path.join(res, 'revision-4.0.2-acceptance-tests.csv'), os.path.join(res, 'revision-4.0.2-validation-results.json'),
        os.path.join(res, 'revision-4.0.2-findings-closure.csv'))
    if write:
        for sub in ('results', 'logs'):
            os.makedirs(os.path.join(ev, sub), exist_ok=True)
        for f in sorted(os.listdir(res)):
            shutil.copyfile(os.path.join(res, f), os.path.join(ev, 'results', f))
        shutil.copyfile(W('acceptance', 'acceptance-logs.jsonl'), os.path.join(ev, 'logs', 'acceptance-logs.jsonl'))
        shutil.copyfile(W('first-suite', 'mutation-logs.jsonl'), os.path.join(ev, 'logs', 'mutation-logs.jsonl'))
        for f in ('r402-edits.json', 'r402-linemap.json'):
            shutil.copyfile(W('build-a', 'logs', 'r402', f), os.path.join(ev, 'logs', f))
        with open(os.path.join(ev, 'logs', 'finalize-steps.log'), 'w', encoding='utf-8', newline='\n') as fh:
            fh.write(''.join(f'[exit {s["exit"]}] {s["step"]}: {s["command"]}\n' for s in steps))
    print(json.dumps(dict(final_gate=out['final_gate']['status'], conditions=conditions), ensure_ascii=False, indent=1))
    return 0 if all(conditions.values()) else 1


if __name__ == '__main__':
    args = [x for x in sys.argv[1:] if x != '--write']
    if len(args) != 3:
        sys.exit(__doc__)
    sys.exit(main(*map(os.path.abspath, args), '--write' in sys.argv))
