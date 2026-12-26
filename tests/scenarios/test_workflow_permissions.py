# SPDX-FileCopyrightText: 2026 Eng. Hamada Sami
# SPDX-License-Identifier: Apache-2.0
# VCGF — Founder & Maintainer: Eng. Hamada Sami
"""Workflow tokens are read-only by default; each write permission sits on the one job that needs it (G29)."""
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
READ_ONLY = {'contents': 'read'}
# release.yml has a single job, which creates the draft release.
WORKFLOW_LEVEL = {'release.yml': {'contents': 'write'}}
JOB_LEVEL = {('supply-chain.yml', 'codeql'): {'contents': 'read', 'security-events': 'write'}}


class WorkflowPermissionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.workflows = {p.name: yaml.safe_load(p.read_text(encoding='utf-8')) for p in sorted((ROOT / '.github/workflows').glob('*.yml'))}

    def test_workflow_level_permissions(self):
        self.assertTrue(self.workflows)
        for name, workflow in self.workflows.items():
            with self.subTest(workflow=name):
                self.assertEqual(workflow.get('permissions'), WORKFLOW_LEVEL.get(name, READ_ONLY))

    def test_job_level_permissions(self):
        declared = {(name, job): body['permissions'] for name, workflow in self.workflows.items()
                    for job, body in workflow['jobs'].items() if 'permissions' in body}
        self.assertEqual(declared, JOB_LEVEL)

    def test_only_the_analysis_job_uploads_security_events(self):
        jobs = self.workflows['supply-chain.yml']['jobs']
        uses = {job: [step.get('uses', '') for step in body['steps']] for job, body in jobs.items()}
        self.assertTrue(any(u.startswith('github/codeql-action/analyze@') for u in uses['codeql']))
        self.assertFalse(any('codeql-action' in u or 'upload-sarif' in u for u in uses['dependencies']))


if __name__ == '__main__':
    unittest.main()
