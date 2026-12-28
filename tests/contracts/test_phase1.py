# SPDX-FileCopyrightText: 2026 Eng. Hamada Sami
# SPDX-License-Identifier: Apache-2.0
# VCGF — Founder & Maintainer: Eng. Hamada Sami
"""Synthetic contract tests, not platform or application security verification."""
import copy
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from runtime.contracts import NAMES, validate_contract, load_schemas, _offline_only


def fixture(name):
    return json.loads((ROOT / "tests/fixtures/v1.1" / (name + ".json")).read_text())["record"]


def put(path, value):
    def mutate(record):
        at = record
        for key in path[:-1]:
            at = at[key]
        at[path[-1]] = value
    return mutate


def delete(path):
    def mutate(record):
        at = record
        for key in path[:-1]:
            at = at[key]
        del at[path[-1]]
    return mutate


class ContractTests(unittest.TestCase):
    def test_all_local_schemas_are_valid(self):
        docs, _ = load_schemas()
        self.assertEqual(set(docs), set(NAMES) | {"common"})

    def test_remote_schema_resolution_is_denied(self):
        with self.assertRaises(ValueError):
            _offline_only("https://untrusted.example/schema")

    def test_unknown_contract_name_rejected(self):
        self.assertTrue(validate_contract("../../other", {}))

    def test_context_arbitrary_fact_data_not_interpreted_as_controls(self):
        record = fixture("context")
        record["facts"][0]["value"] = {"control_id": "customer-business-field"}
        self.assertEqual(validate_contract("context", record), [])

    def test_lowercase_rfc3339_is_accepted(self):
        record = fixture("approval")
        record["issued_at"] = record["issued_at"].lower()
        self.assertEqual(validate_contract("approval", record), [])

    def test_blocked_route_preserves_missing_context(self):
        record = fixture("route-result")
        record.update(decision="blocked", loaded_control_ids=[], blockers=["Context unavailable"])
        self.assertEqual(validate_contract("route-result", record), [])

    def test_unknown_fact_is_not_false(self):
        record = fixture("context")
        record["facts"][0].update(state="unknown", value=None, reason="Inspection needed")
        self.assertEqual(validate_contract("context", record), [])

    def test_unknown_evidence_not_claimed_as_pass(self):
        record = fixture("evidence")
        record["controls"][0].update(applicability="unknown", implementation="unknown",
                                     verification="not_run", evidence_refs=[], reason="Not inspected")
        self.assertEqual(validate_contract("evidence", record), [])

    def test_na_reasoned_record_can_be_archived(self):
        record = fixture("evidence")
        record["controls"][0].update(applicability="not_applicable", support="not_applicable",
                                     verification="not_run", evidence_refs=[], reason="Synthetic N/A")
        self.assertEqual(validate_contract("evidence", record), [])

    def test_commands_are_data_not_executed(self):
        record = fixture("evidence")
        record["artifacts"][0]["test"]["command"] = "FORBIDDEN command text"
        with patch("subprocess.run", side_effect=AssertionError("No execution allowed")):
            self.assertEqual(validate_contract("evidence", record), [])

    def test_current_time_authority_is_not_claimed(self):
        # A historical record remains serializable; no permission to act follows.
        record = fixture("approval")
        for key in ["issued_at", "expires_at", "decision_at"]:
            record[key] = record[key].replace("2026", "2020")
        self.assertEqual(validate_contract("approval", record), [])

    def test_no_automatic_project_conformance_inference(self):
        record = fixture("evidence")
        record["scope"]["kind"] = "project"
        self.assertEqual(validate_contract("evidence", record), [])
        self.assertNotIn("conformant", record)
        # Completeness against Profile and evidence truth is a future gate.

    def test_cli_exit_codes_and_no_writes(self):
        with tempfile.TemporaryDirectory() as directory:
            p = Path(directory) / "record.json"
            p.write_text(json.dumps(fixture("capability")))
            before = p.read_bytes()
            run = subprocess.run([sys.executable, "-B", str(ROOT / "scripts/validate-contracts.py"),
                                  "capability", str(p)], text=True, capture_output=True)
            self.assertEqual(run.returncode, 0, run.stderr)
            self.assertEqual(json.loads(run.stdout)["claim"], "structural_and_local_coherence_only")
            self.assertEqual(p.read_bytes(), before)
            p.write_text('{"contract_version":"1.1.0"}')
            run = subprocess.run([sys.executable, "-B", str(ROOT / "scripts/validate-contracts.py"),
                                  "capability", str(p)], text=True, capture_output=True)
            self.assertEqual(run.returncode, 1, run.stderr)
            p.write_text('{malformed')
            run = subprocess.run([sys.executable, "-B", str(ROOT / "scripts/validate-contracts.py"),
                                  "capability", str(p)], text=True, capture_output=True)
            self.assertEqual(run.returncode, 2, run.stderr)


NEGATIVE = [
    ("capability", "unknown_control", put(["control_ids"], ["VCGF-IAM-" + "999"])),
    ("capability", "missing_condition", put(["dependencies", 0, "relation"], "requires_when")),
    ("capability", "empty_any_of", put(["dependencies", 0], {"relation": "any_of", "targets": [], "reason": "Alternatives"})),
    ("capability", "unknown_relation", put(["dependencies", 0, "relation"], "exec")),
    ("capability", "nondeclarative_operator", put(["applicability", "conditions"], [{"fact": "auth", "operator": "eval", "value": "code"}])),
    ("capability", "condition_missing_value", put(["applicability", "conditions"], [{"fact": "auth", "operator": "equals"}])),
    ("capability", "exists_with_value", put(["applicability", "conditions"], [{"fact": "auth", "operator": "exists", "value": True}])),
    ("capability", "plural_requires", put(["dependencies", 0, "targets"], ["audit", "email"])),
    ("preferences", "code_conventions_changed", put(["code_language_behavior"], "translate_identifiers")),
    ("preferences", "invalid_language", put(["interaction_language"], "made-up")),
    ("preferences", "invalid_timestamp", put(["updated_at"], "not-a-date")),
    ("preferences", "impossible_calendar_date", put(["updated_at"], "2026-02-30T12:00:00Z")),
    ("preferences", "timezone_required", put(["updated_at"], "2026-10-03T12:00:00")),
    ("preferences", "invalid_timezone_offset", put(["updated_at"], "2026-10-03T12:00:00+25:00")),
    ("context", "unknown_has_invented_value", put(["facts", 0, "state"], "unknown")),
    ("context", "known_null", put(["facts", 0, "value"], None)),
    ("context", "missing_provenance", delete(["facts", 0, "source"])),
    ("context", "invalid_hash", put(["facts", 0, "source", "content_sha256"], "wrong")),
    ("context", "reversed_expiry", put(["facts", 0, "expires_at"], "2020-01-01T00:00:00Z")),
    ("context", "duplicate_fact", lambda r: r["facts"].append(copy.deepcopy(r["facts"][0]))),
    ("context", "secret_handoff", put(["handoff", "secrets_included"], True)),
    ("route-result", "missing_selected_load", put(["loaded_control_ids"], [])),
    ("route-result", "unselected_loaded", put(["loaded_control_ids"], ["VCGF-GOV-002"])),
    ("route-result", "excluded_selected", put(["excluded"], [{"control_id": "VCGF-GOV-001", "reason": "Wrong exclusion"}])),
    ("route-result", "unexplained_selection", put(["reasons"], [])),
    ("route-result", "unavailable_zero", put(["budget", "cost_tokens"], 0)),
    ("route-result", "estimated_null", put(["budget", "measurement"], "estimated")),
    ("route-result", "uninspected_ready", put(["inspection", "completed"], False)),
    ("route-result", "proposed_profile_ready", put(["profile_selection"], "proposed")),
    ("route-result", "high_without_approval", put(["risk"], "HIGH")),
    ("route-result", "empty_blocked_reason", put(["decision"], "blocked")),
    ("route-result", "over_budget", lambda r: r["budget"].update(measurement="estimated", cost_tokens=3000)),
    ("approval", "reversed_validity", put(["expires_at"], "2020-01-01T00:00:00Z")),
    ("approval", "self_approval", put(["decision_by", "subject"], "fixture-agent")),
    ("approval", "unknown_environment", put(["environment"], "unknown")),
    ("approval", "missing_authority_evidence", delete(["decision_by", "authority_evidence"])),
    ("approval", "missing_scope_digest", delete(["action_sha256"])),
    ("approval", "decision_after_expiry", put(["decision_at"], "2027-01-01T00:00:00Z")),
    ("evidence", "empty_controls", put(["controls"], [])),
    ("evidence", "empty_required_set", put(["required_control_ids"], [])),
    ("evidence", "unknown_pass_control", put(["controls", 0, "control_id"], "VCGF-IAM-" + "999")),
    ("evidence", "passed_without_evidence", put(["controls", 0, "evidence_refs"], [])),
    ("evidence", "empty_exception", put(["exceptions"], [{}])),
    ("evidence", "invalid_date", put(["created_at"], "not-a-date")),
    ("evidence", "missing_artifact", put(["controls", 0, "evidence_refs"], ["missing"])),
    ("evidence", "declared_missing_control", put(["required_control_ids"], ["VCGF-GOV-001", "VCGF-GOV-002"])),
    ("evidence", "na_without_reason", lambda r: r["controls"][0].update(applicability="not_applicable", support="not_applicable", verification="not_run")),
    ("evidence", "unsupported_pass", put(["controls", 0, "support"], "unsupported")),
    ("evidence", "not_implemented_pass", put(["controls", 0, "implementation"], "not_implemented")),
    ("evidence", "contradictory_exit", put(["artifacts", 0, "test", "exit_code"], 1)),
    ("evidence", "future_artifact", put(["artifacts", 0, "created_at"], "2027-01-01T00:00:00Z")),
    ("evidence", "secret_flag", put(["privacy", "secrets_included"], True)),
    ("evidence", "duplicate_control", lambda r: r["controls"].append(dict(r["controls"][0], reason="duplicate"))),
    ("evidence", "unresolved_exception", put(["controls", 0, "exception_ref"], "absent")),
    ("evidence", "extra_conformance_claim", put(["conformant"], True)),
    ("adapter-capabilities", "behavioral_as_technical", lambda r: r["capabilities"][0].update(support="behavioral", mechanism="technical")),
    ("adapter-capabilities", "passed_without_test", put(["capabilities", 0, "verification"], "passed")),
    ("adapter-capabilities", "stable_untested", put(["maturity"], "stable")),
    ("adapter-capabilities", "native_as_external", put(["capabilities", 0, "support"], "native")),
]


def negative_test(name, mutation):
    def test(self):
        record = fixture(name)
        mutation(record)
        self.assertTrue(validate_contract(name, record), f"Expected rejection of {record}")
    return test


for name, label, mutation in NEGATIVE:
    setattr(ContractTests, "test_reject_" + name.replace("-", "_") + "_" + label,
            negative_test(name, mutation))

for name in sorted(NAMES):
    def positive(self, name=name):
        self.assertEqual(validate_contract(name, fixture(name)), [])
    setattr(ContractTests, "test_accept_" + name.replace("-", "_"), positive)
    setattr(ContractTests, "test_reject_version_" + name.replace("-", "_"),
            negative_test(name, put(["contract_version"], "1.0.0")))
    setattr(ContractTests, "test_reject_unknown_field_" + name.replace("-", "_"),
            negative_test(name, put(["unapproved_extension"], True)))


# Text digest (LF) of the baseline and of every record that later records build on. They are closed: a later change to an
# original file needs an entry in the current record, never an edit to one of these.
CLOSED_RECORDS = {
    "tests/fixtures/v1.0/baseline-hashes.json": "15e719086c102457afe85d362faea51f960aeb0a008ffeedbc4474ded4c5f3f0",
    "docs/project-history/v1.1.0/documentation-approval.json": "e9c1f112575ef6c1d48c41fc7d7da51dfd84f025bcd314cbf82742e592c5022c",
    "docs/quality/v1.2/baseline-compatibility-v1.2.json": "3d93275036f4f216b51115dbcde4d83cb3f59d79e421862f5fffe91a23a7d5fb",
    "docs/quality/v1.3/baseline-compatibility-v1.3.json": "3bba88479399cfeec5df803a6c7228de9a946bb1efd4256b315b47f0c44c7c0a",
    "docs/quality/v1.3/baseline-compatibility-v1.3.1.json": "7bdec170b0cf63a6d25e06aa293e44b177850e9d0776c2a13af2a97b95679b77",
    "docs/quality/v1.4/baseline-compatibility-v1.4.json": "a64b1bfedb4c72e216cb9f0bfedaa6f3c73cca363612b0b728715367288ac352",
    "docs/quality/v1.4/baseline-compatibility-v1.4.0-strategy-r4.0.2.json": "ea89ee594fc33b1fda708267f48fd84238511e68df3e0dc54689ae86f72d2291",
    "docs/quality/v1.4/baseline-compatibility-v1.4.1.json": "1cf75005757f6d138552e01f3bf07d76abbb68dd73f829553ff2ee4116b24bc7",
}


def changes_digest(changes):
    """What the owner approves: the exact list of files, their digests and the reasons."""
    return hashlib.sha256(json.dumps(changes, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()


class CompatibilityTests(unittest.TestCase):
    def test_closed_records_are_not_edited(self):
        for name, digest in CLOSED_RECORDS.items():
            with self.subTest(record=name):
                self.assertEqual(hashlib.sha256((ROOT / name).read_bytes().replace(b"\r\n", b"\n")).hexdigest(), digest)

    def test_every_earlier_record_is_closed(self):
        records = {p.relative_to(ROOT).as_posix() for p in (ROOT / "docs/quality").rglob("baseline-compatibility-*.json")}
        self.assertEqual(records - set(CLOSED_RECORDS), {"docs/quality/v1.4/baseline-compatibility-v1.4.2.json"})

    def test_baseline_preserved_except_approved_documentation(self):
        snapshot = json.loads((ROOT / "tests/fixtures/v1.0/baseline-hashes.json").read_text())["files"]
        self.assertEqual(len(snapshot), 383)
        approval = json.loads((ROOT / "docs/project-history/v1.1.0/documentation-approval.json").read_text())
        allowed = approval["allowed_original_documentation_changes"]
        self.assertEqual(set(allowed), {"README.md", "README.ar.md", "CHANGELOG.md"})

        # Release compatibility records are cumulative and immutable. v1.3 adds a
        # narrow delta over the independently pinned v1.2 record; it never rewrites
        # the v1.0 snapshot or the v1.1/v1.2 approvals.
        v12 = json.loads((ROOT / "docs/quality/v1.2/baseline-compatibility-v1.2.json").read_text())
        v12_files = v12["allowed_original_file_changes"]
        v12_paths = {
            "README.md", "README.ar.md", "CHANGELOG.md",
            "VERSION", "VCGF-MANIFEST.yaml", "CITATION.cff",
            "scripts/validate-version.py", "scripts/generate-control-catalog.py",
            "FILE-MANIFEST.md", "REPOSITORY-TREE.md", "spec/control-catalog.yaml",
            "scripts/validate-repository-structure.py", "scripts/generate-file-manifest.py",
            "scripts/vcgf_lib.py", "scripts/generate-repository-tree.py",
        }
        self.assertEqual(v12["candidate_version"], "1.2.0")
        self.assertEqual(v12["review_status"], "PENDING_INDEPENDENT_REVIEW")
        self.assertEqual(set(v12_files), v12_paths)

        v13 = json.loads((ROOT / "docs/quality/v1.3/baseline-compatibility-v1.3.json").read_text())
        v13_files = v13["allowed_original_file_changes"]
        v13_paths = {
            ".gitattributes", "README.md", "README.ar.md", "CHANGELOG.md",
            "VERSION", "VCGF-MANIFEST.yaml", "CITATION.cff",
            "FILE-MANIFEST.md", "REPOSITORY-TREE.md", "spec/control-catalog.yaml",
            "scripts/validate-attribution.py",
        }
        self.assertEqual(v13["candidate_version"], "1.3.0")
        self.assertEqual(v13["inherits"], "docs/quality/v1.2/baseline-compatibility-v1.2.json")
        self.assertEqual(v13["review_status"], "PENDING_INDEPENDENT_REVIEW")
        self.assertEqual(set(v13_files), v13_paths)

        # v1.3.1 is a locally prepared hardening candidate: a further cumulative delta.
        # It inherits v1.3, never rewrites earlier records, and is not a publication.
        v131 = json.loads((ROOT / "docs/quality/v1.3/baseline-compatibility-v1.3.1.json").read_text(encoding="utf-8"))
        v131_files = v131["allowed_original_file_changes"]
        self.assertEqual(v131["candidate_version"], "1.3.1")
        self.assertEqual(v131["inherits"], "docs/quality/v1.3/baseline-compatibility-v1.3.json")
        self.assertEqual(v131["review_status"], "PENDING_INDEPENDENT_REVIEW")
        self.assertTrue(v131_files, "v1.3.1 record must list its changed original files")

        # v1.4 is the locally developed Phase 1 architecture and governance delta (develop/v1.4.0).
        # It inherits v1.3.1, never rewrites earlier records, and is neither a release nor a publication.
        v14 = json.loads((ROOT / "docs/quality/v1.4/baseline-compatibility-v1.4.json").read_text(encoding="utf-8"))
        v14_files = v14["allowed_original_file_changes"]
        self.assertEqual(v14["candidate_version"], "1.4.0")
        self.assertEqual(v14["inherits"], "docs/quality/v1.3/baseline-compatibility-v1.3.1.json")
        self.assertEqual(v14["review_status"], "PENDING_INDEPENDENT_REVIEW")
        self.assertTrue(v14_files, "v1.4 record must list its changed original files")

        # Documentation-only addition after v1.4.0: strategy Revision 4.0.2. It inherits v1.4, never rewrites
        # earlier records, may change the two generated listings only, and counts only once the owner approved it.
        strategy = json.loads((ROOT / "docs/quality/v1.4/baseline-compatibility-v1.4.0-strategy-r4.0.2.json").read_text(encoding="utf-8"))
        strategy_files = strategy["allowed_original_file_changes"]
        self.assertEqual(strategy["candidate_version"], "1.4.0")
        self.assertEqual(strategy["inherits"], "docs/quality/v1.4/baseline-compatibility-v1.4.json")
        self.assertEqual(strategy["review_status"], "PENDING_INDEPENDENT_REVIEW")
        self.assertEqual(set(strategy_files), {"FILE-MANIFEST.md", "REPOSITORY-TREE.md"})
        approval_record = strategy["owner_approval"]
        self.assertEqual(approval_record["status"], "APPROVED", "the owner has not approved the r4.0.2 compatibility record")
        for field in ("approved_by", "approved_at", "reference"):
            self.assertTrue(approval_record[field], f"owner approval needs {field}")

        # v1.4.1 patch (duplicate YAML keys, workflow permission). It inherits the strategy record, never rewrites
        # earlier records, changes no control or schema, and counts only once the owner approved it.
        v141 = json.loads((ROOT / "docs/quality/v1.4/baseline-compatibility-v1.4.1.json").read_text(encoding="utf-8"))
        v141_files = v141["allowed_original_file_changes"]
        self.assertEqual(v141["candidate_version"], "1.4.1")
        self.assertEqual(v141["inherits"], "docs/quality/v1.4/baseline-compatibility-v1.4.0-strategy-r4.0.2.json")
        self.assertEqual(v141["review_status"], "PENDING_INDEPENDENT_REVIEW")
        self.assertEqual(set(v141_files), {
            "VERSION", "VCGF-MANIFEST.yaml", "CITATION.cff", "CHANGELOG.md", "README.md", "README.ar.md",
            "FILE-MANIFEST.md", "REPOSITORY-TREE.md", "spec/control-catalog.yaml",
            "scripts/vcgf_lib.py", "scripts/validate-yaml.py", "docs/user-guide.md",
            *(f"docs/platform-guides/{name}.md" for name in ("bolt", "claude", "cursor", "generic", "lovable", "replit", "v0")),
        })
        approval_record = v141["owner_approval"]
        self.assertEqual(approval_record["status"], "APPROVED", "the owner has not approved the v1.4.1 compatibility record")
        for field in ("approved_by", "approved_at", "reference"):
            self.assertTrue(approval_record[field], f"owner approval needs {field}")

        # v1.4.2 patch (guard, YAML loader, release workflow, corrected statements). It inherits v1.4.1 and changes no
        # control or schema. The approval names the digest of the approved list, so a later edit to the list voids it.
        v142 = json.loads((ROOT / "docs/quality/v1.4/baseline-compatibility-v1.4.2.json").read_text(encoding="utf-8"))
        v142_files = v142["allowed_original_file_changes"]
        self.assertEqual(v142["candidate_version"], "1.4.2")
        self.assertEqual(v142["inherits"], "docs/quality/v1.4/baseline-compatibility-v1.4.1.json")
        self.assertEqual(v142["review_status"], "PENDING_INDEPENDENT_REVIEW")
        self.assertEqual(set(v142_files), {
            "VERSION", "VCGF-MANIFEST.yaml", "CITATION.cff", "CHANGELOG.md", "README.md", "README.ar.md",
            "FILE-MANIFEST.md", "REPOSITORY-TREE.md", "spec/control-catalog.yaml", "docs/user-guide.md",
            *(f"docs/platform-guides/{name}.md" for name in ("bolt", "claude", "cursor", "generic", "lovable", "replit", "v0")),
        })
        approval_record = v142["owner_approval"]
        self.assertEqual(approval_record["status"], "APPROVED", "the owner has not approved the v1.4.2 compatibility record")
        for field in ("approved_by", "approved_at", "reference"):
            self.assertTrue(approval_record[field], f"owner approval needs {field}")
        self.assertEqual(approval_record["approved_changes_sha256"], changes_digest(v142_files), "the approved list was edited after the approval")

        cumulative = dict(v12_files)
        cumulative.update(v13_files)
        cumulative.update(v131_files)
        cumulative.update(v14_files)
        cumulative.update(strategy_files)
        cumulative.update(v141_files)
        cumulative.update(v142_files)
        self.assertTrue(set(cumulative) <= set(snapshot))
        for name, record in cumulative.items():
            self.assertTrue(record["reason"].strip())
            self.assertRegex(record["sha256_lf"], r"^[0-9a-f]{64}$")

        for name, digest in snapshot.items():
            with self.subTest(file=name):
                # Historical Python 3.13 bytecode is not a portable source file.
                if name == "scripts/__pycache__/vcgf_lib.cpython-313.pyc":
                    self.assertEqual(digest, "6e5d07457cee2fc5950f2c2c709f3d6306c4a467814ff8d77ad331fc07ee30ce")
                    continue
                observed = (ROOT / name).read_bytes()
                if name in cumulative:
                    # Repository text is pinned to LF except the frozen Smart UI
                    # package, which is outside this v1.0 original-file snapshot.
                    actual = hashlib.sha256(observed.replace(b"\r\n", b"\n")).hexdigest()
                    expected = cumulative[name]["sha256_lf"]
                else:
                    actual = hashlib.sha256(observed).hexdigest()
                    expected = allowed.get(name, digest)
                self.assertEqual(actual, expected)

    def test_frozen_v1_schemas_identical(self):
        for p in (ROOT / "tests/fixtures/v1.0/schemas").glob("*.json"):
            self.assertEqual(p.read_bytes(), (ROOT / "schemas" / p.name).read_bytes())

    def test_95_legacy_records_still_accepted(self):
        records = json.loads((ROOT / "tests/fixtures/v1.0/records.json").read_text())["records"]
        count = 0
        for key, name in [("controls", "control"), ("profiles", "profile"), ("adapters", "adapter"), ("conformance", "conformance")]:
            schema = json.loads((ROOT / "schemas" / (name + ".schema.json")).read_text())
            validator = Draft202012Validator(schema)
            values = [records[key]] if key == "conformance" else records[key]
            for record in values:
                with self.subTest(schema=name, record=record.get("id", record.get("adapter_id"))):
                    self.assertEqual(list(validator.iter_errors(record)), [])
                count += 1
        self.assertEqual(count, 95)

    def test_legacy_permissiveness_not_silently_rewritten(self):
        schema = json.loads((ROOT / "schemas/conformance.schema.json").read_text())
        record = json.loads((ROOT / "tests/fixtures/v1.0/records.json").read_text())["records"]["conformance"]
        record["controls"] = []
        self.assertTrue(Draft202012Validator(schema).is_valid(record))


if __name__ == "__main__":
    unittest.main(verbosity=2)
