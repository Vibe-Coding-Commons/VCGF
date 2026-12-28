# SPDX-FileCopyrightText: 2026 Eng. Hamada Sami
# SPDX-License-Identifier: Apache-2.0
# VCGF — Founder & Maintainer: Eng. Hamada Sami
"""Duplicate YAML keys are rejected at parse level, in validation and in every load that affects a decision (G25)."""
import ast
import contextlib
import copy
import fnmatch
import importlib.util
import io
import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import yaml

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / 'scripts')]


def tracked(*patterns):
    """Tracked files, or every file of an extracted release archive, which has no Git data."""
    listed = subprocess.run(['git', 'ls-files', '-z', *patterns], cwd=ROOT, capture_output=True).stdout if shutil.which('git') else b''
    names = [n for n in listed.decode('utf-8').split('\0') if n]
    if not names:
        import vcgf_lib
        names = [n for n in map(vcgf_lib.rel, vcgf_lib.all_files()) if any(fnmatch.fnmatch(n, p) for p in patterns)]
    assert names, patterns
    return [ROOT / n for n in names]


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

    def test_duplicate_in_an_ordered_map(self):
        self.reject('order: !!omap\n- a: 1\n- b: 2\n- a: 3\n', 2, 4, 'a')
        self.reject('!!omap\n- a: {k: 1,\n    k: 2}\n', 2, 3, 'k')

    def test_keys_that_collapse_in_a_python_mapping(self):
        self.reject('1: a\n0x1: b\n', 1, 2, 1)
        self.reject('yes: a\ntrue: b\n', 1, 2, True)
        self.reject('.nan: a\n.NaN: b\n', 1, 2, float('nan'))

    def test_distinct_keys_and_valid_documents_load_unchanged(self):
        from runtime import strict_yaml
        for text in ('"1": a\n1: b\n', 'a: {x: 1}\nb: {x: 1}\n', '- {k: 1}\n- {k: 1}\n', '', 'a: [1, 2]\n'):
            self.assertEqual(strict_yaml.load(text, 't'), yaml.safe_load(text))

    def test_merge_policy(self):
        from runtime import strict_yaml
        text = 'base: &b {x: 1, y: 2}\nchild:\n  <<: *b\n  x: 9\n'
        self.assertEqual(strict_yaml.load(text, 't')['child'], {'x': 9, 'y': 2})
        self.reject('a: &a {x: 1}\nb: &b {y: 1}\nc:\n  <<: *a\n  <<: *b\n', 4, 5, '<<')

    def test_value_keys_are_compared_as_the_text_they_become(self):
        # PyYAML turns a key with the YAML value tag into plain text only while it builds the mapping.
        self.reject('=: a\n=: b\n', 1, 2, '=')
        self.reject('required_controls: [A]\n!!value required_controls: []\n', 1, 2, 'required_controls')
        self.reject('!!value a: 1\n!!str a: 2\n', 1, 2, 'a')
        from runtime import strict_yaml
        self.assertEqual(strict_yaml.load('=: a\nb: 1\n', 't'), {'=': 'a', 'b': 1})

    def test_a_literal_key_is_not_the_merge_directive(self):
        from runtime import strict_yaml
        text = 'base: &b {x: 1}\nchild: {<<: *b, "<<": literal}\n'
        self.assertEqual(strict_yaml.load(text, 't'), yaml.safe_load(text))
        self.reject('child:\n  "<<": a\n  "<<": b\n', 2, 3, '<<')

    def test_a_key_repeated_through_an_alias_is_named_as_an_alias(self):
        from runtime import strict_yaml
        # text: (where the message puts the second key, where it puts the first)
        cases = {
            'v: &k name\nm:\n  name: 1\n  *k : 2\n': ('an alias of line 1, column 4', 'line 3, column 3'),
            'm:\n  &k name: 1\n  *k : 2\n': ('an alias of line 2, column 3', 'line 2, column 3'),
            'm:\n  v: &k name\n  name: 1\n  *k : 2\n': ('an alias of line 2, column 6', 'line 3, column 3'),
            'v: &k name\nm:\n  *k : 1\n  name: 2\n': ('line 4, column 3', 'an alias of line 1, column 4'),
            'v: &k name\nm: {a: *k, b: *k, name: 1, *k : 2}\n': ('an alias of line 1, column 4', 'line 2, column 19'),
        }
        for text, (second, first) in cases.items():
            with self.subTest(text=text), self.assertRaises(strict_yaml.DuplicateKeyError) as caught:
                strict_yaml.load(text, 't')
            self.assertEqual(str(caught.exception), f"t: duplicate key 'name' at {second}; first defined at {first}")

    def test_duplicates_in_shared_and_cyclic_nodes(self):
        from runtime import strict_yaml
        self.reject('a: &x {k: 1, k: 2}\nb: *x\n', 1, 1, 'k')
        data = strict_yaml.load('&r\nself: *r\nn: 1\n', 't')
        self.assertIs(data['self'], data)

    def test_the_check_does_not_lower_the_nesting_limit(self):
        from runtime import strict_yaml
        def deepest(load):
            low, high = 1, 1000
            while low < high:
                middle = (low + high + 1) // 2
                try:
                    load(''.join(' ' * i + 'k:\n' for i in range(middle)) + ' ' * middle + 'v: 1\n')
                    low = middle
                except RecursionError:
                    high = middle - 1
            return low
        self.assertGreaterEqual(deepest(strict_yaml.load), deepest(yaml.safe_load) - 3)

    def test_unusual_documents_match_the_plain_loader(self):
        from runtime import strict_yaml
        def outcome(load, text):
            try:
                return repr(load(text))
            except yaml.YAMLError as exc:
                return type(exc).__name__
        for text in ('? [a, b]\n: 1\n', '? {a: 1}\n: 1\n', '!unknown a: 1\n', '!!set {a, b}\n', '!!omap [a: 1, b: 2]\n', '!!omap [a, b]\n', '!!omap {a: 1}\n', '!!pairs [a: 1, a: 2]\n', '- a: 1\n- a: 2\n', '!!binary YQ==: 1\na: 2\n', '--- a\n--- b\n',
                     '2026-01-01: a\n"2026-01-01": b\n', '!!value [a]: 1\n', '\ufeffa: 1\n', '~: 1\n"": 2\n'):
            with self.subTest(text=text):
                self.assertEqual(outcome(strict_yaml.load, text), outcome(yaml.safe_load, text))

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
        # Read the syntax tree: an alias, a from-import, load_all or a loader class would escape a text search.
        users = {}
        for path in tracked('runtime/*.py', 'scripts/*.py'):
            names, used = set(), set()
            tree = ast.parse(path.read_text(encoding='utf-8'))
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    names |= {a.asname or a.name.split('.')[0] for a in node.names if a.name.split('.')[0] == 'yaml'}
                elif isinstance(node, ast.ImportFrom) and node.level == 0 and (node.module or '').split('.')[0] == 'yaml':
                    used |= {f'from yaml import {a.name}' for a in node.names}
            attributes = [n for n in ast.walk(tree) if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name) and n.value.id in names]
            used |= {n.attr for n in attributes}
            direct = {id(n.value) for n in attributes}
            used |= {f'the module {n.id} itself' for n in ast.walk(tree) if isinstance(n, ast.Name) and n.id in names and id(n) not in direct}
            if used:
                users[path.relative_to(ROOT).as_posix()] = used
        self.assertEqual(users.pop('runtime/strict_yaml.py') - {'YAMLError', 'SafeLoader', 'constructor', 'nodes'}, set())
        self.assertEqual(users, {'scripts/generate-control-catalog.py': {'safe_dump'}})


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

    def test_registry_through_its_public_entry_point(self):
        from runtime import registry
        self.copy('spec', 'runtime', 'capabilities', 'profiles', 'controls', 'packs', 'docs/references')
        self.addCleanup(registry._CACHE.pop, str(self.tmp), None)
        registry.build_registry(self.tmp)
        self.duplicate('spec/applicability-matrix.yaml')
        self.refused(lambda: registry.build_registry(self.tmp))

    def test_evidence_profile(self):
        from runtime import evidence
        record = json.loads((ROOT / 'tests/fixtures/v1.1/evidence.json').read_text(encoding='utf-8'))['record']
        record = copy.deepcopy(record)
        record['scope']['kind'] = 'project'
        self.copy('profiles')
        with patch.object(evidence, 'ROOT', self.tmp):
            evidence.evaluate(record, self.tmp, {})
            self.duplicate(f'profiles/{record["profile"]}/profile.yaml')
            self.refused(lambda: evidence.evaluate(record, self.tmp, {}))

    def test_yaml_validator_command(self):
        spec = importlib.util.spec_from_file_location('validate_yaml_under_test', ROOT / 'scripts/validate-yaml.py')
        validator = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(validator)
        from vcgf_lib import ValidationError
        template = self.tmp / '.github/ISSUE_TEMPLATE/bug.md'
        template.parent.mkdir(parents=True)
        plain, page = self.tmp / 'x.yaml', '---\nname: A\nabout: B\n---\nbody\n'

        def run(text, front):
            plain.write_text(text, encoding='utf-8')
            template.write_text(front, encoding='utf-8', newline='\n')
            with patch.object(validator, 'ROOT', self.tmp), patch.object(validator, 'rel', str), patch.object(validator, 'all_files', lambda: [plain]), \
                    patch.object(validator, 'control_files', lambda: []), contextlib.redirect_stdout(io.StringIO()):
                try:
                    validator.main()
                    return ''
                except ValidationError as exc:
                    return str(exc)
        self.assertEqual(run('a: 1\n', page), '')
        self.assertIn('duplicate key', run('a: 1\na: 1\n', page))
        self.assertIn('duplicate key', run('a: 1\n', page.replace('about: B', 'about: B\nname: C')))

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
            sys.stdin, sys.argv = io.TextIOWrapper(io.BytesIO(call.encode('utf-8')), encoding='utf-8'), ['guard']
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
