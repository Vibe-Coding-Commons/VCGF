<!--
VCGF — Vibe Coding Governance Framework
SPDX-FileCopyrightText: 2026 Eng. Hamada Sami
SPDX-License-Identifier: Apache-2.0
Founder & Maintainer: Eng. Hamada Sami
Email: i@hamada.io
GitHub: https://github.com/Vibe-Coding-Commons
-->

# VCGF 1.4.1 — Duplicate YAML keys rejected, CI permission narrowed

**Status:** a signed release once it is listed on the [Releases page](https://github.com/Vibe-Coding-Commons/VCGF/releases), a release candidate until then; not independently reviewed
**Replaced by:** [v1.4.2](release-notes-v1.4.2.md). v1.4.1 has a signed tag but no published release. A review after the tag found that the guard hook does not block on every error and that a duplicate key with a YAML value tag is missed.
**Date:** 2026-12-26
**Release type:** patch over [v1.4.0](https://github.com/Vibe-Coding-Commons/VCGF/releases/tag/v1.4.0)
**Languages:** English (this page) | [العربية](https://github.com/Vibe-Coding-Commons/VCGF/blob/main/docs/quality/v1.4/release-notes-v1.4.1.ar.md)

## Summary

This patch fixes two gaps that the strategy document (Revision 4.0.2, section 3) lists as G25 and G29. No control, profile, schema, contract or routing rule changes.

## What changed and why

| Area | 1.4.0 | 1.4.1 |
|---|---|---|
| Duplicate YAML keys (G25) | A key defined twice loaded without a message and the last definition won. Changing the first definition of VCGF-UX-001 in `spec/applicability-matrix.yaml` had no effect, and the validator passed. | `runtime/strict_yaml.py` rejects a duplicate key at any depth, whether the definitions are identical or different, and names both positions. Every YAML load in `runtime/` and `scripts/` uses it. |
| Applicability matrix (G25) | VCGF-UX-001 to VCGF-UX-004 were defined twice with identical text. | One definition each. The loaded data is the same before and after: 88 controls. |
| CI permission (G29) | `supply-chain.yml` gave `security-events: write` to every job. The job that installs the dependencies did not need it. | The workflow level is `contents: read`. Only the `codeql` job can write security events. A test covers the permissions of every workflow. In the [GitHub run](https://github.com/Vibe-Coding-Commons/VCGF/actions/runs/51873405673) of commit `4b653c4` the dependency job passed with a read-only token and CodeQL uploaded its results. |
| Governance guard hook | If `platforms/enforcement-matrix.yaml` could not be loaded, the hook ended with exit code 1, which is not the block code. | The hook prints a `block` decision and exits with code 2. |

The release also adds the strategy document Revision 4.0.2 with its evidence. Adding the document does not adopt it.

## Compatibility

- A YAML file with a duplicate key that loaded before is now an error. No YAML file tracked in this repository has one.
- Merge keys keep their YAML meaning: a key written in a mapping overrides the same key arriving through `<<`. Writing `<<` twice in one mapping is an error; use `<<: [*a, *b]`.
- `runtime/strict_yaml.py` raises `DuplicateKeyError`, which is both a `ValueError` and a `yaml.YAMLError`.

## Known limits

- G26, G27 and G28 stay open. They need a new revision of the frozen Smart UI package.
- No non-author has reviewed this candidate. Finding V13-002 stays open.
- Local checks validate the framework source only. They do not certify an application that uses VCGF.

## Verification

Results are in the [release checklist](https://github.com/Vibe-Coding-Commons/VCGF/blob/main/docs/quality/v1.4/release-checklist-v1.4.1.md). After publication:

1. `git fetch --tags && git tag -v v1.4.1` reports a good signature from a key in `.github/release-keys/`.
2. `sha256sum -c SHA256SUMS.txt` reports `OK` for every downloaded asset.
3. `python scripts/validate-version.py` prints `PASS validate-version` inside the archive.
