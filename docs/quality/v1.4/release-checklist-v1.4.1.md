<!-- SPDX-FileCopyrightText: 2026 Eng. Hamada Sami | SPDX-License-Identifier: Apache-2.0 | Founder & Maintainer: Eng. Hamada Sami -->
# VCGF v1.4.1 — Release checklist

Status values: DONE (verified; evidence named), NOT DONE (skipped), PENDING (not done yet). Local results are not CI results. The rules in section C of the [v1.4.0 checklist](release-checklist-v1.4.0.md) apply here too.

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
| B1 | Approve the scope of `baseline-compatibility-v1.4.1.json` | repository owner | DONE for the source merged in B4 (2026-12-26; recorded in the file, not signed) |
| B2 | Merge pull request 25 (strategy document), which this candidate is based on | repository owner | DONE (2026-12-26, merge commit `ee9ffe0`) |
| B3 | Push `release/v1.4.1`, open its pull request and see every check pass | maintainer | DONE (2026-12-26, pull request 26, 22 of 22 checks on `4b653c4`). For G29, [Supply chain run 51873405673](https://github.com/Vibe-Coding-Commons/VCGF/actions/runs/51873405673): the dependency job passed with `Contents: read` only, and CodeQL uploaded its results |
| B4 | Merge to `main` | repository owner | DONE (2026-12-26, merge commit `fafd7f3`; its tree is identical to `4b653c4`) |
| B5 | Review by a non-author | repository owner | NOT DONE (merged without it by owner decision; finding V13-002 is open) |
| B6 | Update the READMEs, the notes and this checklist; approve the refreshed compatibility record; merge | repository owner | DONE (2026-12-26, pull request 27, 22 of 22 checks on `9dc5971`, merge commit `1b95ac9`) |
| B7 | Set `release_status: stable` in `VCGF-MANIFEST.yaml`, so that the signed source does not call itself a candidate; approve the refreshed record; merge | repository owner | DONE (2026-12-26, pull request 28, 22 of 22 checks on `d832e9e`, merge commit `bc5cc35`) |
| B8 | Create the signed tag `v1.4.1` on the merge commit of B7 | release maintainer | DONE (2026-12-26, tag object `142da27` on `bc5cc35`; 34 of 34 checks) |
| B9 | Run `release.yml` for the tag, review the draft, then publish it | release maintainer | NOT PUBLISHED. The draft was created (run 51930186433) and its archives were rebuilt from the tag with the same digests. A review after the tag found defects in the guard hook and the YAML loader; v1.4.2 replaces this version |
