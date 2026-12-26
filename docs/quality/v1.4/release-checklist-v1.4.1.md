<!-- SPDX-FileCopyrightText: 2026 Eng. Hamada Sami | SPDX-License-Identifier: Apache-2.0 | Founder & Maintainer: Eng. Hamada Sami -->
# VCGF v1.4.1 — Release checklist (candidate; not signed, not published)

Status values: DONE (verified; evidence named), PENDING (not done yet). Local results are not CI results. The rules in section C of the [v1.4.0 checklist](release-checklist-v1.4.0.md) apply here too.

## A. Local checks (Windows 11, Python 3.14)

The full suite and the CI commands ran on the candidate tree after the owner approved the compatibility record (B1).

| # | Check | Status | Evidence |
|---|---|---|---|
| A1 | The new tests fail on the 1.4.0 code and pass on the candidate | DONE | 17 failures before the fix, 0 after: `tests/scenarios/test_strict_yaml.py`, `tests/scenarios/test_workflow_permissions.py` |
| A2 | The applicability matrix loads to the same data before and after the second block is removed | DONE | 88 controls, equal content and order; `spec/runtime-registry.json` unchanged |
| A3 | The strict loader returns what `yaml.safe_load` returns for every tracked YAML file | DONE | 112 files |
| A4 | Every validator, generator check and test script that the workflows call directly | DONE | 38 of 38 commands exit with 0 |
| A5 | Full test suite | DONE | 454 passed, 0 failed, 22 skipped |
| A6 | Any wider workflow permission fails the permission test | DONE | three changes tried, three failures |

## B. External actions, in order

| # | Action | Owner | Status |
|---|---|---|---|
| B1 | Approve the scope of `baseline-compatibility-v1.4.1.json` | repository owner | DONE (2026-12-26; recorded in the file, not signed) |
| B2 | Merge pull request 25 (strategy document), which this candidate is based on | repository owner | PENDING |
| B3 | Push `release/v1.4.1`, open its pull request and see every check pass. For G29, confirm that the dependency job passes and that CodeQL uploads its results | maintainer | PENDING |
| B4 | Review by a non-author | repository owner | PENDING (finding V13-002 is open) |
| B5 | Merge to `main` | repository owner | PENDING |
| B6 | Create the signed tag `v1.4.1` on the merged commit | release maintainer | PENDING |
| B7 | Run `release.yml` for the tag, review the draft, then publish it | release maintainer | PENDING |
