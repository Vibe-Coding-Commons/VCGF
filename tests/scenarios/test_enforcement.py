# SPDX-FileCopyrightText: 2026 Eng. Hamada Sami
# SPDX-License-Identifier: Apache-2.0
"""Automated enforcement surfaces: the governance-file guard, the pre-commit hook and the enforcement matrix validator."""
import json
import os
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
GUARD = ROOT / 'scripts/hooks/guard-governance-files.py'
ENV = {**os.environ, 'PYTHONIOENCODING': 'utf-8'}
ENV.pop('VCGF_ALLOW_GOVERNANCE_CHANGE', None); ENV.pop('VCGF_GOVERNANCE_APPROVAL', None)


def approval_record(path, **over):
    import copy
    record = copy.deepcopy(json.loads((ROOT / 'tests/fixtures/v1.1/approval.json').read_text())['record'])
    record.update({'action': 'governance-change', 'resources': ['profiles/baseline/profile.yaml'], 'issued_at': '2026-10-01T00:00:00Z', 'decision_at': '2026-10-01T00:00:00Z', 'expires_at': '2030-01-01T00:00:00Z'})
    record.update(over)
    Path(path).write_text(json.dumps(record))
    return str(path)


def guard(call, allowance=None, approval=None):
    env = dict(ENV)
    if allowance:
        env['VCGF_ALLOW_GOVERNANCE_CHANGE'] = allowance
    if approval:
        env['VCGF_GOVERNANCE_APPROVAL'] = approval
    run = subprocess.run([sys.executable, '-B', str(GUARD)], input=json.dumps(call), capture_output=True, text=True, encoding='utf-8', env=env, cwd=ROOT)
    return run.returncode, json.loads(run.stdout)


class EnforcementTests(unittest.TestCase):
    def test_edit_of_canonical_control_is_blocked_without_allowance(self):
        code, decision = guard({'tool_name': 'Edit', 'tool_input': {'file_path': 'controls/security/vcgf-sec-001-critical-field-validation.md'}})
        self.assertEqual(code, 2); self.assertEqual(decision['decision'], 'block'); self.assertIn('VCGF-GOV-006', decision['reason'])

    def test_environment_flag_alone_never_unlocks(self):
        code, decision = guard({'tool_name': 'Write', 'tool_input': {'file_path': str(ROOT / 'profiles/baseline/profile.yaml')}}, allowance='task-42')
        self.assertEqual(code, 2); self.assertIn('approval record', decision['reason'])

    def test_edit_allowed_only_with_a_covering_approval_record(self):
        import tempfile
        with tempfile.TemporaryDirectory() as temp:
            ok = approval_record(Path(temp, 'ok.json'))
            code, decision = guard({'tool_name': 'Write', 'tool_input': {'file_path': str(ROOT / 'profiles/baseline/profile.yaml')}}, approval=ok)
            self.assertEqual(code, 0); self.assertIn('fixture', decision['reason']); self.assertIn('structural check only', decision['reason'])
            for name, over in [('other-resource', {'resources': ['controls/README.md']}), ('expired', {'expires_at': '2026-10-02T00:00:00Z'}), ('pending', {'status': 'pending'}),
                               ('other-action', {'action': 'deploy'}), ('self-approved', {'requested_by': 'reviewer', 'decision_by': {'subject': 'reviewer', 'role': 'owner', 'authority_evidence': 'x'}})]:
                with self.subTest(case=name):
                    bad = approval_record(Path(temp, name + '.json'), **over)
                    code, decision = guard({'tool_name': 'Write', 'tool_input': {'file_path': str(ROOT / 'profiles/baseline/profile.yaml')}}, approval=bad)
                    self.assertEqual(code, 2, decision)
            Path(temp, 'garbage.json').write_text('{not json')
            code, _ = guard({'tool_name': 'Write', 'tool_input': {'file_path': 'controls/README.md'}}, approval=str(Path(temp, 'garbage.json')))
            self.assertEqual(code, 2)
            code, _ = guard({'tool_name': 'Bash', 'tool_input': {'command': 'rm -rf build'}}, approval=ok)
            self.assertEqual(code, 2)  # the record names no shell:destructive resource

    def test_ordinary_file_edit_is_allowed(self):
        code, decision = guard({'tool_name': 'Edit', 'tool_input': {'file_path': 'docs/runtime-guide.md'}})
        self.assertEqual(code, 0); self.assertEqual(decision['decision'], 'allow')

    def test_destructive_commands_are_blocked(self):
        for command in ['git push --force origin main', 'rm -rf controls', 'git reset --hard HEAD~3', 'DROP TABLE users;']:
            with self.subTest(command=command):
                code, decision = guard({'tool_name': 'Bash', 'tool_input': {'command': command}})
                self.assertEqual(code, 2)
        code, _ = guard({'tool_name': 'Bash', 'tool_input': {'command': 'git status'}})
        self.assertEqual(code, 0)

    def test_unreadable_call_fails_closed(self):
        run = subprocess.run([sys.executable, '-B', str(GUARD)], input='{not json', capture_output=True, text=True, encoding='utf-8', env=ENV, cwd=ROOT)
        self.assertEqual(run.returncode, 2)

    def test_calls_the_guard_cannot_understand_fail_closed(self):
        calls = {
            'empty input': '',
            'list instead of an object': '[{"tool_name": "Write", "tool_input": {"file_path": "controls/README.md"}}]',
            'text instead of an object': '"Write"',
            'no tool name': '{"tool_input": {"file_path": "controls/README.md"}}',
            'tool name is not text': '{"tool_name": 1, "tool_input": {}}',
            'tool input is text': '{"tool_name": "Write", "tool_input": "controls/README.md"}',
            'tool input is null': '{"tool_name": "Write", "tool_input": null}',
            'edit without a target': '{"tool_name": "Write", "tool_input": {"filename": "controls/README.md"}}',
            'target is not text': '{"tool_name": "Write", "tool_input": {"file_path": ["controls/README.md"]}}',
            'command is a number': '{"tool_name": "Bash", "tool_input": {"command": 1}}',
            'command is missing': '{"tool_name": "Bash", "tool_input": {}}',
        }
        for name, call in calls.items():
            with self.subTest(call=name):
                run = subprocess.run([sys.executable, '-B', str(GUARD)], input=call, capture_output=True, text=True, encoding='utf-8', env=ENV, cwd=ROOT)
                self.assertEqual(run.returncode, 2, run.stderr)
                self.assertEqual(json.loads(run.stdout)['decision'], 'block')

    def test_other_tools_are_not_blocked(self):
        for call in ({'tool_name': 'Read', 'tool_input': {'file_path': 'controls/README.md'}}, {'tool_name': 'WebSearch'}):
            with self.subTest(call=call):
                self.assertEqual(guard(call)[0], 0)

    def test_short_forms_of_destructive_commands_are_blocked(self):
        for command in ['rm -fr controls', 'rm -r -f controls', 'rm -Rf controls', 'rm -v controls -r', 'rm --recursive controls', '/bin/rm -rf controls', 'bash -c "rm -rf controls"', 'git push -f origin main',
                        'git push origin main -f', 'git push -uf origin main', 'git push \\\n  -f origin main', 'cd x; git push -f', 'bash -c "git push -f"', 'rm -r>log.txt controls', 'rm -v -r>log.txt controls', 'rm -v -r; ls', 'git push -f>log.txt', 'git push; git push -f', 'rm x; rm -v -r y', 'git push\n--force', 'Remove-Item a; Remove-Item\n-Recurse b', 'git push a; git push\n--force', 'git\npush -f', 'rm\n-rf x', 'rm -v -{r,f} controls -r',
                        'Remove-Item controls -Recurse', 'Remove-Item controls -Recur\u017fe', 'rm controls -Recurse -Force', 'RM -RF controls', 'git clean -xdf']:
            with self.subTest(command=command):
                self.assertEqual(guard({'tool_name': 'Bash', 'tool_input': {'command': command}})[0], 2)
        for command in ['git push -u origin feature-f', 'git push origin fix-f', 'rm notes.txt', 'git push --follow-tags', 'git push && tail -f log.txt', 'rm notes.txt; ls -r', 'docker run --rm -it image',
                        'npm run build -- -f', 'Remove-Item notes.txt', 'rm ./-report.txt', 'rm -- -report.txt', 'rm -f a.txt', 'git rm --cached a.txt']:
            with self.subTest(command=command):
                self.assertEqual(guard({'tool_name': 'Bash', 'tool_input': {'command': command}})[0], 0)

    def load_module(self, name):
        import importlib.util
        spec = importlib.util.spec_from_file_location('hook_under_test', ROOT / 'scripts/hooks' / name)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module

    def test_every_command_that_1_4_1_blocked_is_still_blocked(self):
        import random
        import re
        before = re.compile(r'(\brm\s+-rf?\b|\bgit\s+push\s+.*--force|\bgit\s+reset\s+--hard|\bgit\s+clean\s+-[a-z]*f|\bdrop\s+(table|database)\b|\btruncate\s+table\b|\bmkfs\b|\bdel\s+/[sq]\b|Remove-Item\s+.*-Recurse)', re.I)
        now = self.load_module('guard-governance-files.py').is_destructive
        parts = ['git', 'push', 'rm', '-r', '-rf', '-f', '--force', '--rm', 'Remove-Item', '-Recurse', 'reset', '--hard', 'clean', '-xdf', 'drop', 'table', 'del', '/s', 'x', 'origin', ' ', ' ', ' ', '  ', '\n', '\r\n', '\t', '\x0c', '\u2028',
                 ';', '|', '&&', '>', '<', '"', "'", '`', '\\', '(', ')', '{', ',', '=', '/', '.', '-', '1', '#', '$']
        generator = random.Random(142)
        blocked = 0
        for _ in range(120000):
            command = generator.choice(('git push', 'rm', 'Remove-Item', 'x')) + ''.join(generator.choice(parts) for _ in range(generator.randint(2, 12)))
            if before.search(command):
                blocked += 1
                self.assertTrue(now(command), repr(command))
        self.assertGreater(blocked, 1000)

    def test_a_long_command_cannot_use_up_the_time_limit(self):
        import time
        guard_module = self.load_module('guard-governance-files.py')
        for command in ('git push -' + 'f' * 200000 + '_', 'rm -' + 'r' * 200000 + '_', 'git push ' * 30000, 'rm ' * 60000, 'rm -a ' * 40000, 'Remove-Item ' * 20000, 'git push;' * 30000, 'git push -' * 20000, 'rm -a>' * 40000, 'git push\n' * 30000, 'rm ' + ';rm -a' * 30000, 'git clean -' * 20000):
            with self.subTest(command=command[:12]):
                start = time.perf_counter()
                guard_module.is_destructive(command)
                self.assertLess(time.perf_counter() - start, 3)

    def test_a_block_survives_a_closed_output(self):
        for path, expected in (('controls/README.md', 2), ('docs/runtime-guide.md', 0)):
            with self.subTest(path=path):
                reader, writer = os.pipe()
                os.close(reader)
                try:
                    run = subprocess.run([sys.executable, '-B', str(GUARD), path], stdout=writer, stderr=subprocess.PIPE, env=ENV, cwd=ROOT)
                finally:
                    os.close(writer)
                self.assertEqual(run.returncode, expected, run.stderr)

    def test_canonical_paths_stay_protected_when_the_matrix_loses_them(self):
        root = self.isolated()
        (root / 'platforms/enforcement-matrix.yaml').write_text('protected_paths: [docs/]\n', encoding='utf-8')
        for path, expected in (('controls/README.md', 2), ('LICENSE', 2), ('docs/guide.md', 2), ('notes.txt', 0)):
            with self.subTest(path=path):
                self.assertEqual(self.run_in(root, path).returncode, expected)

    def test_pre_commit_reads_every_staged_name(self):
        import tempfile
        hook = self.load_module('pre-commit-vcgf.py')
        arabic = 'controls/\u0636\u0627\u0628\u0637 1.md'
        with tempfile.TemporaryDirectory() as repo:
            def git(*args):
                subprocess.run(['git', '-c', 'user.name=t', '-c', 'user.email=t@example.test', '-c', 'commit.gpgsign=false', *args], cwd=repo, capture_output=True, check=True)
            git('init', '-q')
            Path(repo, 'controls').mkdir()
            Path(repo, 'controls/a.md').write_text('line\n' * 50)
            git('add', '-A')
            git('commit', '-q', '-m', 'base')
            git('mv', 'controls/a.md', 'moved.md')
            Path(repo, 'controls').mkdir(exist_ok=True)
            Path(repo, arabic).write_text('x', encoding='utf-8')
            git('add', '-A')
            self.assertEqual(set(hook.staged_paths(repo)), {'controls/a.md', 'moved.md', arabic})
            Path(repo, '.git/HEAD').unlink()
            with self.assertRaises(subprocess.CalledProcessError):
                subprocess.run(['git', 'rev-parse', '--git-dir'], cwd=repo, capture_output=True, check=True)
            with self.assertRaises(subprocess.CalledProcessError):
                hook.staged_paths(repo)

    def isolated(self, name='framework'):
        """A copy of the files that the guard needs, so that a test can damage them."""
        import shutil
        import tempfile
        temp = tempfile.mkdtemp(); self.addCleanup(shutil.rmtree, temp, True)
        root = Path(temp, name)
        for item in ('scripts/hooks', 'runtime', 'schemas', 'spec', 'platforms/enforcement-matrix.yaml', 'tests/fixtures/v1.1/approval.json'):
            target = root / item; target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copytree(ROOT / item, target) if (ROOT / item).is_dir() else shutil.copyfile(ROOT / item, target)
        return root

    def run_in(self, root, path='controls/README.md', encoding='utf-8', approval=None):
        env = {**ENV, 'PYTHONIOENCODING': encoding, 'PYTHONUTF8': '0'}
        if approval:
            env['VCGF_GOVERNANCE_APPROVAL'] = str(approval)
        return subprocess.run([sys.executable, '-B', str(root / 'scripts/hooks/guard-governance-files.py')], input=json.dumps({'tool_name': 'Write', 'tool_input': {'file_path': path}}).encode(),
                              capture_output=True, env=env, cwd=root)

    def test_an_unusable_protection_list_blocks_every_edit(self):
        root = self.isolated(); matrix = root / 'platforms/enforcement-matrix.yaml'
        self.assertEqual(self.run_in(root, 'notes.txt').returncode, 0)
        for name, text in {'empty list': 'protected_paths: []\n', 'missing': 'matrix_version: 1.0.0\n', 'null': 'protected_paths:\n', 'text': 'protected_paths: controls/\n', 'number inside': 'protected_paths: [controls/, 7]\n',
                           'blank inside': 'protected_paths: [controls/, " "]\n', 'not relative': 'protected_paths: [/controls/]\n', 'parent': 'protected_paths: [../controls/]\n', 'dot prefix': 'protected_paths: [./controls/]\n', 'double slash': 'protected_paths: [docs//]\n', 'control character': 'protected_paths: ["docs/\\0"]\n',
                           'not a mapping': '- controls/\n', 'empty file': '', 'bad syntax': 'protected_paths: [\n'}.items():
            with self.subTest(matrix=name):
                matrix.write_text(text, encoding='utf-8')
                run = self.run_in(root, 'notes.txt')
                self.assertEqual(run.returncode, 2, run.stderr); self.assertIn('failing closed', json.loads(run.stdout)['reason'])

    def test_a_failure_during_the_approval_check_blocks(self):
        root = self.isolated(); catalog = root / 'spec/control-catalog.yaml'; healthy = catalog.read_text(encoding='utf-8')
        record = Path(approval_record(root / 'ok.json', resources=['controls/README.md']))
        self.assertEqual(self.run_in(root, approval=record).returncode, 0)
        for name, text in {'duplicate key': healthy + 'catalog_version: 1.0.0\n', 'bad syntax': healthy + '  : [\n', 'empty': ''}.items():
            with self.subTest(catalog=name):
                catalog.write_text(text, encoding='utf-8')
                run = self.run_in(root, approval=record)
                self.assertEqual(run.returncode, 2, run.stderr); self.assertEqual(json.loads(run.stdout)['decision'], 'block')
        catalog.unlink()
        self.assertEqual(self.run_in(root, approval=record).returncode, 2)

    def test_the_block_survives_an_output_encoding_that_cannot_print_the_path(self):
        root = self.isolated('\u0645\u0634\u0631\u0648\u0639'); (root / 'platforms/enforcement-matrix.yaml').unlink()
        for encoding in ('ascii', 'cp1252', 'cp1256', 'utf-8'):
            with self.subTest(encoding=encoding):
                run = self.run_in(root, encoding=encoding)
                self.assertEqual(run.returncode, 2, run.stderr); self.assertEqual(json.loads(run.stdout)['decision'], 'block')

    def test_pre_commit_installed_as_documented_stops_a_commit(self):
        root = self.isolated('project with a space')
        command = next(line.strip() for line in self.load_module('pre-commit-vcgf.py').__doc__.splitlines() if line.strip().startswith('printf'))
        self.assertEqual(command.count('exec python '), 1)
        command = command.replace('exec python ', f'exec "{Path(sys.executable).as_posix()}" ')

        def git(*args):
            return subprocess.run(['git', '-c', 'user.name=t', '-c', 'user.email=t@example.test', '-c', 'commit.gpgsign=false', *args], cwd=root, capture_output=True, text=True, encoding='utf-8', env=ENV)
        for step in (('init', '-q'), ('add', '-A'), ('commit', '-q', '-m', 'base'), ('-c', 'alias.install=!' + command, 'install')):
            run = git(*step)
            self.assertEqual(run.returncode, 0, run.stderr)
        (root / 'controls').mkdir()
        (root / 'controls/new.md').write_text('x', encoding='utf-8')
        git('add', '-A')
        run = git('commit', '-q', '-m', 'protected')
        self.assertNotEqual(run.returncode, 0)
        self.assertIn('covering approval record', run.stdout + run.stderr)
        self.assertEqual(git('log', '--format=%s').stdout.split(), ['base'])

    def test_names_in_any_language_can_be_protected(self):
        checked = self.load_module('guard-governance-files.py').checked_paths
        for path in ('docs/\u0636\u0648\u0627\u0628\u0637/', 'docs/section\u00a0name/', 'docs/a b.md'):
            with self.subTest(path=path):
                self.assertEqual(checked([path]), [path])

    def test_the_validator_rejects_a_matrix_that_protects_too_little(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location('validate_enforcement_under_test', ROOT / 'scripts/validate-enforcement.py')
        sys.path.insert(0, str(ROOT / 'scripts')); validator = importlib.util.module_from_spec(spec); spec.loader.exec_module(validator)
        import yaml
        healthy = yaml.safe_load((ROOT / 'platforms/enforcement-matrix.yaml').read_text(encoding='utf-8'))['protected_paths']
        self.assertEqual(validator.protection_errors({'protected_paths': healthy}), [])
        self.assertEqual(validator.protection_errors({'protected_paths': healthy + ['docs/']}), [])
        for value in ([], None, 'controls/', [p for p in healthy if p != 'controls/']):
            with self.subTest(value=value):
                self.assertTrue(validator.protection_errors({'protected_paths': value}))

    def test_claude_code_example_blocks_when_the_guard_cannot_run(self):
        example = json.loads((ROOT / 'platforms/claude/hooks/settings.example.json').read_text(encoding='utf-8'))
        entries = example['hooks']['PreToolUse']
        self.assertTrue(all(h['onFailure'] == 'block' for e in entries for h in e['hooks']))
        matched = {tool for e in entries for tool in e['matcher'].split('|')}
        self.assertTrue({'Edit', 'Write', 'NotebookEdit', 'Bash', 'PowerShell'} <= matched)
        # The session can start in a subfolder, so the script is named from the project folder.
        self.assertTrue(all(h['args'] == ['${CLAUDE_PROJECT_DIR}/scripts/hooks/guard-governance-files.py'] for e in entries for h in e['hooks']))

    def test_traversal_into_protected_path_is_caught(self):
        code, _ = guard({'tool_name': 'Write', 'tool_input': {'file_path': 'docs/../controls/README.md'}})
        self.assertEqual(code, 2)

    def test_enforcement_matrix_validates_and_claims_nothing_unexercised(self):
        run = subprocess.run([sys.executable, '-B', str(ROOT / 'scripts/validate-enforcement.py')], capture_output=True, text=True, cwd=ROOT)
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        import yaml
        doc = yaml.safe_load((ROOT / 'platforms/enforcement-matrix.yaml').read_text(encoding='utf-8'))
        self.assertEqual(doc['adapters']['claude']['agent-hook'], 'configurable')
        self.assertTrue(all(a['platform-permissions'] != 'available' for a in doc['adapters'].values()))

    def test_pre_commit_hook_runs_fast_validators_on_this_tree(self):
        import shutil
        if not shutil.which('git') or subprocess.run(['git', 'rev-parse', '--git-dir'], cwd=ROOT, capture_output=True).returncode:
            self.skipTest('an extracted release archive has no staged files')
        run = subprocess.run([sys.executable, '-B', str(ROOT / 'scripts/hooks/pre-commit-vcgf.py')], capture_output=True, text=True, encoding='utf-8', env=ENV, cwd=ROOT)
        # with nothing staged the hook only runs the validators; a failure here is a real validator failure
        self.assertIn(run.returncode, (0, 1), run.stdout + run.stderr)
        if run.returncode == 1:
            self.assertIn('covering approval record', run.stdout)  # staged governance files in the developer's tree, not a validator failure


if __name__ == '__main__':
    unittest.main()
