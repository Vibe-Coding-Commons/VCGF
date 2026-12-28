<!--
VCGF — Vibe Coding Governance Framework
SPDX-FileCopyrightText: 2026 Eng. Hamada Sami
SPDX-License-Identifier: Apache-2.0
Founder & Maintainer: Eng. Hamada Sami
Email: i@hamada.io
GitHub: https://github.com/Vibe-Coding-Commons
-->

# Smart UI settings: known limits

[العربية](smart-ui-known-limits.ar.md)

**Read this if** you copy `packs/ux/smart-ui/schemas/central-settings.schema.json` into your application or validate your own settings with it. If you only use the Smart UI standards as guidance, nothing here affects you.

The schema accepts some values that have no defined meaning. The package is frozen, so the schema stays as it is until the package gets a new revision. Nothing in this repository runs an application from these settings; the shipped example is `assessment-only` with no component enabled.

| Gap | What the schema accepts | What could go wrong |
|---|---|---|
| G26 — zero and limits | `0` in 37 of the 45 numeric settings, and no maximum in any of those 37. `previewRows` may be larger than `maxRows` | One reader treats zero as "nothing allowed", another as "no limit". This also affects `otpExpirySeconds`, `maxFileBytes` and `bulkMaxRecords` |
| G27 — policies are free text | Any non-empty text in 132 settings, for example `duplicatePolicy`, `transactionMode`, `exportScope`, `formulaPolicy`, `mfaPolicy` and `sessionPolicy` | A typing error in a security policy passes validation, and the application decides what it means |
| G28 — formats and retention | An empty `allowedFormats` list, or any format name such as `exe`. `retentionDays` from 0 with no maximum | An empty list may be read as "all formats". Audit evidence may be deleted together with a temporary file |

## What to do in your application

1. Reject `0` in every numeric setting unless you have written down what it means there. Set a maximum for each one.
2. Keep a list of the values you support for each policy setting. Reject every other value before any write or export.
3. Switch import off with its own setting. Do not use an empty format list or a zero for that.
4. Reject an empty `allowedFormats` list, and accept only formats that your import code is tested with.
5. Keep separate retention periods for temporary files, reports and audit evidence.
6. Test each rule with a value that must be refused.

These gaps are recorded in section 3 of the [strategy document](strategy/vcgf-unified-master-blueprint.ar.md) (Arabic). A stricter schema rejects values that were accepted before, so it needs a new package revision with a check for existing settings.
