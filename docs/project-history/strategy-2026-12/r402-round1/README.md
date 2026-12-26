<!--
VCGF — Vibe Coding Governance Framework
SPDX-FileCopyrightText: 2026 Eng. Hamada Sami
SPDX-License-Identifier: Apache-2.0
Founder & Maintainer: Eng. Hamada Sami
Email: i@hamada.io
GitHub: https://github.com/Vibe-Coding-Commons
-->

# الجولة الأولى من Revision 4.0.2

هذه نسخة 4.0.2 كما وصلت في حزمة الانطلاق، قبل مراجعتها في الجولة الثانية. تُحفظ للتتبع ولا تُنفَّذ. الوثيقة النافذة في `docs/strategy/`.

| الملف | ما هو |
| --- | --- |
| `revision-4.0.2-round1.ar.md.txt` | الوثيقة ببصمتها `f39fae0ac9f36f91b00b546bf5aec3b0eebebecdb81bf5fd2cd5685bd888ea18`؛ البايتات الأصلية من السطر 12 |
| `revision-4.0.2-round1-audit.ar.md` | تقرير الجولة الأولى كما صدر |
| `results/` و`logs/` | نتائجها وسجلاتها. شُغّلت على Linux مع pandoc، وتخص وثيقة الجولة الأولى وحدها |
| `tools-round1-to-round2.diff` | كل تغيير في الأدوات بين الجولتين |

أداة `mutate_r402.py` وأدوات البناء من الجولة الأولى موجودة في `evidence-4.0.2/tools/` بعد التصحيح. لاستعادة صيغتها السابقة طبّق الفرق معكوسًا من داخل `evidence-4.0.2/tools/`: `patch -R -p2 < ../../r402-round1/tools-round1-to-round2.diff`.
