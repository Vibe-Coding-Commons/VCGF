<!--
VCGF — Vibe Coding Governance Framework
SPDX-FileCopyrightText: 2026 Eng. Hamada Sami
SPDX-License-Identifier: Apache-2.0
Founder & Maintainer: Eng. Hamada Sami
Email: i@hamada.io
GitHub: https://github.com/Vibe-Coding-Commons
-->

# VCGF 1.4.2 — Duplicate YAML keys rejected, guard hook fails closed, stricter release checks

**Status:** a signed release once it is listed on the [Releases page](https://github.com/Vibe-Coding-Commons/VCGF/releases), a release candidate until then. This source records no independent human review; if there is one, the release page links to it
**Date:** 2026-12-27
**Release type:** patch over [v1.4.0](https://github.com/Vibe-Coding-Commons/VCGF/releases/tag/v1.4.0). v1.4.1 has a signed tag but no published release; this version contains it and corrects it
**Languages:** English (this page) | [العربية](https://github.com/Vibe-Coding-Commons/VCGF/blob/main/docs/quality/v1.4/release-notes-v1.4.2.ar.md)

## Summary

This patch fixes the gaps G25 and G29 of the strategy document (Revision 4.0.2, section 3) and the defects that a review of v1.4.1 found. No control, profile, schema, contract or routing rule changes.

## What changed since 1.4.0

| Area | 1.4.0 | 1.4.2 |
|---|---|---|
| Duplicate YAML keys (G25) | A key defined twice loaded without a message and the last definition won. | `runtime/strict_yaml.py` rejects a duplicate key at any depth and names both positions. Every YAML load in `runtime/` and `scripts/` uses it. |
| Applicability matrix (G25) | VCGF-UX-001 to VCGF-UX-004 were defined twice with identical text. | One definition each. The loaded data is the same: 88 controls. |
| Governance guard hook | An internal error ended in exit code 1. Claude Code runs the call on that code. | Every error while it decides, every call that cannot be read and an unusable protection list end in a `block` decision and exit code 2. |
| CI permission (G29) | `supply-chain.yml` gave `security-events: write` to every job. | Every workflow is `contents: read`. Two jobs hold one write permission each: `codeql` and `draft-release`. |
| Release workflow | It counted successful checks. | It names each required check, accepts only a signed tag on `main`, runs only from `main`, builds from the verified commit and checks that the remote tag did not change. |

## What changed since the v1.4.1 tag

| Defect in 1.4.1 | Correction |
|---|---|
| With an approval record set, an error in the approval check ended in exit code 1. A duplicate key in the control catalog was a new way to reach it. | The guard blocks on every error while it decides. |
| If the error message had characters that the output encoding cannot print, such as an Arabic folder name on a Western Windows code page, the guard ended in exit code 1. | The decision is printed as ASCII JSON. |
| An empty protection list allowed every edit. | An empty or malformed list blocks every edit, the canonical paths stay protected without the list, and the release gate rejects it. |
| A very long command could keep the guard busy past its time limit. | Each command is read once. |
| The pre-commit hook missed a protected file that was renamed out of its folder or had a name that Git quotes. | It lists both. |
| A duplicate written as `!!value name` beside `name` was not found. | Keys are compared after YAML has resolved them, also in an ordered map (`!!omap`). |
| The permission test did not read `.yaml` files or a write permission inherited from the workflow. | Both are checked. |
| A protected baseline file could change if a matching line was added to an earlier compatibility record. | The test pins the digest of every earlier record. |

Each correction has a test that fails without it.

## Compatibility

- A YAML file with a duplicate key that loaded before is now an error. No YAML file tracked in this repository has one.
- Merge keys keep their YAML meaning. Writing `<<` twice in one mapping is an error; use `<<: [*a, *b]`. A quoted `"<<"` is an ordinary key.
- The guard now blocks edit tools that name their target in a field it does not know. The reason in its answer says so.
- `"onFailure": "block"` in the Claude Code example needs version 2.1.295 or later. With it, a wrong Python command in your settings blocks every edit and shell command.

## Known limits

- The guard does not see which files an ordinary shell command writes and does not protect its own script. It reads commands as text, so one that only mentions `rm -rf` is blocked too. It was not tried on a live Claude Code session.
- The duplicate-key check covers YAML, not JSON.
- G26, G27 and G28 stay open. They need a new revision of the frozen Smart UI package. [What to do until then](https://github.com/Vibe-Coding-Commons/VCGF/blob/main/docs/smart-ui-known-limits.md).
- Any failed or running check on the tagged commit stops the draft, also one that is not on the list of required checks. Repeat that check or repair it, then start `release.yml` again.
- `release.yml` cannot tell whether a person reviewed the release or confirmed the fingerprint of the signing key. Finding V13-002 stays open until both are recorded.
- The backup example under `examples/integrations/` needs POSIX file locking. Its 8 tests and one FIFO test run on Linux and are skipped on Windows.
- Local checks validate the framework source only. They do not certify an application that uses VCGF.

## Verification

Results are in the [release checklist](https://github.com/Vibe-Coding-Commons/VCGF/blob/main/docs/quality/v1.4/release-checklist-v1.4.2.md). After publication:

1. Import the public key once: `gpg --import .github/release-keys/hamada-sami.asc`. Compare its fingerprint with `34F67848A2007128D936894E0C5CE633105C6627` and, if you can, with the owner through another channel. Then `git fetch --tags && git tag -v v1.4.2` reports a good signature from that key.
2. `sha256sum -c SHA256SUMS.txt` reports `OK` for every downloaded asset.
3. `python scripts/validate-version.py` prints `PASS validate-version` inside the archive.
