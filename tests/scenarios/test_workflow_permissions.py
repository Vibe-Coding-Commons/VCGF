# SPDX-FileCopyrightText: 2026 Eng. Hamada Sami
# SPDX-License-Identifier: Apache-2.0
# VCGF — Founder & Maintainer: Eng. Hamada Sami
"""Workflow tokens are read-only by default; each write permission sits on the one job that needs it (G29).

The release workflow is checked here too: it must name every check it relies on."""
import itertools
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from runtime import strict_yaml

READ_ONLY = {'contents': 'read'}
# The only jobs that hold a write permission, and exactly which one.
WRITERS = {
    ('release.yml', 'draft-release'): {'contents': 'write'},
    ('supply-chain.yml', 'codeql'): {'contents': 'read', 'security-events': 'write'},
}


def load_workflows(folder):
    """GitHub runs both extensions, so both are read."""
    return {p.name: strict_yaml.load_file(p) for p in sorted(Path(folder).iterdir()) if p.suffix in ('.yml', '.yaml')}


def permission_problems(workflows):
    problems = []
    for name, workflow in workflows.items():
        if workflow.get('permissions') != READ_ONLY:
            problems.append(f'{name}: the workflow level must be {READ_ONLY}, not {workflow.get("permissions")}')
        for job, body in workflow['jobs'].items():
            effective = body['permissions'] if 'permissions' in body else workflow.get('permissions')
            if effective != WRITERS.get((name, job), READ_ONLY):
                problems.append(f'{name}: job {job} holds {effective}')
    return problems + [f'{name}: job {job} is missing' for name, job in WRITERS if job not in (workflows.get(name) or {'jobs': {}})['jobs']]


def runs_for_a_release(workflow):
    """Whether a push to main and the push of a release tag both start the workflow, whatever files they change."""
    events = workflow.get('on') or workflow.get(True)  # YAML 1.1 reads the key `on` as true
    if 'push' not in events:
        return False
    push = events['push'] if isinstance(events, dict) else None
    if not push:
        return True
    # A pattern such as `!main` could take the release ref out again.
    return set(push) == {'branches', 'tags'} and 'main' in push['branches'] and 'v*' in push['tags'] and not any(p.startswith('!') for p in push['branches'] + push['tags'])


def check_names(workflows, wanted=runs_for_a_release):
    """The name GitHub gives to each check run of a release commit, one entry per job."""
    names = []
    for workflow in filter(wanted, workflows.values()):
        for job, body in workflow['jobs'].items():
            matrix = (body.get('strategy') or {}).get('matrix') or {}
            for values in itertools.product(*matrix.values()):
                pairs = dict(zip(matrix, values))
                if 'name' in body:
                    names.append(re.sub(r'\$\{\{\s*matrix\.(\w+)\s*\}\}', lambda m: str(pairs[m[1]]), body['name']))
                else:
                    names.append(f'{job} ({", ".join(map(str, values))})' if values else job)
    return names


class WorkflowPermissionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.workflows = load_workflows(ROOT / '.github/workflows')

    def test_every_job_holds_only_the_permission_it_needs(self):
        self.assertTrue(self.workflows)
        self.assertEqual(permission_problems(self.workflows), [])

    def test_wider_permissions_are_found(self):
        job = {'runs-on': 'ubuntu-latest', 'steps': []}
        cases = {
            'write-all at the workflow level': {'permissions': 'write-all', 'jobs': {'a': job}},
            'no permissions block': {'jobs': {'a': job}},
            'extra scope at the workflow level': {'permissions': {'contents': 'read', 'packages': 'write'}, 'jobs': {'a': job}},
            'write on a job': {'permissions': READ_ONLY, 'jobs': {'a': {**job, 'permissions': {'contents': 'write'}}}},
            'write-all on a job': {'permissions': READ_ONLY, 'jobs': {'a': {**job, 'permissions': 'write-all'}}},
        }
        for name, workflow in cases.items():
            with self.subTest(case=name):
                self.assertTrue(permission_problems({**self.workflows, 'extra.yaml': workflow}))
        release = self.workflows['release.yml']
        with self.subTest(case='a second job in the release workflow'):
            self.assertEqual(permission_problems({**self.workflows, 'release.yml': {**release, 'jobs': {**release['jobs'], 'extra': job}}}), [])
        with self.subTest(case='a second job that inherits a write permission'):
            self.assertTrue(permission_problems({**self.workflows, 'release.yml': {**release, 'permissions': {'contents': 'write'}, 'jobs': {**release['jobs'], 'extra': job}}}))

    def test_both_workflow_extensions_are_read(self):
        with tempfile.TemporaryDirectory() as folder:
            for name in ('a.yml', 'b.yaml', 'c.txt'):
                Path(folder, name).write_text('permissions: write-all\njobs: {}\n', encoding='utf-8')
            self.assertEqual(sorted(load_workflows(folder)), ['a.yml', 'b.yaml'])

    def test_only_the_analysis_job_uploads_security_events(self):
        jobs = self.workflows['supply-chain.yml']['jobs']
        uses = {job: [step.get('uses', '') for step in body['steps']] for job, body in jobs.items()}
        self.assertTrue(any(u.startswith('github/codeql-action/analyze@') for u in uses['codeql']))
        self.assertFalse(any('codeql-action' in u or 'upload-sarif' in u for u in uses['dependencies']))


class ReleaseWorkflowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.workflows = load_workflows(ROOT / '.github/workflows')
        cls.steps = {s.get('name'): s.get('run', '') for s in cls.workflows['release.yml']['jobs']['draft-release']['steps']}
        script = cls.steps['Verify required checks succeeded on the tagged commit']
        cls.program = script.split("python - <<'PY'\n", 1)[1].rsplit('\nPY', 1)[0]
        cls.required = set(re.findall(r"^\s+'([^']+)',$", cls.program, re.M))

    def verdict(self, runs, total=None):
        runs = [{'id': i, **r} for i, r in enumerate(runs)]
        with tempfile.TemporaryDirectory() as folder:
            for page in range(5):
                content = {'total_count': len(runs) if total is None else total, 'check_runs': runs[page * 100:page * 100 + 100]}
                Path(folder, f'check-runs-{page + 1}.json').write_text(json.dumps(content), encoding='utf-8')
            run = subprocess.run([sys.executable, '-B', '-c', self.program], cwd=folder, capture_output=True, text=True, encoding='utf-8',
                                 env={**os.environ, 'PYTHONIOENCODING': 'utf-8'})
        return run.returncode, run.stdout + run.stderr

    def runs(self, **change):
        return [{'name': n, 'status': 'completed', 'conclusion': 'success', 'app': {'slug': 'github-actions'}, 'html_url': f'https://github.com/x/actions/runs/1/job/{i}', **change} for i, n in enumerate(sorted(self.required))]

    def test_the_required_checks_are_the_ones_the_workflows_produce(self):
        # Sorted lists, not sets: two jobs with one name could hide each other.
        self.assertEqual(sorted(self.required), sorted(check_names(self.workflows)))

    def test_a_workflow_that_no_longer_runs_for_a_release_is_noticed(self):
        tests = self.workflows['tests.yml']
        key = 'on' if 'on' in tests else True
        cases = {
            'another branch': {'branches': ['develop'], 'tags': ['v*']},
            'no tags': {'branches': ['main']},
            'main taken out again': {'branches': ['main', '!main'], 'tags': ['v*']},
            'release tags taken out again': {'branches': ['main'], 'tags': ['v*', '!v1.*']},
            'only some files': {'branches': ['main'], 'tags': ['v*'], 'paths': ['src/**']},
        }
        for name, events in {'pull requests only': {'pull_request': None}, **{name: {'push': push} for name, push in cases.items()}}.items():
            with self.subTest(case=name):
                self.assertLess(set(check_names({**self.workflows, 'tests.yml': {**tests, key: events}})), self.required)

    def test_push_without_filters_counts(self):
        for push in (None, {}):
            with self.subTest(push=push):
                self.assertTrue(runs_for_a_release({'on': {'push': push}}))
        self.assertTrue(runs_for_a_release({'on': {'push': {'branches': ['main', 'develop'], 'tags': ['v*']}}}))

    def test_no_other_workflow_uses_the_name_of_the_draft_job(self):
        # The release check leaves out its own job by name, so a failed job with the same name would not be seen.
        self.assertEqual(check_names(self.workflows, wanted=lambda workflow: True).count('draft-release'), 1)
        self.assertEqual(check_names({'release.yml': self.workflows['release.yml']}, wanted=lambda workflow: True), ['draft-release'])

    def test_a_complete_set_passes(self):
        self.assertEqual(self.verdict(self.runs())[0], 0)
        own = {**self.runs()[0], 'name': 'draft-release', 'status': 'in_progress', 'conclusion': None}
        self.assertEqual(self.verdict(self.runs() + [own])[0], 0)
        with self.subTest(case='an earlier attempt to draft failed'):
            self.assertEqual(self.verdict(self.runs() + [{**own, 'status': 'completed', 'conclusion': 'failure'}, own])[0], 0)
        with self.subTest(case='more results than one page holds'):
            self.assertEqual(self.verdict(self.runs() * 9)[0], 0)
            self.assertNotEqual(self.verdict(self.runs() * 9 + [{**self.runs()[0], 'conclusion': 'failure'}])[0], 0)

    def test_a_missing_failed_or_foreign_check_stops_the_draft(self):
        runs = self.runs()
        cases = {
            'missing': runs[1:] + [{**runs[0], 'name': 'something else'}],
            'published by another app': runs[1:] + [{**runs[0], 'app': {'slug': 'other-app'}}],
            'failed': runs[1:] + [{**runs[0], 'conclusion': 'failure'}],
            'a failed second run of the same check': runs + [{**runs[0], 'conclusion': 'failure'}],
            'still running': runs[1:] + [{**runs[0], 'status': 'in_progress', 'conclusion': None}],
            'skipped': runs[1:] + [{**runs[0], 'conclusion': 'skipped'}],
            'an unrelated check failed': runs + [{**runs[0], 'name': 'something else', 'conclusion': 'failure'}],
            'another app uses the name of this job': runs + [{**runs[0], 'name': 'draft-release', 'app': {'slug': 'other-app'}, 'conclusion': 'failure'}],
            'none': [],
        }
        for name, case in cases.items():
            with self.subTest(case=name):
                self.assertNotEqual(self.verdict(case)[0], 0)
        with self.subTest(case='more results than were read'):
            self.assertNotEqual(self.verdict(runs, total=len(runs) + 1)[0], 0)

    def test_the_tag_input_reaches_the_shell_through_the_environment_only(self):
        text = (ROOT / '.github/workflows/release.yml').read_text(encoding='utf-8')
        self.assertEqual(re.findall(r'^.*\$\{\{\s*inputs\..*$', text, re.M), ['  group: release-${{ inputs.tag }}', '      TAG: ${{ inputs.tag }}'])

    def test_an_invalid_tag_is_not_echoed(self):
        # A value with a line break could otherwise write its own workflow command into the log.
        script = self.steps['Verify signed tag']
        branch = script[script.index('if ! [['):script.index('exit 1')]
        self.assertNotIn('$TAG', branch.split('then', 1)[1])

    def test_the_draft_is_built_from_the_verified_commit(self):
        build = self.steps['Build assets']
        self.assertEqual(build.count('git archive'), 2)
        self.assertEqual(len(re.findall(r'git archive .* "\$SHA"$', build, re.M)), 2)
        self.assertIn('refs/heads/main', self.steps['Require the main branch'])
        self.assertIn('merge-base --is-ancestor "$SHA" origin/main', self.steps['Verify signed tag'])
        # The tag object carries the signature; another object can point to the same commit.
        self.assertIn('TAG_OBJECT=$(git rev-parse "refs/tags/$TAG")', self.steps['Verify signed tag'])
        self.assertIn('git ls-remote origin "refs/tags/$TAG" | cut -f1)" = "$TAG_OBJECT"', self.steps['Create DRAFT release'])


if __name__ == '__main__':
    unittest.main()
