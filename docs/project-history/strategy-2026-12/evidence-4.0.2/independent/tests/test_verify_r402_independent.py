# SPDX-FileCopyrightText: 2026 Eng. Hamada Sami
# SPDX-License-Identifier: Apache-2.0

import csv
import importlib.util
import io
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
from uuid import uuid4

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "verify_r402_independent.py"
ROOT = next(parent for parent in SCRIPT.parents if (parent / "docs/strategy").is_dir())
SPEC = importlib.util.spec_from_file_location("verify_r402_independent", SCRIPT)
v = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = v
SPEC.loader.exec_module(v)


@pytest.fixture
def scratch():
    path = Path(tempfile.gettempdir()).resolve() / f"vcgf-r402-{uuid4().hex}"
    path.mkdir()
    try:
        yield path
    finally:
        shutil.rmtree(path)


@pytest.fixture(scope="module")
def clean():
    return v.load_inputs(ROOT, v.Report())


@pytest.fixture(scope="module")
def clean_report(clean):
    return evaluate(clean)


def evaluate(tree, doc=None, changes=None, records=(), previous=None):
    texts, raw = (data.copy() for data in tree)
    for key, value in (changes or {}).items():
        texts[key] = value
        raw[key] = value.encode("utf-8")
    if doc is not None:
        texts["DOC"] = doc
        raw["DOC"] = doc.encode("utf-8")
    return v.validate(texts, raw, ROOT, ROOT, v.Report(), records, previous)


def assert_error(report, code, ident, line):
    found = [error for error in report.errors if error["code"] == "E-" + code]
    assert any((error["id"], error["line"]) == (ident, line) for error in found), found


def assert_absent(report, code):
    assert not any(error["code"] == "E-" + code for error in report.errors)


def test_checked_in_tree_passes(clean_report):
    assert v.result(clean_report, False) == ("PASS", 0), clean_report.errors
    assert all(check["status"] == "PASS" for check in clean_report.checks.values() if check["mandatory"])


def cell_mutation(index, old, new):
    def apply(line):
        cells = v.table_cells(line)
        assert old in cells[index], cells
        cells[index] = cells[index].replace(old, new, 1)
        return "| " + " | ".join(cells) + " |"
    return apply


def changed(old, new):
    def apply(line):
        assert old in line, line
        return line.replace(old, new, 1)
    return apply


def target(doc, section, prefix):
    n, _ = next((n, text) for n, text in doc.prose(section) if text.startswith(prefix))
    return n


MARKDOWN_CASES = [
    ("STRUCT-HEADING-JUMP", "14.13", "14.13", "### 14.13", changed("###", "######")),
    ("STRUCT-SECTION-DUP", "14.13", "14.14", "### 14.14", changed("14.14", "14.13")),
    ("STRUCT-SECTION-MISSING", "14.13", "14.13", "### 14.13", lambda _: ""),
    ("STRUCT-ANCHOR-DUP", "r3-wp", "23.2", '<a id="r3-gates"', changed("r3-gates", "r3-wp")),
    ("STRUCT-ANCHOR-LOST", "r3-gates", "23.2", '<a id="r3-gates"', changed("r3-gates", "renamed")),
    ("STRUCT-LINK", "missing-anchor", "22.6", "| [`TC-Q001`]", changed("#r3-q01", "#missing-anchor")),
    ("STRUCT-TABLE", "Q001", "22.6", "| [`TC-Q001`]", lambda line: line.rsplit("|", 3)[0] + " |"),
    ("LINK-FILE", "missing-r402.md", "22.17.2", "| [القالب]", changed("branch-register/vcgf-branch-template.csv", "missing-r402.md")),
    ("MATRIX-MISSING", "Q001", "22.6", "| [`TC-Q001`]", lambda _: ""),
    ("MATRIX-DUP", "Q001", "22.6", "| [`TC-Q002`]", changed("TC-Q002", "TC-Q001")),
    ("MATRIX-UNKNOWN", "Q999", "22.6", "| [`TC-Q001`]", changed("TC-Q001", "TC-Q999")),
    ("MATRIX-OWNER", "Q001", "22.6", "| [`TC-Q001`]", changed("U08", "U39")),
    ("MATRIX-GATE", "Q001", "22.6", "| [`TC-Q001`]", changed("GATE-1", "GATE-2")),
    ("MATRIX-BASE", "Q001", "22.6", "| [`TC-Q001`]", changed("U08", "U06")),
    ("MATRIX-SUMMARY", "Q/GATE-0", "22.15", "| Q |", cell_mutation(1, "14", "15")),
    ("PKG-COUNT", "23.1", "23.1", "| U49-core |", lambda _: ""),
    ("PKG-DUP", "U01", "23.1", "| U02 |", cell_mutation(0, "U02", "U01")),
    ("PKG-UNDEFINED", "U01/U99", "23.1", "| U01 |", cell_mutation(2, "W00", "U99")),
    ("PKG-CYCLE", "U01", "23.1", "| U01 |", cell_mutation(2, "W00", "U01")),
    ("PKG-PHASE", "U01/U17", "23.1", "| U01 |", cell_mutation(2, "W00", "U17")),
    ("PKG-RESEARCH", "U36/U46-full", "23.1", "| U36 |", changed("حافة مشروطة", "حافة")),
    ("PKG-BASE", "U01", "23.1", "| U01 |", cell_mutation(2, "W00", "U02")),
    ("PKG-SUMMARY", "U49-core", "17.8", "| U49-core |", cell_mutation(1, "2", "3")),
    ("PKG-U49", "U49-core", "15.9", "| U49-core |", cell_mutation(1, "2", "3")),
    ("PKG-ADDENDUM", "U11-full", "23.1", "| U11-full |", cell_mutation(4, "Q016، ", "")),
    ("PKG-PROSE", "U11-full/U49-full", "23.3", "| U11-full بعد", changed("U11-core وU10", "U49-full وU10")),
    ("PKG-TEXT-RESEARCH", "U40-full", "23.1", "| U40-full |", cell_mutation(3, "حماية السياق عبر المحولات", "passport")),
    ("GATE-MISSING", "GATE-2", "23.2", "| GATE-2 ", cell_mutation(0, "GATE-2", "GATE-8")),
    ("GATE-PHASE", "GATE-2/U49-full", "23.2", "| GATE-2 ", cell_mutation(5, "U11-full", "U49-full")),
    ("GATE-U49", "GATE-2", "23.2", "| GATE-2 ", cell_mutation(7, "322/322", "321/322")),
    ("GATE-BASE", "GATE-2", "23.2", "| GATE-2 ", cell_mutation(3, "checkpoint", "snapshot")),
    ("RIDX-OWNER", "U13-full/API-19", "22.18", "| `U13-full`", cell_mutation(3, "API-30", "API-19")),
    ("RIDX-MISSING", "U13-full/API-30", "22.18", "| `U13-full`", cell_mutation(3, "API-30، ", "")),
    ("RIDX-DUP", "U13-full/API-30", "22.18", "| `U13-full`", cell_mutation(3, "API-30", "API-30، API-30")),
    ("RIDX-COUNT", "U13-full", "22.18", "| `U13-full`", cell_mutation(2, "34", "35")),
    ("RIDX-PHASE", "U13-full", "22.18", "| `U13-full`", cell_mutation(1, "2", "3")),
    ("RIDX-T", "U13-full/T13", "22.18", "| `U13-full`", cell_mutation(4, "T13", "T12")),
    ("RIDX-X", "U13-full/X05", "22.18", "| `U13-full`", cell_mutation(5, "X05", "X04")),
    ("BATCH-MEMBER", "B1/Q001", "22.20", "| B1 |", cell_mutation(3, "Q016", "Q001")),
    ("BATCH-MISSING", "B1/Q016", "22.20", "| B1 |", cell_mutation(3, "Q016، ", "")),
    ("BATCH-DUP", "B1/Q016", "22.20", "| B1 |", cell_mutation(3, "Q016", "Q016، Q016")),
    ("BATCH-COUNT", "B1", "22.20", "| B1 |", cell_mutation(2, "25", "26")),
    ("JRN-COUNT", "X05", "14.11.2", "| X05 |", lambda _: ""),
    ("JRN-T-EDGE", "T01/AUD-07", "14.12.2", '| <a id="op-test-t01"', cell_mutation(1, "[AUD-07](#op-tc-aud-07)، ", "")),
    ("JRN-T-OWNER", "T13", "14.12.2", '| <a id="op-test-t13"', cell_mutation(2, "GATE-2", "GATE-3")),
    ("JRN-X-LINK", "T13/X05", "14.12.2", '| <a id="op-test-t13"', cell_mutation(2, "X05", "X04")),
    ("JRN-X-REF", "X05/PS-99", "14.11.2", "| X05 |", cell_mutation(2, "PS-41", "PS-99")),
    ("JRN-LATE", "T13", "14.13", "| T13 |", cell_mutation(3, "GATE-3", "GATE-4")),
    ("JRN-BASE", "X05", "14.11.2", "| X05 |", cell_mutation(2, "PS-41", "PS-42")),
    ("JRN-TRANSFER", "A02", "22.19", "| 1 | A02", cell_mutation(3, "U49-full", "U24-full")),
    ("DEC-TABLE", "BAD-2026-001", "0.7.2", "| `DEC-2026-001`", changed("DEC-2026-001", "BAD-2026-001")),
    ("DEC-NO-REVIEWER", "DEC-2026-001", "0.7.2", "| `DEC-2026-001`", changed("annex_content_acceptance", "document_adoption")),
    ("INV-FENCE", "invoice", "10.6.1", "````html", changed("html", "HTML")),
    ("INV-EXEC", "script", "10.6.1", "| INV-01", lambda line: line + "<script></script>"),
    ("STMT-SCHEMA-VERSION", "record_schema_version", "20.7", "يحل هذا المخطط", changed("`2.0.0`", "`9.0.0`")),
    ("STMT-RANGE", "K", "0.8", "| تصحيحات", changed("K36", "K35")),
    ("STMT-COUNT", "التسمية", "22.17.1", "| التسمية |", changed("966", "965")),
    ("STMT-PERCENT", "التسمية", "22.17.1", "| التسمية |", changed("966", "966%")),
]


@pytest.mark.parametrize("code,ident,section,prefix,mutate", MARKDOWN_CASES, ids=[row[0] for row in MARKDOWN_CASES])
def test_markdown_mutation(clean, clean_report, code, ident, section, prefix, mutate):
    doc = v.Document(clean[0]["DOC"])
    if code == "INV-FENCE":
        n = next(f.start for f in doc.fences if f.info == "html" and f.mark == "`"*4)
    else:
        n = target(doc, section, prefix)
    doc.lines[n-1] = mutate(doc.lines[n-1])
    if code == "JRN-X-LINK":
        ident = "T13/X04"
    expected_line = None if code in {
        "STRUCT-SECTION-MISSING", "STRUCT-ANCHOR-LOST", "MATRIX-MISSING", "GATE-MISSING", "JRN-COUNT"
    } else n
    if code == "PKG-COUNT":
        expected_line = doc.section_tables("23.1")[0].line
    assert_error(evaluate(clean, "\n".join(doc.lines)+"\n"), code, ident, expected_line)
    assert_absent(clean_report, code)


def test_unclosed_fence(clean, clean_report):
    lines = v.lines(clean[0]["DOC"])
    lines.append("~~~text")
    assert_error(evaluate(clean, "\n".join(lines)+"\n"), "STRUCT-FENCE", "~~~", len(lines))
    assert_absent(clean_report, "STRUCT-FENCE")


@pytest.mark.parametrize("code", ["PRES-HISTORY", "PRES-POINTER", "PRES-TOKEN", "PRES-LOST", "PRES-UNMARKED-ADD", "INV-PAYLOAD"])
def test_preservation_and_invoice(clean, clean_report, code):
    doc = v.Document(clean[0]["DOC"])
    base = v.Document(clean[0]["BASE"])
    entry = next(i for i, line in enumerate(doc.lines, 1) if line.startswith("**K01 "))
    history = v.HISTORY_ENTRY.fullmatch(doc.lines[entry-1])
    pointer = int(history[4])
    if code == "PRES-HISTORY":
        line, ident = entry, "K01"
        doc.lines[line-1] = doc.lines[line-1].replace(history[3], "0"*16)
    elif code == "PRES-POINTER":
        line, ident = entry, "K01"
        doc.lines[line-1] = doc.lines[line-1].replace(f"السطر {pointer}.", "السطر 99999.")
    elif code == "PRES-TOKEN":
        line, ident = pointer, "K01"
        doc.lines[entry-1] += "، `99`"
    elif code == "INV-PAYLOAD":
        line = next(f.start+1 for f in doc.fences if f.info == "html" and f.mark == "`"*4)
        ident = "invoice"
        doc.lines[line-1] += " "
    else:
        line = target(doc, "22.6", "| [`TC-Q001`]")
        base_line = base.lines.index(doc.lines[line-1])+1
        doc.lines[line-1] += " altered"
        ident = f"base:{base_line:04d}" if code == "PRES-LOST" else str(line)
        if code == "PRES-LOST":
            line = base_line
    assert_error(evaluate(clean, "\n".join(doc.lines)+"\n"), code, ident, line)
    assert_absent(clean_report, code)


def csv_text(columns, rows):
    output = io.StringIO(newline="")
    writer = csv.DictWriter(output, columns, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return output.getvalue()


def csv_dicts(text):
    return list(csv.DictReader(io.StringIO(text, newline="")))


REGISTER_CASES = [
    ("REG-COLUMNS", "TEMPLATE", "header", 1, "header"),
    ("REG-MISSING", "TEMPLATE", None, None, "delete"),
    ("REG-DUP", "TEMPLATE", None, 3, "duplicate"),
    ("REG-UNKNOWN", "TEMPLATE", "bad-branch", 2, {"branch_id": "bad-branch"}),
    ("REG-FAMILY", "TEMPLATE", None, 2, {"family": "Q"}),
    ("REG-OWNER", "TEMPLATE", None, 2, {"evidence_wp": "U01"}),
    ("REG-GATE", "TEMPLATE", None, 2, {"first_evidence_gate": "GATE-0"}),
    ("REG-ENUM", "TEMPLATE", None, 2, {"rule_version": "0"}),
    ("REG-ENUM", "WORK", None, 2, {"applicability": "UNKNOWN"}),
    ("REG-DESIGN", "WORK", None, 2, {"design_status": "DESIGNED"}),
    ("REG-DESIGN-HASH", "WORK", None, 2, {"design_hash": "wrong"}),
    ("REG-NA", "WORK", None, 2, {"applicability": "NOT_APPLICABLE"}),
    ("REG-RULE-VERSION", "WORK", None, 2, {"rule_version": "2"}),
]


@pytest.mark.parametrize("code,key,ident,n,mutation", REGISTER_CASES, ids=[row[0] for row in REGISTER_CASES])
def test_branch_mutations(clean, clean_report, code, key, ident, n, mutation):
    source = clean[0][key]
    rows = csv_dicts(source)
    columns = list(rows[0])
    ident = ident or rows[0]["branch_id"]
    if mutation == "header":
        columns.reverse()
    elif mutation == "delete":
        del rows[0]
    elif mutation == "duplicate":
        rows.insert(1, rows[0])
    else:
        rows[0].update(mutation)
    report = evaluate(clean, changes={key: csv_text(columns, rows)})
    assert_error(report, code, ident, n)
    assert_absent(clean_report, code)


@pytest.fixture
def designed(clean):
    rows = csv_dicts(clean[0]["WORK"])
    branch = next(row for row in rows if row["branch"] == "N")
    branch.update(applicability="APPLICABLE", design_status="DESIGNED",
                  design_rule_version=branch["rule_version"])
    branch.update({field: field for field in v.DESIGN_FIELDS})
    branch["design_hash"] = v.design_hash(branch)
    run = dict.fromkeys(v.RUN_COLUMNS, "")
    run.update(branch_id=branch["branch_id"], rule_version=branch["rule_version"], implementation_sha="a"*40,
               environment_id="fixture", attempt="1", execution_status="RUN", test_result="PASS",
               observed_decision="DENY", enforcement_outcome="PREVENTED", observed_effect="NONE",
               evidence_validity="VALID", conformance_status="PASS", evidence_ref="fixture.json",
               evidence_sha256="b"*64, design_hash=branch["design_hash"], recorded_at="2026-12-25T00:00:00Z")
    return rows, branch, run


RUN_CASES = [
    ("RUN-COLUMNS", "header", 1, "header"),
    ("RUN-ENUM", None, 2, {"observed_decision": "WRONG"}),
    ("RUN-UNKNOWN-BRANCH", "TC-Q999-N", 2, {"branch_id": "TC-Q999-N"}),
    ("RUN-KEY", None, 3, "duplicate"),
    ("RUN-KEY", None, 2, {"attempt": "0"}),
    ("RUN-RULE-VERSION", None, 2, {"rule_version": "2"}),
    ("RUN-NOT-EXECUTED", None, 2, {"execution_status": "NOT_RUN"}),
    ("RUN-EVIDENCE", None, 2, {"evidence_sha256": ""}),
    ("RUN-CONFORMANCE", None, 2, {"evidence_validity": "CORRUPT"}),
    ("RUN-EFFECT", None, 2, {"observed_effect": "WRITE_OCCURRED"}),
    ("RUN-UNDESIGNED", None, 2, "undesign"),
]


@pytest.mark.parametrize("code,ident,n,mutation", RUN_CASES, ids=[row[0] for row in RUN_CASES])
def test_run_mutations(clean, designed, code, ident, n, mutation):
    rows, branch, run = designed
    columns = v.RUN_COLUMNS
    before = {"WORK": csv_text(v.WORK_COLUMNS, rows), "RUNLOG": csv_text(columns, [run])}
    assert_absent(evaluate(clean, changes=before), code)
    expected_id = ident or run["branch_id"]
    run_rows = [run]
    if mutation == "header":
        columns = list(reversed(columns))
    elif mutation == "duplicate":
        run_rows.append(run)
    elif mutation == "undesign":
        branch["design_status"] = "NOT_DESIGNED"
        branch["design_hash"] = ""
    else:
        run.update(mutation)
    after = {"WORK": csv_text(v.WORK_COLUMNS, rows), "RUNLOG": csv_text(columns, run_rows)}
    assert_error(evaluate(clean, changes=after), code, expected_id, n)


def test_deny_with_write_and_failure_is_valid(clean, designed):
    rows, _, run = designed
    run.update(test_result="FAIL", enforcement_outcome="DETECTED", observed_effect="WRITE_OCCURRED",
               conformance_status="FAIL")
    report = evaluate(clean, changes={"WORK": csv_text(v.WORK_COLUMNS, rows),
                                      "RUNLOG": csv_text(v.RUN_COLUMNS, [run])})
    assert v.result(report, False) == ("PASS", 0), report.errors
    assert report.checks["statements"]["measured"]["release_snapshot"] is True


@pytest.mark.parametrize("code", ["HIST-DESIGN", "HIST-BRANCH", "HIST-RUN", "HIST-CARRY"])
def test_history(clean, designed, code):
    work, branch, run = designed
    before = {"WORK": csv_text(v.WORK_COLUMNS, work), "RUNLOG": csv_text(v.RUN_COLUMNS, [run])}
    assert_absent(evaluate(clean, changes=before, previous=before), code)
    position = work.index(branch)+2
    ident = branch["branch_id"]
    runs = [run]
    if code == "HIST-DESIGN":
        branch["runner"] = "changed"
        branch["design_hash"] = v.design_hash(branch)
    elif code == "HIST-BRANCH":
        work.remove(branch)
    elif code == "HIST-RUN":
        runs = [dict(run, observed_decision="ALLOW")]
        position = 2
    else:
        runs.append(dict(run, rule_version="2"))
        position = 3
    after = {"WORK": csv_text(v.WORK_COLUMNS, work), "RUNLOG": csv_text(v.RUN_COLUMNS, runs)}
    assert_error(evaluate(clean, changes=after, previous=before), code, ident, position)


@pytest.fixture
def wp(clean):
    doc = v.Document(clean[0]["DOC"])
    fence = next(f for f in doc.fences if f.info == "json" and f.end
                 and '"record_type": "wp_record"' in doc.lines[f.start+1])
    return json.loads("\n".join(doc.lines[fence.start:fence.end-1]))


def record(data, ident=None):
    ident = ident or data.get("decision_id") or data.get("work_package_id") or data.get("rule_id") or "1"
    return v.Record(data, ident, "records/fixture.json", None)


@pytest.mark.parametrize("code,path,field,value", [
    ("JSON-TYPE", "$.record_type", "record_type", "unknown"),
    ("JSON-SCHEMA", "$.phase", "phase", "one"),
    ("JSON-DERIVED", "$.release_authorized", "release_authorized", True),
    ("JSON-CONTROL-REF", "$.control_ids[0]", "control_ids", ["AUD-01"]),
    ("JSON-RELATION", "$.phase", "phase", 6),
    ("JSON-STATE", "$.reviewer_id", "status", "ACCEPTED"),
])
def test_json_record_mutation(clean, wp, code, path, field, value):
    assert_absent(evaluate(clean, records=[record(wp)]), code)
    bad = dict(wp, **{field: value})
    assert_error(evaluate(clean, records=[record(bad)]), code, wp["work_package_id"]+":"+path, None)


@pytest.mark.parametrize("code", ["JSON-SYNTAX", "JSON-DUPKEY", "JSON-MISSING", "SCHEMA-INVALID"])
def test_json_source_mutation(clean, clean_report, code):
    doc = v.Document(clean[0]["DOC"])
    changes = {}
    fence = next(f for f in doc.fences if f.info == "json" and f.end
                 and '"record_type": "wp_record"' in doc.lines[f.start+1])
    n = fence.start+1
    if code == "JSON-SYNTAX":
        doc.lines[n-1] = "{ broken"
        ident = "1:$"
    elif code == "JSON-DUPKEY":
        doc.lines[n] = doc.lines[n].replace('"record_type":', '"record_type": "wp_record", "record_type":')
        value = json.loads("\n".join(doc.lines[fence.start:fence.end-1]))
        ident = value["work_package_id"]+":$.record_type"
    elif code == "JSON-MISSING":
        doc.lines[n] = doc.lines[n].replace("record_type", "other_key")
        ident, n = "wp_record", None
    else:
        changes["wp_record"] = clean[0]["wp_record"].replace("2020-12", "2019-09", 1)
        ident, n = "$", None
    assert_error(evaluate(clean, "\n".join(doc.lines)+"\n", changes=changes), code, ident, n)
    assert_absent(clean_report, code)


def decision(wp, kind="phase_acceptance", identifier="DEC-2026-901"):
    return dict(record_type="decision_record", record_schema_version=wp["record_schema_version"],
                decision_id=identifier, decision_type=kind, verdict="APPROVED", effect_status="EFFECTIVE",
                scope={"work_packages": [wp["work_package_id"]]}, authority=v.AUTHORITIES[kind],
                approver_id="approver", reviewer_id="reviewer", decided_at="2026-12-01T00:00:00Z",
                effective_from="2026-12-01T00:00:00Z", expires_at=None, revoked_by=None, supersedes=None,
                superseded_by=None, evidence_refs=[], conditions=[])


@pytest.mark.parametrize("code,field,value", [
    ("DEC-UNKNOWN", "decision_id", "DEC-2026-902"),
    ("DEC-TYPE", "decision_type", "research_promotion"),
    ("DEC-VERDICT", "verdict", "DEFERRED"),
    ("DEC-NOT-YET", "effective_from", "2027-01-01T00:00:00Z"),
    ("DEC-EXPIRED", "expires_at", "2026-12-20T00:00:00Z"),
    ("DEC-REVOKED", "revoked_by", "DEC-2026-902"),
    ("DEC-SUPERSEDED", "superseded_by", "DEC-2026-902"),
    ("DEC-STATUS", "effect_status", "PENDING_CONDITIONS"),
    ("DEC-AUTHORITY", "authority", "founder"),
    ("DEC-SCOPE", "scope", {"work_packages": ["W00"]}),
])
def test_phase_authorization(clean, wp, code, field, value):
    authorization = decision(wp)
    wp["phase_acceptance"] = authorization["decision_id"]
    assert_absent(evaluate(clean, records=[record(wp), record(authorization)]), code)
    mutated = dict(authorization, **{field: value})
    assert_error(evaluate(clean, records=[record(wp), record(mutated)]),
                 code, wp["work_package_id"]+"/"+wp["phase_acceptance"], None)


@pytest.mark.parametrize("code", ["DEC-ARTIFACT", "DEC-ENVIRONMENT", "DEC-RELEASE-REF"])
def test_release_and_deployment(clean, wp, code):
    release = decision(wp, "release_authorization")
    artifact = "a"*64
    release["artifact_sha256"] = artifact
    deployment = decision(wp, "deployment_authorization", "DEC-2026-902")
    deployment.update(artifact_sha256=artifact, environment_id="local", release_authorization_ref=release["decision_id"])
    wp.update(artifact_sha256=artifact, environment_id="local", release_authorization=release["decision_id"],
              deployment_authorization=deployment["decision_id"])
    assert_absent(evaluate(clean, records=list(map(record, (wp, release, deployment)))), code)
    target_id = deployment["decision_id"]
    if code == "DEC-ARTIFACT":
        release["artifact_sha256"] = "b"*64
        target_id = release["decision_id"]
    elif code == "DEC-ENVIRONMENT":
        deployment["environment_id"] = "other"
    else:
        deployment["release_authorization_ref"] = "DEC-2026-903"
    assert_error(evaluate(clean, records=list(map(record, (wp, release, deployment)))),
                 code, wp["work_package_id"]+"/"+target_id, None)


def test_rejected_u49(clean, wp):
    authorized = decision(wp, "u49_decision")
    assert_absent(evaluate(clean, records=[record(authorized)]), "DEC-U49-REJECTED")
    authorized["verdict"] = "REJECTED"
    report = evaluate(clean, records=[record(authorized)])
    doc = v.Document(clean[0]["DOC"])
    expected = {ref: row.line for ref, row in (dict(v.matrix_rows(doc)) | v.parse_t(doc)).items()
                if row.owner in {"U49-core", "U49-full"}}
    errors = [(error["id"], error["line"]) for error in report.errors if error["code"] == "E-DEC-U49-REJECTED"]
    assert len(errors) == 28
    assert dict(errors) == expected


@pytest.mark.parametrize("package,feature", [
    ("U36", "U46"), ("U37", "U46"), ("U38", "U46"),
    ("U40-full", None), ("U47", None),
])
def test_research_requires_effective_promotion(clean, wp, package, feature):
    packages = v.parse_packages(v.Document(clean[0]["DOC"]))
    p = packages[package]
    wp.update(work_package_id=package, feature_id=package.split("-")[0], phase=v.number(p.stage),
              depends_on=sorted(p.deps), tests=[], status="ACCEPTED", reviewer_id="reviewer")
    if feature is None:
        report = evaluate(clean, records=[record(wp)])
        assert v.result(report, False) == ("PASS", 0), report.errors
        assert "U39" in v.reachable(packages, package, include_delivery=True)
    else:
        promotion = decision(wp, "research_promotion")
        promotion["scope"] = {"features": [feature]}
        report = evaluate(clean, records=[record(wp), record(promotion)])
        assert v.result(report, False) == ("PASS", 0), report.errors
        promotion["verdict"] = "DEFERRED"
        assert_error(evaluate(clean, records=[record(wp), record(promotion)]),
                     "DEC-RESEARCH", f"{package}/{feature}", None)


def test_duplicate_decision_id_cannot_authorize(clean, wp):
    approved = decision(wp)
    wp["phase_acceptance"] = approved["decision_id"]
    other = dict(approved, decision_id="DEC-2026-902", verdict="DEFERRED")
    report = evaluate(clean, records=[record(wp), record(approved), record(other)])
    assert v.result(report, False) == ("PASS", 0), report.errors
    other["decision_id"] = approved["decision_id"]
    report = evaluate(clean, records=[record(wp), record(approved), record(other)])
    assert_error(report, "DEC-DUP", approved["decision_id"], None)
    assert_error(report, "DEC-UNKNOWN", f"{wp['work_package_id']}/{approved['decision_id']}", None)
    assert_absent(report, "DEC-VERDICT")


@pytest.mark.parametrize("field,replacement", [
    ("runner", ""), ("not_applicable_reason", " "), ("design_status", "NOT_DESIGNED"),
    ("applicability", "PENDING"),
])
def test_reevaluation_preserves_history(clean, designed, field, replacement):
    work, branch, _ = designed
    allowed = "updated runner"
    if field == "not_applicable_reason":
        branch = next(row for row in work if row["applicability"] == "PENDING")
        branch.update(applicability="NOT_APPLICABLE", not_applicable_reason="original reason")
        allowed = "updated reason"
    previous = {"WORK": csv_text(v.WORK_COLUMNS, work), "RUNLOG": clean[0]["RUNLOG"]}
    n = work.index(branch)+2
    branch["reevaluation"] = "REEVALUATION_REQUIRED"
    updated_field = "not_applicable_reason" if field == "not_applicable_reason" else "runner"
    branch[updated_field] = allowed
    if branch["design_status"] == "DESIGNED":
        branch["design_hash"] = v.design_hash(branch)
    report = evaluate(clean, changes={"WORK": csv_text(v.WORK_COLUMNS, work)}, previous=previous)
    assert v.result(report, False) == ("PASS", 0), report.errors
    branch[field] = replacement
    branch["design_hash"] = v.design_hash(branch) if branch["design_status"] == "DESIGNED" else ""
    report = evaluate(clean, changes={"WORK": csv_text(v.WORK_COLUMNS, work)}, previous=previous)
    assert_error(report, "HIST-DESIGN", branch["branch_id"], n)
    assert any(e["code"] == "E-HIST-DESIGN" and e["message"] == field for e in report.errors)


@pytest.mark.parametrize("reevaluation", ["REEVALUATION_REQUIRED", ""])
def test_designed_branch_becomes_not_applicable(clean, designed, reevaluation):
    work, branch, run = designed
    previous = {"WORK": csv_text(v.WORK_COLUMNS, work), "RUNLOG": csv_text(v.RUN_COLUMNS, [run])}
    baseline = evaluate(clean, changes=previous, previous=previous)
    assert v.result(baseline, False) == ("PASS", 0), baseline.errors
    assert baseline.checks["branch_register"]["measured"]["passed"] == 1

    branch.update(reevaluation=reevaluation, applicability="NOT_APPLICABLE",
                  not_applicable_reason="the deployment omits this feature", design_status="NOT_DESIGNED",
                  design_hash="")
    current = dict(previous, WORK=csv_text(v.WORK_COLUMNS, work))
    report = evaluate(clean, changes=current, previous=previous)
    n = work.index(branch) + 2
    if not reevaluation:
        assert_error(report, "HIST-DESIGN", branch["branch_id"], n)
        assert_error(report, "RUN-UNDESIGNED", branch["branch_id"], 2)
        return

    assert v.result(report, False) == ("PASS", 0), report.errors
    assert report.checks["history"]["status"] == "PASS"
    assert report.checks["run_log"]["measured"] == {"rows": 1, "run": 0, "passed": 0}
    measured = report.checks["branch_register"]["measured"]
    assert (measured["run"], measured["passed"]) == (0, 0)
    branch["runner"] = ""
    report = evaluate(clean, changes=dict(current, WORK=csv_text(v.WORK_COLUMNS, work)), previous=previous)
    assert_error(report, "HIST-DESIGN", branch["branch_id"], n)
    assert_error(report, "RUN-UNDESIGNED", branch["branch_id"], 2)


@pytest.mark.parametrize("reevaluation", ["REEVALUATION_REQUIRED", ""])
def test_not_applicable_branch_becomes_applicable(clean, reevaluation):
    work = csv_dicts(clean[0]["WORK"])
    branch = work[0]
    branch.update(applicability="NOT_APPLICABLE", not_applicable_reason="feature omitted at release")
    previous = {"WORK": csv_text(v.WORK_COLUMNS, work), "RUNLOG": clean[0]["RUNLOG"]}
    baseline = evaluate(clean, changes=previous, previous=previous)
    assert v.result(baseline, False) == ("PASS", 0), baseline.errors

    branch.update(reevaluation=reevaluation, applicability="APPLICABLE", not_applicable_reason="")
    report = evaluate(clean, changes={"WORK": csv_text(v.WORK_COLUMNS, work)}, previous=previous)
    if reevaluation:
        assert v.result(report, False) == ("PASS", 0), report.errors
    else:
        assert_error(report, "HIST-DESIGN", branch["branch_id"], 2)
        assert {e["message"] for e in report.errors if e["code"] == "E-HIST-DESIGN"} == {
            "applicability", "not_applicable_reason"
        }


@pytest.mark.parametrize("code", ["INPUT-MISSING", "INPUT-ENCODING", "INPUT-PIN"])
def test_required_input_errors(scratch, code):
    key = "INVOICE"
    path = scratch / v.PATHS[key]
    path.parent.mkdir(parents=True)
    source = (ROOT / v.PATHS[key]).read_bytes()
    path.write_bytes(source)
    report = v.Report()
    v.load_inputs(scratch, report)
    assert not any(e["code"] == "E-"+code and e["id"] == v.PATHS[key].as_posix() for e in report.errors)
    if code == "INPUT-MISSING":
        path.unlink()
    elif code == "INPUT-ENCODING":
        path.write_bytes(b"\xff")
    else:
        path.write_bytes(source + b"changed")
    report = v.Report()
    v.load_inputs(scratch, report)
    assert_error(report, code, v.PATHS[key].as_posix(), 1 if code == "INPUT-ENCODING" else None)


@pytest.fixture
def fixture_tree(scratch):
    root = scratch / "tree"
    for path in v.PATHS.values():
        target = root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / path, target)
    return root


def cli(root, output, *, mode="strict", repo=ROOT, fault=None, records=None):
    args = [sys.executable, str(SCRIPT), str(root), "--mode", mode, "--report", str(output)]
    if repo is not None:
        args.extend(["--repo", str(repo)])
    if records is not None:
        args.extend(["--records", str(records)])
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", PYTHONUTF8="1")
    env.pop("VCGF_INDEPENDENT_FAULT", None)
    if fault:
        env["VCGF_INDEPENDENT_FAULT"] = fault
    return subprocess.run(args, cwd=ROOT, env=env, capture_output=True, encoding="utf-8", timeout=30)


def test_exit_pass_and_undecided(scratch, fixture_tree):
    output = scratch / "report.json"
    run = cli(ROOT, output)
    assert run.returncode == 0, (run.stdout, run.stderr)
    assert json.loads(output.read_bytes())["verdict"] == "PASS"
    run = cli(fixture_tree, output, repo=None)
    assert run.returncode == 11, (run.stdout, run.stderr)
    data = json.loads(output.read_bytes())
    assert data["verdict"] == "BLOCKED_UNDECIDED"
    assert data["checks"]["file_links"]["status"] == "UNDECIDED"


def test_exit_rejected_report_mode_and_repeatability(scratch, fixture_tree):
    one, two = scratch / "one.json", scratch / "two.json"
    for output in (one, two):
        run = cli(ROOT, output)
        assert run.returncode == 0, (run.stdout, run.stderr)
    assert one.read_bytes() == two.read_bytes()
    assert b"\r\n" not in one.read_bytes()

    path = fixture_tree / v.PATHS["DOC"]
    doc = v.Document(path.read_bytes().decode("utf-8"))
    n = target(doc, "22.17.1", "| التسمية |")
    doc.lines[n-1] = doc.lines[n-1].replace("966", "965")
    path.write_bytes(("\n".join(doc.lines)+"\n").encode("utf-8"))
    run = cli(fixture_tree, one)
    assert run.returncode == 10, (run.stdout, run.stderr)
    data = json.loads(one.read_bytes())
    assert data["exit_code"] == 10
    assert data["error_codes"] == ["E-STMT-COUNT"]
    run = cli(fixture_tree, two, mode="report")
    assert run.returncode == 0
    data = json.loads(two.read_bytes())
    assert (data["verdict"], data["exit_code"]) == ("REJECTED", 0)


def test_exit_missing_takes_precedence(scratch, fixture_tree):
    (fixture_tree / v.PATHS["WORK"]).unlink()
    invoice = fixture_tree / v.PATHS["INVOICE"]
    invoice.write_bytes(invoice.read_bytes() + b"changed")
    output = scratch / "report.json"
    run = cli(fixture_tree, output)
    assert run.returncode == 12, (run.stdout, run.stderr)
    report = json.loads(output.read_bytes())
    assert "E-INPUT-MISSING" in report["error_codes"]
    assert "E-INPUT-PIN" in report["error_codes"]
    assert report["checks"]["branch_register"]["status"] == "UNDECIDED"


def test_exit_report_write_failure(scratch):
    run = cli(ROOT, scratch)
    assert run.returncode == 13
    assert run.stdout.startswith("REPORT_WRITE_FAILURE")


def test_exit_tool_failure(scratch):
    output = scratch / "report.json"
    run = cli(ROOT, output, fault="crash")
    assert run.returncode == 70
    assert "Traceback" in run.stderr
    report = json.loads(output.read_bytes())
    assert report["verdict"] == "TOOL_FAILURE"
    assert report["error_count"] == 0
    assert report["checks"]["structure"]["status"] == "UNDECIDED"


def test_malformed_records_through_cli(scratch):
    records = scratch / "records"
    records.mkdir()
    (records / "one.json").write_bytes(b'{"record_type":')
    output = scratch / "report.json"
    run = cli(ROOT, output, records=records)
    assert run.returncode == 10
    assert run.stderr == ""
    report = json.loads(output.read_bytes())
    assert "E-JSON-SYNTAX" in report["error_codes"]
    assert report["checks"]["records"]["measured"]["records"] == 0


def test_repeated_negation_count_and_precise_line_alignment():
    assert v.Counter(v.CRITICAL.findall("لا يعمل، ولا يكتب، ولا ينشر")) - v.Counter(
        v.CRITICAL.findall("لا يعمل، ولا يكتب، ينشر")
    ) == {"ولا": 1}
    left = list(enumerate(["| --- |", "", "one", "", "| --- |", "", "two", "", "| --- |"]))
    right = list(enumerate(["| --- |", "", "one", "", "| altered |", "", "two", "", "| --- |"]))
    assert {i for i, _ in v.align_lines(left, right)} == set(range(9)) - {4}


def test_history_detects_loss_of_one_repeated_critical_token():
    old = "لا تُحذف السجلات، ولا تُنشر، ولا تُصدّر."
    digest = v.sha(old.encode("utf-8"))[:16]
    entry = f"**K01 · REV · 4.0.1 السطر 1 (`{digest}`) ← 4.0.2 السطر 1.** توضيح."
    fence = "`"*5
    base = v.Document(old)
    history = ["", "### 24.10 النصوص السابقة", "", entry, "", fence+"text", old, fence]

    def check(current):
        report = v.Report()
        v.check_preservation(v.Document("\n".join([current, *history])), base, report)
        return report

    assert_absent(check(old+" ويُوثق التطبيق."), "PRES-TOKEN")
    mutated = check(old.replace("ولا تُصدّر", "وتُصدّر"))
    assert_error(mutated, "PRES-TOKEN", "K01", 1)
    failure = next(e for e in mutated.errors if e["code"] == "E-PRES-TOKEN")
    assert failure["expected"] == {"ولا": 1}
    assert failure["observed"] == {}


def test_register_with_only_applicability_decided_keeps_release_snapshot(clean):
    rows = csv_dicts(clean[0]["WORK"])
    rows[0]["applicability"] = "APPLICABLE"
    report = evaluate(clean, changes={"WORK": csv_text(v.WORK_COLUMNS, rows)})
    assert v.result(report, False) == ("PASS", 0), report.errors
    assert report.checks["branch_register"]["measured"]["designed"] == 0
    assert report.checks["statements"]["measured"]["release_snapshot"] is True


def test_compatibility_lines_are_measured_and_checked(clean, clean_report):
    measured = clean_report.checks["preservation"]["measured"]
    assert measured["compatibility"] == 4
    assert sum(measured[k] for k in ("compatibility", "added", "identical", "edited")) == measured["document_lines"]
    doc = v.Document(clean[0]["DOC"])
    n = target(doc, "24.11", "| أسطر مراسي التوافق")
    ident = v.table_cells(doc.lines[n-1])[0]
    doc.lines[n-1] = cell_mutation(1, "4", "5")(doc.lines[n-1])
    assert_error(evaluate(clean, "\n".join(doc.lines)+"\n"), "STMT-COUNT", ident, n)
