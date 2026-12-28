<!-- SPDX-FileCopyrightText: 2026 Eng. Hamada Sami | SPDX-License-Identifier: Apache-2.0 | Founder & Maintainer: Eng. Hamada Sami -->
# VCGF v1.4.2 — Release checklist

Status values: DONE (verified; evidence named), NOT DONE (skipped), PENDING (not done yet). Local results are not CI results. The rules in section C of the [v1.4.0 checklist](release-checklist-v1.4.0.md) apply here too.

## A. Local checks (Windows 11, Python 3.14)

| # | Check | Status | Evidence |
|---|---|---|---|
| A1 | The new and changed tests fail on the 1.4.1 code and pass on this version | DONE | `test_enforcement.py`, `test_strict_yaml.py`, `test_workflow_permissions.py` on the 1.4.1 code: 70 failed (two slow tests left out); here: 0 failed |
| A2 | The YAML loader agrees with PyYAML on which keys collide, and returns the same data for every tracked YAML file | DONE | 30,000 random documents (20,834 with a duplicate), 0 differences; 112 of 112 tracked files equal |
| A3 | The guard blocks in every error case that the review of 1.4.1 found | DONE | `tests/scenarios/test_enforcement.py`. Compared with the 1.4.1 pattern on 10.9 million random commands: nothing that it blocked is allowed now |
| A4 | Every validator, generator check and test script that the workflows call directly | DONE | 38 of 38 commands exit with 0 |
| A5 | Full test suite | DONE | 504 passed, 0 failed, 9 skipped (POSIX file locking and FIFO). In an extracted archive without Git data: 502 passed, 11 skipped |
| A6 | The required-check program of `release.yml` accepts the real check runs of `bc5cc35` and refuses a missing, failed, foreign, skipped or running check | DONE | real data: 34 check runs accepted; the refusals are in `tests/scenarios/test_workflow_permissions.py` |

The checks ran on the tree of this version, before this page was filled in, with the owner approval of B1 simulated in a temporary copy. An AI model (Codex) reviewed the changes in four read-only rounds; the last two reported nothing that blocks the release, and small corrections followed each. That is a technical check, not the review of B3.

## B. External actions, in order

| # | Action | Owner | Status |
|---|---|---|---|
| B1 | Approve the exact list in `baseline-compatibility-v1.4.2.json` | repository owner | DONE (2026-12-28; digest `f134170d247f`; recorded in the file, not signed) |
| B2 | Push `release/v1.4.2`, open its pull request and see every check pass | maintainer | Pull request 29 is open; 22 of 22 checks passed on `8cc2854`. PENDING for the commit that is merged |
| B3 | Review by a person who is not the author, recorded on the pull request from their own account | independent reviewer | PENDING |
| B4 | Confirm the fingerprint of the signing key through a second channel, and record it | independent reviewer with the key owner | PENDING |
| B5 | Merge to `main` | repository owner | PENDING |
| B6 | Create the signed tag `v1.4.2` on the merge commit | release maintainer | PENDING |
| B7 | Run `release.yml` for the tag, review the draft, then publish it | release maintainer | PENDING |
