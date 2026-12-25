<!--
VCGF — Vibe Coding Governance Framework
SPDX-FileCopyrightText: 2026 Eng. Hamada Sami
SPDX-License-Identifier: Apache-2.0
Founder & Maintainer: Eng. Hamada Sami
Email: i@hamada.io
GitHub: https://github.com/Vibe-Coding-Commons
-->

# أرشيفات تبقى خارج المستودع

يمنع المستودع ملفات ZIP: يستبعدها `.gitignore`، ويرفضها `scripts/validate-repository-structure.py` في بوابة الإصدار. لذلك توجد الملفات التالية في حزمة التسليم `VCGF-docs-strategy-2026-12-r4.0.2.zip` وحدها، ولا تنسخها أداة الدمج. هذا السجل يثبت هويتها لمن يقرأ المستودع.

| الملف | ما هو | البايتات | SHA-256 |
| --- | --- | ---: | --- |
| `inputs/revision-4.0-independent-audit-evidence.zip` | أدلة التدقيق المستقل على Revision 4.0 | 2,656,513 | `a24f0b37765bf5b91e6b924a23fc9d6113d1cb13b10f986ced68d6542e597d22` |
| `r401/VCGF-docs-strategy-2026-12-r4.zip` | حزمة 4.0.1 الأصلية ذات 42 ملفًا | 1,812,652 | `5061505b8e0f590f7b5f57282ebe2a56113e64a96e870ace435435aba77c440b` |
| `r401/VCGF_401_AR.zip` | مذكرة المراجعة على 4.0.1 كما وصلت | 10,266 | `e9c2be36d5a87c525e9271161e528df6dfe9d74f1e231dc6d37f5c6c9ce9d237` |

**ما يوجد في المستودع من محتواها.** نص 4.0.1 الكامل ومذكرة المراجعة موجودان نصًا خامًا في `r401/`، وتتحقق الأدوات من بصمة نص 4.0.1. ومن ملفات حزمة 4.0.1 الـ42 يوجد 41 ملفًا مفردًا في هذا المجلد بالبايتات نفسها. فلا يعتمد أي تحقق داخل المستودع على فك أرشيف.

**ما لا يوجد إلا داخلها.** صيغة 4.0.1 من `README.md` هذا المجلد، لأنه حُدّث بعدها، وملفات أدلة التدقيق المستقل على 4.0 الـ46 كلها. حذف حزمة التسليم يُفقد هذه الملفات، فاحفظها مع أصول الإصدار.
