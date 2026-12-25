<!--
VCGF — Vibe Coding Governance Framework
SPDX-FileCopyrightText: 2026 Eng. Hamada Sami
SPDX-License-Identifier: Apache-2.0
Founder & Maintainer: Eng. Hamada Sami
Email: i@hamada.io
GitHub: https://github.com/Vibe-Coding-Commons
-->

# Contract: independent validator for Revision 4.0.2

This file is the only specification for `verify_r402_independent.py`. It was derived from the task brief for 4.0.2, the review notes on 4.0.1 and the final document. The validator reads the final Markdown, CSV and JSON files and nothing else. It must not import, execute or read any generator, any build log, or any other validator.

## 1. Command line, modes and exit codes

```text
python verify_r402_independent.py ROOT --mode {report,strict} --report FILE
       [--repo DIR] [--records DIR] [--previous DIR] [--as-of ISO8601]
```

`ROOT` is a tree in repository layout. `--repo` is a checkout used only to resolve relative file links that leave `ROOT`. `--as-of` defaults to the end of the reference date in the document header (row `التاريخ المرجعي`), in UTC, so that a run is deterministic.

| Exit | Verdict | Meaning |
| ---: | --- | --- |
| 0 | `PASS` | every mandatory check ran and passed. In `report` mode also returned for the verdicts of rows 10, 11 and 12 |
| 10 | `REJECTED` | at least one data error |
| 11 | `BLOCKED_UNDECIDED` | no data error, but a mandatory check is `UNDECIDED` or `SKIPPED` |
| 12 | `BLOCKED_MISSING_INPUT` | a required input is absent. Takes precedence over 10 and 11 |
| 13 | `REPORT_WRITE_FAILURE` | the report could not be written, in either mode |
| 70 | `TOOL_FAILURE` | an unexpected exception. Print the traceback to stderr. Never convert an exception into a rejection |

Usage errors keep the `argparse` exit code 2. For tests only, the environment variable `VCGF_INDEPENDENT_FAULT` accepts `crash` (raise an unexpected exception after loading inputs) and `hang` (sleep until killed). It has no effect when unset.

Malformed data (missing cells, missing sections, broken JSON, wrong CSV columns) must produce data errors, not exceptions. When a check cannot run because an earlier part is missing, its status is `UNDECIDED` with a `note`; it is never dropped from the report.

## 2. Report

UTF-8 JSON, LF, `ensure_ascii=false`, stable ordering, no wall-clock time and no absolute paths, so two runs on the same tree give identical bytes. Top-level keys: `$comment` (string containing `SPDX-FileCopyrightText: 2026 Eng. Hamada Sami; SPDX-License-Identifier: Apache-2.0`), `tool`, `tool_version`, `mode`, `as_of`, `verdict`, `exit_code` (the code the process returns), `inputs` (path to `{sha256, bytes}`), `checks`, `error_count`, `error_codes` (sorted, unique), `errors`.

`checks` has one entry per check of section 5, each `{status, mandatory, errors, measured, note}`; `status` is `PASS`, `FAIL`, `UNDECIDED`, `SKIPPED` or `NOT_REQUESTED` (only for the optional checks `history` and `records`). `measured` carries the numbers the check extracted. Each error is `{code, check, file, line, id, expected, observed, message}`; `file` is relative to `ROOT` with `/`; `line` is 1-based or `null`. Print one summary line to stdout: verdict, error count, codes.

**`id` of an error** names the thing that is wrong, so a reader can find it without the message: the reference, package, gate, journey, branch id, section number, `K` id, anchor, link target, tag name, JSON path or decision id. For a relation use both ends joined by `/`, the containing side first (`T01/AUD-07`, `T13/X05`, `U13-full/X05`). A clause in a table row is identified by the package or gate of that row. For JSON use `<record id or position>:<JSON path>`; for an authorisation problem `<package>/<decision id>`; for `E-DEC-RESEARCH` `<package>/<research feature>`; for `E-DEC-U49-REJECTED` the reference or journey, one error each; for `E-PRES-LOST` `base:NNNN`.

## 3. Inputs

`S` = `docs/strategy`, `H` = `docs/project-history/strategy-2026-12`.

| Key | Path | Pin |
| --- | --- | --- |
| DOC | `S/vcgf-unified-master-blueprint.ar.md` | — |
| WORK | `S/vcgf-local-branch-register.csv` | — |
| TEMPLATE | `S/branch-register/vcgf-branch-template.csv` | — |
| RUNLOG | `S/branch-register/vcgf-branch-run-log.csv` | — |
| SCHEMAS | `S/schemas/wp_record.schema.json`, `local_trace_record.schema.json`, `decision_record.schema.json` | — |
| BASE | `H/r401/revision-4.0.1.ar.md.txt` | bytes from line 12 on: `f0d0b5469b6beb8a2c04a612650684658994068ae62ffd3e3167b9e5b71e96e6` |
| BASE_REGISTER | `H/r401/vcgf-local-branch-register-4.0.1.csv` | `08265e272c31d3a9ed2c4b7305f00d39f47098f1358f9ada7d740d1eba3fb881` |
| INVOICE | `H/annex-invoice-ux-demo.html` | bytes from line 12 on: `22ca574b9e9acfefd35194ba8e6b0f023fc4466a3e7480cf49302d94497aaf1b` |

BASE is Revision 4.0.1 and is the trusted reference for "what was there before". Its payload has 8284 lines (LF-terminated). All are required.

## 4. Parsing conventions

- **Fences.** A line starting with three or more backticks or tildes opens a fence; it closes at a line made only of the same character, at least as long. Text in fences is never read as headings, tables, links, prose or decisions. **Section 24.10 holds superseded text and is excluded from every check except `preservation` and `structure`.**
- **Tables.** Split a row at `|`, except `\|` and `|` inside a code span. The section `X.Y` runs from its heading to the next heading of the same or a higher level.
- **Packages.** `W00` or `Unn`, `Unn-core`, `Unn-full`. Match the longest form. Research packages: `U39`, `U41`, `U42`, `U46-core`, `U46-full` (and bare `U46`).
- **Local references and ranges.** `Q001`, `A01`, `PS-01`, `AUD-01`, `BIN-01`, `API-01`, `IMP-01`, `NUM-01`, journeys `T01`, `X01`. `Q012–Q014` and `PS-49–PS-55` (en dash) are inclusive ranges. References may be wrapped in links (`[AUD-02–AUD-04](#op-tc-aud-02)`), in code spans, preceded by an inline anchor, or prefixed by `TC-`. The Arabic conjunction `و` may be glued to the front of a reference or package (`وU17`). `AUD-023` (three digits) is an external reference, not `AUD-02`.
- **Hash of a line** is SHA-256 of its UTF-8 text without the line break.

## 5. Checks and error codes

All checks are mandatory except `history` and `records`.

### inputs
`E-INPUT-MISSING` (absent; verdict 12), `E-INPUT-ENCODING` (not UTF-8), `E-INPUT-PIN` (a pinned hash differs).

### preservation
1. Section 24.10 has one entry per corrected base line: `**K01 · REV · 4.0.1 السطر 10 (`427be68aa4f32df5`) ← 4.0.2 السطر 12.** reason`, optionally ending with `الرموز المسقطة عمدًا: ` and a `،`-separated list of code spans, then a five-backtick `text` fence with exactly one line: the old text.
2. `E-PRES-HISTORY`: the hash prefix or the fenced text differs from that base line, a `K` id or a base line repeats, or the entry is malformed.
3. `E-PRES-LOST`: base lines not named by a history entry must all appear, unchanged and in order, in the document outside section 24.10. Report the base line number as `id` (`base:NNNN`) and attribute the loss to the line actually removed or altered, without cascading to its neighbours.
4. `E-PRES-TOKEN`: for each entry, count the critical tokens of the old text and of the current line it points to. The tokens whose count went down must equal the declared list, in both directions. Counting matters: a line that had two negations and keeps one has lost a condition. Tokens do not overlap: `Q016` is one token, not also the number 016. Critical tokens: numbers (`\d+(?:[.,]\d+)*`); the words لا ليس ليست لن لم غير دون بلا بدون ولا ولم ولن وليس NOT not as whole words; local references, packages, gates (`GATE-n`, `GATE-6+`); and upper-case constants of four or more characters (`[A-Z][A-Z_]{3,}`).
5. `E-PRES-POINTER`: the 4.0.2 line named by an entry is out of range, is identical to the old text, or falls in 24.10.
6. `E-PRES-UNMARKED-ADD`: the document lines that are neither base lines nor targets of a history entry are additions. Every run of additions (blank lines ignored) must contain the marker `إضافة 4.0.2`, or consist only of `<a id="…"></a>` lines placed before a corrected heading.
`measured`: base lines, identical, edited, document lines, declared drops per entry.

### structure
`E-STRUCT-FENCE` (unclosed), `E-STRUCT-HEADING-JUMP` (level increases by more than one), `E-STRUCT-SECTION-DUP` (a number repeated at levels 2–4), `E-STRUCT-SECTION-MISSING` (every numbered heading of level 2–4 in BASE must exist with the same number and level; also 0.7.1, 0.7.2, 22.16.1, 22.17.1, 22.17.2, 24.7.1, 24.10, 24.11, 24.12), `E-STRUCT-ANCHOR-DUP` (explicit `<a id>` repeated), `E-STRUCT-ANCHOR-LOST` (an explicit or heading anchor that BASE offered no longer resolves), `E-STRUCT-LINK` (an internal `](#x)` without a target), `E-STRUCT-TABLE` (a row whose cell count differs from its header, or a header without a separator row).
Heading anchors follow GitHub: strip links and backticks, lower-case, keep letters, marks, numbers, `-`, `_` and spaces, then spaces become `-`; repeated slugs get `-1`, `-2`.

### file_links
Relative links resolve from `S`. A target inside `ROOT` or `--repo` is fine; otherwise `E-LINK-FILE`. Without `--repo`, links not found in `ROOT` make the check `UNDECIDED`.

### matrix
Sections 22.6 (Q), 22.7 (A), 22.8 (PS), 22.11 (AUD, BIN, API, IMP, NUM): the first cell names `TC-<ref>`; the cell that contains `GATE-` names the evidence package and gate. Expected sets: Q001–Q126, A01–A12, PS-01–PS-64, AUD-01–30, BIN-01–20, API-01–30, IMP-01–25, NUM-01–15 (322).
`E-MATRIX-MISSING`, `E-MATRIX-DUP`, `E-MATRIX-UNKNOWN`, `E-MATRIX-OWNER` (package not in 23.1, or a research package), `E-MATRIX-GATE` (gate is not `GATE-<phase of the package>`), `E-MATRIX-BASE` (package or gate differs from the same row in BASE). Section 22.15: `E-MATRIX-SUMMARY` when a family×gate or package count differs from the matrix.

### packages
Main table of 23.1: package, phase, "accepted after", delivery, annex addition. Expected 66 packages and, in the second table, 5 research packages.
`E-PKG-COUNT`, `E-PKG-DUP`, `E-PKG-UNDEFINED` (dependency not defined), `E-PKG-CYCLE` (report the cycle), `E-PKG-PHASE` (depends on a later phase), `E-PKG-RESEARCH` (a research dependency without `مشروط`/`متعد` in the same parenthesis), `E-PKG-BASE` (phase or dependencies differ from BASE), `E-PKG-SUMMARY` (17.8 disagrees with 23.1, or omits a package of phases 0–2), `E-PKG-U49` (the U49 table in 15.9 disagrees with 23.1), `E-PKG-ADDENDUM` (the annex addition names some of the references or T journeys the package owns but not all of them. A package that names none is fine; extra descriptive ranges are fine).
`E-PKG-PROSE`: in prose and other tables, a statement `<package> … بعد <package list>` within one clause (no `|`, `.` or `؛` between them, short distance) must name only packages in the transitive dependencies of the subject.
`E-PKG-TEXT-RESEARCH`: in the main table of 23.1 and in 23.2, a clause (split at `؛`, `.`, ` · `) that mentions a research package, `جواز` or `passport` must qualify it with one of `RFC`, `بحث`, `مشروط`, `متعد`, `قبل أي`.

### gates
Section 23.2 has GATE-0 … GATE-6 and GATE-6+. `E-GATE-MISSING`; `E-GATE-PHASE` (a gate row names a non-research package of a later phase in its package columns); `E-GATE-U49` (GATE-2 must require U49-core with `322/322` and `control_ids`; GATE-3 must require U49-full; both need the rejection-path paragraph after the table); `E-GATE-BASE` (a condition cell that existed in BASE for that gate changed).

### reverse_index
Section 22.18 against the matrix, 14.12.2 and 14.11.2, member by member: `E-RIDX-OWNER` (reference listed under another package), `E-RIDX-MISSING`, `E-RIDX-DUP`, `E-RIDX-COUNT`, `E-RIDX-PHASE`, `E-RIDX-T`, `E-RIDX-X`.

### batches
Section 22.20. B1 = Q, B2 = PS-01–PS-35, B3 = PS-36–PS-64, B4 = AUD and BIN, B5 = API, B6 = IMP and NUM, all owned by `U11-full` (25, 14, 17, 15, 8, 14 = 93). The independent lane holds the other GATE-2 references (73; 166 in total).
`E-BATCH-MEMBER` (a reference in the wrong batch or lane), `E-BATCH-MISSING`, `E-BATCH-DUP`, `E-BATCH-COUNT` (declared count differs from members).

### journeys
14.12.2 lists for each of T01–T24 its rules, package, gate and support references; the last column of 22.11 lists T journeys per rule. 14.11.2 lists X01–X10; 14.11.3 lists OTP-01–OTP-17; INV-01–INV-09 are rows in 10.6.1 and 10.9.
`E-JRN-COUNT`, `E-JRN-T-EDGE` (the 184 rule links must agree in both directions), `E-JRN-T-OWNER` (gate is not the package's), `E-JRN-X-LINK` (a T row that names an X journey must be named by that X row), `E-JRN-X-REF` (unknown reference or package), `E-JRN-LATE` (14.13: package, gate, late rules, earliest gate and the totals 20 links and 13 journeys, recomputed), `E-JRN-BASE` (a T, X or OTP row differs from BASE), `E-JRN-TRANSFER` (22.19 has 30 rows: the 22 references and 6 journeys of `U49-full` plus Q089 and Q091 of `U43-full`; the same 28 appear in the rejection paragraph of 15.9 and in the U49 row of 22.14).

### branch_template
Exactly 966 rows = 322 references × P, N, F; columns `branch_id,ref,family,branch,evidence_wp,first_evidence_gate,rule_version`. `E-REG-COLUMNS`, `E-REG-MISSING`, `E-REG-DUP`, `E-REG-UNKNOWN`, `E-REG-FAMILY`, `E-REG-OWNER`, `E-REG-GATE`, `E-REG-ENUM` (rule_version is not a positive integer).

### branch_register
Same codes on WORK against the template, plus state rules:
- `definition_status` = `NAMED`; `applicability` ∈ `PENDING`, `APPLICABLE`, `NOT_APPLICABLE`; `design_status` ∈ `NOT_DESIGNED`, `DESIGNED`; `reevaluation` ∈ empty, `REEVALUATION_REQUIRED`, `ORPHANED` (`E-REG-ENUM`).
- `E-REG-DESIGN`: `DESIGNED` needs non-empty `input`, `runner`, `expected_effect`, `prohibited_effect`, `faulty_sample`, `evidence_plan`; report the missing field.
- `E-REG-DESIGN-HASH`: for `DESIGNED`, `design_hash` = SHA-256 of those six fields in that order joined by U+001F; empty otherwise.
- `E-REG-NA`: `NOT_APPLICABLE` needs `not_applicable_reason` and must not be `DESIGNED`; a reason without `NOT_APPLICABLE` is an error.
- `E-REG-RULE-VERSION`: a row whose `rule_version` differs from the template, or a design made under another rule version (`design_rule_version`), needs `REEVALUATION_REQUIRED`.
- A row absent from the template is accepted only as `ORPHANED`. All 966 branches of BASE_REGISTER must still exist.
`measured`: named, applicability decided, not applicable, designed, run, passed (the last two count only run-log rows for the current rule version). Never compute a percentage while any branch is `PENDING`.

### run_log
Columns `branch_id,rule_version,implementation_sha,environment_id,attempt,execution_status,test_result,observed_decision,enforcement_outcome,observed_effect,evidence_validity,conformance_status,evidence_ref,evidence_sha256,design_hash,recorded_at`. An empty log is valid. The enumerations are in 14.3, 22.16 and 12.1 of the document.
- `E-RUN-COLUMNS`, `E-RUN-ENUM`, `E-RUN-UNKNOWN-BRANCH`, `E-RUN-KEY` (repeated `branch_id, rule_version, implementation_sha, environment_id, attempt`, or attempt not a positive integer), `E-RUN-RULE-VERSION` (newer than the template).
- `E-RUN-NOT-EXECUTED`: `test_result` present while `execution_status` is not `RUN`.
- `E-RUN-EVIDENCE`: `PASS` without `implementation_sha` (40 or 64 hex), `evidence_ref`, `evidence_sha256` (64 hex) and `evidence_validity`.
- `E-RUN-CONFORMANCE`: `INCOMPLETE` or `CORRUPT` evidence with conformance other than `EVIDENCE_INVALID` (or `INDETERMINATE` when the effect is `UNKNOWN_EXTERNAL`); conformance `PASS` without `test_result` `PASS`; `ENV_UNAVAILABLE` or `NOT_RUN` with conformance other than `NOT_TESTED`.
- `E-RUN-EFFECT`: `PREVENTED` with an effect other than `NONE`; `PASS` with effect `UNKNOWN_EXTERNAL`; a `-N` branch with `PASS` and effect `WRITE_OCCURRED` or `PARTIAL`. `DENY` together with `WRITE_OCCURRED` and `FAIL` is valid data: never infer `ALLOW` from a write.
- `E-RUN-UNDESIGNED`: `RUN` for a branch that is not `DESIGNED`, or is `NOT_APPLICABLE`. A run recorded before the branch was taken out of scope stays valid history: no error when the row is `REEVALUATION_REQUIRED` and its six design fields are still filled. Such a run does not count in `run` or `passed`.

### json_contracts
Schemas must be valid draft 2020-12 and pin `record_schema_version` to one shared constant (`E-SCHEMA-INVALID`). Validate every ```` ```json ```` fence of the document that has a `record_type`, and every record given by `--records`. Use the `jsonschema` package; if it cannot be imported the check is `UNDECIDED`.
`E-JSON-SYNTAX`, `E-JSON-DUPKEY`, `E-JSON-TYPE` (unknown `record_type`), `E-JSON-SCHEMA` (with the JSON path), `E-JSON-DERIVED` (`release_authorized` or `deployment_authorized` stored), `E-JSON-CONTROL-REF` (a local reference in `control_ids`), `E-JSON-RELATION` (for `wp_record`: package, phase, gate, `depends_on`/`dependencies`, test ids agree with 23.1; for `local_trace_record`: `rule_id`, `test_id`, `work_package`, `phase_gate`, `scenario` agree with the matrix and T links), `E-JSON-STATE` (result without `RUN`; `RUN`+`PASS` without `evidence_ref`; `ACCEPTED` with a test that is not `RUN`+`PASS` or without `reviewer_id`). The document must contain at least two `wp_record` and one `local_trace_record` (`E-JSON-MISSING`).

### decisions
Table 0.7.2: `decision_id` matches `DEC-YYYY-nnn` and is unique, known type, verdict and effect status (`E-DEC-TABLE`); an `APPROVED` `document_adoption` or `phase_acceptance` needs a reviewer who is neither the approver nor the author of the change (`E-DEC-NO-REVIEWER`).

For authorisation references in records (`phase_acceptance`, `release_authorization`, `deployment_authorization`), look the id up among decision records from `--records`, evaluated at `--as-of`:
`E-DEC-UNKNOWN`, `E-DEC-TYPE` (a decision of another type; in particular phase acceptance never authorises release or deployment), `E-DEC-VERDICT` (not `APPROVED`), `E-DEC-NOT-YET`, `E-DEC-EXPIRED`, `E-DEC-REVOKED`, `E-DEC-SUPERSEDED`, `E-DEC-STATUS` (stored `effect_status` is not `EFFECTIVE`, or says `EFFECTIVE` when dates, revocation or supersession say otherwise), `E-DEC-AUTHORITY`, `E-DEC-SCOPE` (phase acceptance must cover the package or its gate through `scope.work_packages` or `scope.gates`; document adoption must name this document's SHA-256 and revision), `E-DEC-ARTIFACT` (the record's `artifact_sha256` must equal the decision's), `E-DEC-ENVIRONMENT` (same for `environment_id`), `E-DEC-RELEASE-REF` (a deployment authorisation must point to an effective release authorisation for the same artifact).
Authority names: `founder` for `annex_content_acceptance`, `document_adoption`, `u49_decision`, `research_promotion`, `remediation_approval`; `gate_owner` for `phase_acceptance`; `release_manager` for `release_authorization`; `environment_owner` for `deployment_authorization`; `decision_owner` for `exception_grant`.
`E-DEC-U49-REJECTED`: with an effective `u49_decision` whose verdict is `REJECTED`, any reference or T journey still on `U49-core` or `U49-full` is an error (28 expected on the present document; Q089 and Q091 are not affected). For a rejection "effective" means dated, not revoked, not superseded, right authority.
`E-DEC-DUP`: two decision records with the same `decision_id` (one must never silently win).
`E-DEC-RESEARCH`: a `wp_record` with status `ACCEPTED` whose dependencies in the "accepted after" column, conditional ones included and followed transitively, include a research feature without an effective, approved `research_promotion` whose `scope.features` contains it. A `DEFERRED` promotion does not count. A condition stated in the delivery column applies to a part of the package (the passport part of `U40-full` on U39): it never blocks accepting the package or those that follow it, because GATE-3 must not require an unapproved passport.

### invoice
The document embeds INVOICE in a four-backtick `html` fence. `E-INV-FENCE` (fence missing, repeated, or opening line altered), `E-INV-PAYLOAD` (the lines between the two fence lines, joined by LF and without the LF that precedes the closing fence, differ from the pinned payload, which has no final LF; report the first differing line), `E-INV-EXEC` (outside fences and code spans, any `script`, `style`, `iframe`, `object`, `embed`, `link`, `meta`, `form`, `input`, `button`, `svg` element or an `on…=` attribute). No external program may be required.

### statements
Claims the document makes about itself. `E-STMT-SCHEMA-VERSION`: the opening paragraph of 20.7 (`إصداره `x``), the `record_schema_version` row and the examples must equal the schema constant. `E-STMT-RANGE`: the ranges for `K`, `A` (additions), and `H` in 0.8 must equal the ids used in 24.10, in the `إضافة 4.0.2` markers, and in the gap table of 24.11. `E-STMT-COUNT`: the counts in 24.11 must equal the measured preservation numbers. Lines made of a compatibility anchor and the blank after it, placed before a corrected heading, have their own row (`أسطر مراسي التوافق`) and are not part of the additions row; identical + corrected + additions + compatibility lines = document lines. The first count in 22.17.1 (named) must equal the template size. The other counts of 22.17.1 describe the register at release, so compare them only while the register is in its start state (nothing decided, designed or run); afterwards raise no error and set `measured.release_snapshot` to `true`, because a team filling the register must not make the document invalid. `E-STMT-PERCENT`: no percentage in the state columns of 22.17 and 22.17.1 while a branch is `PENDING`.

### history (optional, with `--previous DIR`)
`DIR` holds an earlier WORK and RUNLOG in the same layout. `E-HIST-DESIGN`: a design field, applicability decision or reason that was filled earlier is now empty (always an error: re-evaluation keeps the data), or changed without `REEVALUATION_REQUIRED`. Under `REEVALUATION_REQUIRED` two transitions between decided states are legitimate and must not be blocked: a designed branch becomes `NOT_APPLICABLE` with a reason (`design_status` returns to `NOT_DESIGNED`, the six design fields stay filled), and a `NOT_APPLICABLE` branch becomes `APPLICABLE` (its reason is cleared). `E-HIST-BRANCH`: an earlier row disappeared. `E-HIST-RUN`: an earlier run-log row is missing or altered (the log is append-only, order kept). `E-HIST-CARRY`: a run row for a newer rule version repeats the evidence of an older one.

### records (optional, with `--records DIR`)
Every `*.json` file in `DIR`, each one record or an array of records. Unreadable files are `E-JSON-SYNTAX`. Their errors appear under `json_contracts` and `decisions`; this entry only reports how many were read.

## 6. Quality rules

Python 3.12+, standard library plus `jsonschema`. No network, no subprocess, no writes except the report. No constant list of owners, edges or batches copied from the document: extract them. The constants allowed are the ones written in this contract. SPDX header in every file. A full strict run should take under 30 seconds.
