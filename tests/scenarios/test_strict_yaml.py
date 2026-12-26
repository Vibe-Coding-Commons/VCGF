# SPDX-FileCopyrightText: 2026 Eng. Hamada Sami
# SPDX-License-Identifier: Apache-2.0
# VCGF — Founder & Maintainer: Eng. Hamada Sami
"""Duplicate YAML keys are rejected at parse level, in validation and in every load that affects a decision (G25)."""
import contextlib
import importlib.util
import io
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / 'scripts')]


def tracked(*patterns):
    names = subprocess.run(['git', 'ls-files', '-z', *patterns], cwd=ROOT, capture_output=True, check=True).stdout.decode('utf-8')
    return [ROOT / n for n in names.split('\0') if n]


class StrictLoaderTests(unittest.TestCase):
    def reject(self, text, first, second, key):
        from runtime import strict_yaml
        with self.assertRaises(strict_yaml.DuplicateKeyError) as caught:
            strict_yaml.load(text, 'sample.yaml')
        message = str(caught.exception)
        for part in ('sample.yaml', repr(key), f'line {first},', f'line {second},'):
            self.assertIn(part, message)

    def test_identical_duplicate_at_top_level(self):
        self.reject('a: 1\nb: 2\na: 1\n', 1, 3, 'a')

    def test_different_duplicate_at_top_level(self):
        self.reject('a: 1\nb: 2\na: 9\n', 1, 3, 'a')

    def test_duplicate_inside_a_nested_mapping(self):
        self.reject('controls:\n  X-1:\n    why: one\n  X-2: {}\n  X-1:\n    why: two\n', 2, 5, 'X-1')

    def test_duplicate_inside_a_sequence_item(self):
        self.reject('items:\n- id: 1\n  id: 2\n', 2, 3, 'id')

    def test_keys_that_collapse_in_a_python_mapping(self):
        self.reject('1: a\n0x1: b\n', 1, 2, 1)
        self.reject('yes: a\ntrue: b\n', 1, 2, True)

    def test_distinct_keys_and_valid_documents_load_unchanged(self):
        from runtime import strict_yaml
        for text in ('"1": a\n1: b\n', 'a: {x: 1}\nb: {x: 1}\n', '- {k: 1}\n- {k: 1}\n', '', 'a: [1, 2]\n'):
            self.assertEqual(strict_yaml.load(text, 't'), yaml.safe_load(text))

    def test_merge_policy(self):
        from runtime import strict_yaml
        text = 'base: &b {x: 1, y: 2}\nchild:\n  <<: *b\n  x: 9\n'
        self.assertEqual(strict_yaml.load(text, 't')['child'], {'x': 9, 'y': 2})
        self.reject('a: &a {x: 1}\nb: &b {y: 1}\nc:\n  <<: *a\n  <<: *b\n', 4, 5, '<<')

    def test_error_is_caught_by_existing_handlers(self):
        from runtime import strict_yaml
        self.assertTrue(issubclass(strict_yaml.DuplicateKeyError, ValueError))
        self.assertTrue(issubclass(strict_yaml.DuplicateKeyError, yaml.YAMLError))


class RepositoryTests(unittest.TestCase):
    def test_no_tracked_yaml_has_a_duplicate_key(self):
        from runtime import strict_yaml
        problems = []
        for path in tracked('*.yaml', '*.yml', '*.cff'):
            try:
                strict_yaml.load_file(path)
            except strict_yaml.DuplicateKeyError as exc:
                problems.append(str(exc))
        self.assertEqual(problems, [])

    def test_runtime_and_scripts_use_the_strict_loader_only(self):
        loose = [f'{p.relative_to(ROOT).as_posix()}:{n}' for p in tracked('runtime/*.py', 'scripts/*.py') if p.name != 'strict_yaml.py'
                 for n, line in enumerate(p.read_text(encoding='utf-8').splitlines(), 1) if re.search(r'\byaml\.(safe_|full_|unsafe_)?load\b', line)]
        self.assertEqual(loose, [])


class DecisionLoadTests(unittest.TestCase):
    """A duplicate key stops the decision instead of silently keeping the last definition."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def copy(self, *names):
        for name in names:
            source, target = ROOT / name, self.tmp / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copytree(source, target) if source.is_dir() else shutil.copyfile(source, target)

    def duplicate(self, name):
        """Repeat the last top-level block of a file: the same content twice."""
        path = self.tmp / name
        text = path.read_text(encoding='utf-8')
        start = [m.start() for m in re.finditer(r'^[A-Za-z_][\w-]*:', text, re.M)][-1]
        path.write_text(text.rstrip('\n') + '\n' + text[start:], encoding='utf-8', newline='\n')

    def refused(self, action):
        from runtime import strict_yaml
        with self.assertRaises(strict_yaml.DuplicateKeyError):
            action()

    def test_registry(self):
        from runtime.registry import _build
        self.copy('spec', 'runtime', 'capabilities', 'profiles', 'controls', 'packs', 'docs/references')
        _build(self.tmp)
        for name in ('spec/applicability-matrix.yaml', 'spec/control-catalog.yaml', 'runtime/routing-policy.yaml', 'runtime/pack-map.yaml',
                     'profiles/baseline/profile.yaml', 'capabilities/api.yaml'):
            with self.subTest(file=name):
                original = (self.tmp / name).read_bytes()
                self.duplicate(name)
                self.refused(lambda: _build(self.tmp))
                (self.tmp / name).write_bytes(original)

    def test_compliance_profile(self):
        from runtime.compliance import applicable_controls
        self.copy('profiles')
        self.assertTrue(applicable_controls(profile='baseline', root=self.tmp)[0])
        self.duplicate('profiles/baseline/profile.yaml')
        self.refused(lambda: applicable_controls(profile='baseline', root=self.tmp))

    def test_acceptance_index_and_ui_bindings(self):
        from runtime.acceptance import acceptance_index
        from runtime.ui_select import bindings
        self.copy('spec/acceptance', 'docs/quality/v1.4/self-acceptance-results.json', 'runtime/ui-bindings.yaml')
        self.assertTrue(acceptance_index(self.tmp) and bindings(self.tmp))
        self.duplicate('spec/acceptance/api.yaml')
        self.duplicate('runtime/ui-bindings.yaml')
        self.refused(lambda: acceptance_index(self.tmp))
        self.refused(lambda: bindings(self.tmp))

    def test_contract_catalog_and_adaptive_catalog(self):
        from runtime.adaptive.common import load_catalog
        from runtime.contracts import _known_controls
        self.copy('packs/ux/catalog.yaml')
        self.assertTrue(load_catalog(self.tmp / 'packs/ux/catalog.yaml'))
        self.duplicate('packs/ux/catalog.yaml')
        self.refused(lambda: load_catalog(self.tmp / 'packs/ux/catalog.yaml'))
        self.refused(lambda: _known_controls(b'controls:\n- id: A\ncontrols:\n- id: B\n'))

    def test_validator_library(self):
        import vcgf_lib
        path = self.tmp / 'x.yaml'
        path.write_text('a: 1\na: 1\n', encoding='utf-8')
        self.refused(lambda: vcgf_lib.load_yaml(path))
        page = self.tmp / 'x.md'
        page.write_text('---\nid: A\nid: B\n---\nbody\n', encoding='utf-8')
        self.refused(lambda: vcgf_lib.parse_frontmatter(page))

    def test_guard_hook_blocks_when_its_matrix_cannot_be_trusted(self):
        spec = importlib.util.spec_from_file_location('guard_under_test', ROOT / 'scripts/hooks/guard-governance-files.py')
        guard = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(guard)
        self.copy('platforms/enforcement-matrix.yaml')
        guard.ROOT = self.tmp
        call = '{"tool_name": "Write", "tool_input": {"file_path": "notes.txt"}}'

        def run():
            out, stdin, argv = io.StringIO(), sys.stdin, sys.argv
            sys.stdin, sys.argv = io.StringIO(call), ['guard']
            try:
                with contextlib.redirect_stdout(out):
                    return guard.main(), out.getvalue()
            finally:
                sys.stdin, sys.argv = stdin, argv
        self.assertEqual(run()[0], 0)
        self.duplicate('platforms/enforcement-matrix.yaml')
        code, printed = run()
        self.assertEqual(code, 2)
        self.assertIn('failing closed', printed)
        (self.tmp / 'platforms/enforcement-matrix.yaml').unlink()
        self.assertEqual(run()[0], 2)


if __name__ == '__main__':
    unittest.main()
