# VCGF — Vibe Coding Governance Framework
# SPDX-FileCopyrightText: 2026 Eng. Hamada Sami
# SPDX-License-Identifier: Apache-2.0
# Founder & Maintainer: Eng. Hamada Sami
"""Branch register store for Revision 4.0.2 (22.17.2).

Three files: a generated template (safe to regenerate), the work register
(manual data; written only by merge) and an append-only run log. Writes are
atomic (temp file + os.replace). A merge that would drop or change a manual
field is refused (DataLossError) and nothing is written.
"""
import csv, hashlib, io, os, sys

TEMPLATE_COLS = ['branch_id', 'ref', 'family', 'branch', 'evidence_wp', 'first_evidence_gate', 'rule_version']
MANUAL_COLS = ['applicability', 'not_applicable_reason', 'design_status', 'input', 'runner', 'expected_effect',
               'prohibited_effect', 'faulty_sample', 'evidence_plan']
WORK_COLS = TEMPLATE_COLS + ['definition_status'] + MANUAL_COLS + ['design_hash', 'design_rule_version', 'reevaluation']
RUN_COLS = ['branch_id', 'rule_version', 'implementation_sha', 'environment_id', 'attempt', 'execution_status',
            'test_result', 'observed_decision', 'enforcement_outcome', 'observed_effect', 'evidence_validity',
            'conformance_status', 'evidence_ref', 'evidence_sha256', 'design_hash', 'recorded_at']
DESIGN_FIELDS = ['input', 'runner', 'expected_effect', 'prohibited_effect', 'faulty_sample', 'evidence_plan']
R401_COLS = ['branch_id', 'ref', 'family', 'branch', 'evidence_wp', 'first_evidence_gate', 'definition_status',
             'design_status', 'applicability', 'input', 'runner', 'expected_effect', 'prohibited_effect',
             'faulty_sample', 'evidence_ref', 'not_applicable_reason', 'execution_status', 'test_result',
             'observed_decision', 'conformance_status', 'implementation_sha']
R401_RUN_DEFAULT = {'execution_status': 'NOT_RUN', 'test_result': '', 'observed_decision': '',
                    'conformance_status': 'NOT_TESTED', 'implementation_sha': ''}


class DataLossError(Exception):
    pass


def read(path):
    with open(path, encoding='utf-8', newline='') as fh:
        return list(csv.DictReader(fh))


def _dump(rows, cols):
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=cols, lineterminator='\r\n')
    w.writeheader()
    for r in rows:
        w.writerow({c: r.get(c, '') for c in cols})
    return buf.getvalue()


def atomic_write(path, text, _fail_before_replace=False):
    d = os.path.dirname(os.path.abspath(path))
    tmp = os.path.join(d, '.' + os.path.basename(path) + '.tmp')
    with open(tmp, 'w', encoding='utf-8', newline='') as fh:
        fh.write(text)
        fh.flush()
        os.fsync(fh.fileno())
    if _fail_before_replace:            # test hook: simulates an interruption during save
        raise KeyboardInterrupt('simulated interruption before replace')
    os.replace(tmp, path)


def design_hash(row):
    if row.get('design_status') != 'DESIGNED':
        return ''
    return hashlib.sha256('\x1f'.join(row.get(f, '') for f in DESIGN_FIELDS).encode('utf-8')).hexdigest()


def template_from_r401(r401_rows, rule_versions=None):
    rv = rule_versions or {}
    return [{**{c: r[c] for c in TEMPLATE_COLS[:-1]}, 'rule_version': str(rv.get(r['branch_id'], 1))} for r in r401_rows]


def merge(template, work):
    """Return the merged work rows. Never changes a manual field."""
    old = {r['branch_id']: r for r in work}
    seen, out = set(), []
    for t in template:
        b = t['branch_id']
        seen.add(b)
        if b not in old:
            r = {**t, 'definition_status': 'NAMED', 'applicability': 'PENDING', 'design_status': 'NOT_DESIGNED',
                 'design_rule_version': '', 'reevaluation': ''}
            for c in MANUAL_COLS:
                r.setdefault(c, '')
            r['applicability'], r['design_status'] = 'PENDING', 'NOT_DESIGNED'
        else:
            r = dict(old[b])
            for c in TEMPLATE_COLS[:-1]:
                r[c] = t[c]
            if r.get('rule_version') != t['rule_version']:
                r['rule_version'] = t['rule_version']
                r['reevaluation'] = 'REEVALUATION_REQUIRED'
            elif r.get('reevaluation') == 'ORPHANED':
                r['reevaluation'] = ''
        r['design_hash'] = design_hash(r)
        out.append(r)
    for r in work:
        if r['branch_id'] not in seen:
            out.append({**r, 'reevaluation': 'ORPHANED'})
    check_preserved(work, out)
    return out


def check_preserved(before, after):
    a = {r['branch_id']: r for r in after}
    lost = []
    for r in before:
        n = a.get(r['branch_id'])
        if n is None:
            lost.append((r['branch_id'], '*'))
            continue
        for c in MANUAL_COLS + ['design_rule_version']:
            if r.get(c, '') != n.get(c, ''):
                lost.append((r['branch_id'], c))
    if lost:
        raise DataLossError(f'{len(lost)} manual values would change: {lost[:5]}')


def sync(template_path, work_path, fail=False):
    template = read(template_path)
    work = read(work_path) if os.path.exists(work_path) else []
    merged = merge(template, work)
    atomic_write(work_path, _dump(merged, WORK_COLS), _fail_before_replace=fail)
    return merged


def migrate_401(r401_path, template_path, work_path, runlog_path):
    rows = read(r401_path)
    assert [*rows[0].keys()] == R401_COLS
    template = template_from_r401(rows)
    work, runs = [], []
    for r in rows:
        w = {c: r[c] for c in TEMPLATE_COLS[:-1]}
        w.update(rule_version='1', definition_status=r['definition_status'], applicability=r['applicability'],
                 not_applicable_reason=r['not_applicable_reason'], design_status=r['design_status'],
                 evidence_plan=r['evidence_ref'], design_rule_version='1' if r['design_status'] == 'DESIGNED' else '',
                 reevaluation='')
        for f in ['input', 'runner', 'expected_effect', 'prohibited_effect', 'faulty_sample']:
            w[f] = r[f]
        w['design_hash'] = design_hash(w)
        work.append(w)
        if any(r[k] != v for k, v in R401_RUN_DEFAULT.items()):
            runs.append({'branch_id': r['branch_id'], 'rule_version': '1', 'implementation_sha': r['implementation_sha'],
                         'environment_id': 'UNKNOWN_4.0.1', 'attempt': '1', 'execution_status': r['execution_status'],
                         'test_result': r['test_result'], 'observed_decision': r['observed_decision'],
                         'conformance_status': r['conformance_status'], 'evidence_ref': r['evidence_ref'],
                         'design_hash': w['design_hash'], 'recorded_at': 'migrated-from-4.0.1'})
    atomic_write(template_path, _dump(template, TEMPLATE_COLS))
    atomic_write(work_path, _dump(work, WORK_COLS))
    atomic_write(runlog_path, _dump(runs, RUN_COLS))
    return len(rows), len(runs)


def rollback_401(work_path, runlog_path):
    """Rebuild the 4.0.1 register format; returns the CSV text."""
    work, runs = read(work_path), read(runlog_path)
    latest = {}
    for r in runs:
        latest[r['branch_id']] = r
    out = []
    for w in work:
        if w.get('reevaluation') == 'ORPHANED':
            continue
        r = {c: w.get(c, '') for c in R401_COLS}
        r['evidence_ref'] = w['evidence_plan']
        r.update(R401_RUN_DEFAULT)
        if w['branch_id'] in latest:
            x = latest[w['branch_id']]
            r.update(execution_status=x['execution_status'], test_result=x['test_result'],
                     observed_decision=x['observed_decision'], conformance_status=x['conformance_status'],
                     implementation_sha=x['implementation_sha'])
        out.append(r)
    buf = io.StringIO()
    wr = csv.DictWriter(buf, fieldnames=R401_COLS)
    wr.writeheader()
    wr.writerows(out)
    return buf.getvalue()


def append_run(runlog_path, row):
    rows = read(runlog_path)
    key = tuple(row[k] for k in RUN_COLS[:5])
    if any(tuple(r[k] for k in RUN_COLS[:5]) == key for r in rows):
        raise ValueError(f'duplicate run key {key}')
    atomic_write(runlog_path, _dump(rows + [row], RUN_COLS))


if __name__ == '__main__':
    cmd = sys.argv[1]
    if cmd == 'migrate':
        print('migrated', migrate_401(*sys.argv[2:6]))
    elif cmd == 'sync':
        print('synced', len(sync(sys.argv[2], sys.argv[3])))
    elif cmd == 'rollback':
        sys.stdout.write(rollback_401(sys.argv[2], sys.argv[3]))
    else:
        sys.exit('usage: branch_store.py migrate|sync|rollback ...')
