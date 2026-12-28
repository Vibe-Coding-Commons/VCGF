<!--
SPDX-FileCopyrightText: 2026 Eng. Hamada Sami
SPDX-License-Identifier: Apache-2.0
-->
# Release signer keys

This directory holds the ASCII-armoured OpenPGP **public** keys (`*.asc`) of the
VCGF release maintainers who are allowed to sign release tags. The
`Draft release for a signed tag` workflow (`.github/workflows/release.yml`)
imports every `*.asc` file found here into an empty keyring and then runs
`git tag -v <tag>`, so a tag is accepted only when it carries a valid signature
from one of these keys.

## Current state

One signer key is enrolled:

| File | Fingerprint | Enrolled | Independent fingerprint confirmation |
|---|---|---|---|
| `hamada-sami.asc` (RSA 3072, `i@hamada.io`) | `34F6 7848 A200 7128 D936 894E 0C5C E633 105C 6627` | 2026-10-26, commit `73b41c3`, pushed directly to `main` | **None recorded** (finding V13-002) |

- The key was enrolled without the confirmation that step 3 below requires. This
  is a recorded deviation, not an exception to the rule. A later confirmation is
  recorded in the table with its own date; it does not change how the key was
  enrolled.
- The workflow checks the tag signature against the keys that `main` holds in
  this directory. It does **not** check that a fingerprint was confirmed or that
  a release was reviewed: both are human steps, and a draft can be produced
  without them.
- With no `*.asc` file here, the workflow fails at the "Import allowed signer
  keys" step by design.

## Adding a key

1. Export the public key only: `gpg --armor --export <FINGERPRINT> > .github/release-keys/<github-handle>.asc`.
2. Open a pull request that adds the file and names the full 40-character
   fingerprint in its description.
3. An independent reviewer confirms the fingerprint before the pull request is
   merged. The reviewer verifies it through a channel other than the pull request
   itself (for example a signed message or a direct conversation with the key
   owner) and states the confirmed fingerprint in the review. Never commit a
   private key or a key without a confirmed fingerprint.

## Signing tags

Release tags must be created as signed annotated tags, for example
`git tag -s vX.Y.Z -m "VCGF vX.Y.Z"`, with the signing key listed here. The
release workflow never creates or moves tags; it only drafts a release for an
already signed tag, and publishing the draft remains a manual action after
independent review.
