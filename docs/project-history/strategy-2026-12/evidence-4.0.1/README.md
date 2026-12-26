<!--
VCGF — Vibe Coding Governance Framework
SPDX-FileCopyrightText: 2026 Eng. Hamada Sami
SPDX-License-Identifier: Apache-2.0
Founder & Maintainer: Eng. Hamada Sami
Email: i@hamada.io
GitHub: https://github.com/Vibe-Coding-Commons
-->

# أدلة بناء Revision 4.0.1 وتدقيقها

يحفظ هذا المجلد ما يلزم لإعادة بناء [Revision 4.0.1](../../../strategy/vcgf-unified-master-blueprint.ar.md) من مصادرها المؤرشفة، ثم إعادة تدقيقها. يعالج الملاحظة D01 في التدقيق المستقل. لا تشغّل الأدوات شيفرة المستودع، وتقرأ الملفات فقط.

## المحتوى

| الملف | ما هو |
| --- | --- |
| `tools/r3parse.py` | قراءة Revision 3.0 وتصنيف كل سطر بحسب مصدره، ومسارات العمل |
| `tools/build_r4.py` | البناء: يجمع المتن 1.1.0 والملاحق ونص Revision 3.0، ويكتب سجل مصدر كل سطر |
| `tools/r4_auth.py` و`tools/auth_blocks.py` و`tools/blocks401.py` و`tools/r401.py` و`tools/r4_verify.py` | قواعد الدمج والتصحيح والإحالات، والنصوص المؤلفة، والجداول المولدة |
| `tools/audit_r401.py` | التدقيق المستقل عن البناء: اكتمال النقل لكل مصدر، والبنية، وسلامة الخطة |
| `logs/line-provenance.csv` | لكل سطر في الوثيقة مصدره: `M110:n` أو `R3:n` أو `SQ:n` وأمثالها، أو `authored`. النجمة بعد `R3:n` تعني سطرًا أُعيد تركيبه من صف مدمج |
| `logs/dropped.tsv` | كل سطر من Revision 3.0 لم يُنقل، وسببه |
| `logs/line_changed.tsv` و`logs/fix_*.tsv` و`logs/ref.tsv` | كل سطر صُحح، ونوع التصحيح، وكل إحالة رقمية أُعيد توجيهها |
| `logs/numap.json` و`logs/secmap.json` | خريطة الترقيم من Revision 3.0 |
| `logs/merges.json` و`logs/master_patched.json` | نطاقات الدمج التعزيزي، وأسطر المتن 1.1.0 التي رُقّعت |
| `audit.json` | نتيجة آخر تدقيق |

## إعادة البناء والتدقيق

```text
# من جذر المستودع
W=/tmp/r4work; mkdir -p $W/in $W/build
H=docs/project-history/strategy-2026-12
cp -r $H/evidence-4.0.1/tools $W/tools
tail -n +12 $H/revision-3.0.ar.md            > $W/in/r3.md
tail -n +12 $H/revision-2.0.ar.md            > $W/in/r2.md
tail -n +12 $H/annex-software-quality.ar.md  > $W/in/quality.md
tail -n +12 $H/annex-adaptive-ux.ar.md       > $W/in/adaptive.md
tail -n +12 $H/annex-platform-settings.ar.md > $W/in/settings.md
tail -n +12 $H/annex-operations-governance.ar.md > $W/in/ops.md
tail -n +12 $H/annex-invoice-ux-demo.html    > $W/in/demo.html
tail -n +12 $H/master-blueprint-1.1.0.ar.md.txt > $W/in/master-1.1.0.md
cd $W
R4_WORKDIR=$W python3 tools/build_r4.py && R4_WORKDIR=$W python3 tools/audit_r401.py
R4_WORKDIR=$W python3 tools/build_r4.py && R4_WORKDIR=$W python3 tools/audit_r401.py
sha256sum build/vcgf-unified-master-blueprint.ar.md build/vcgf-local-branch-register.csv
```

يلزم تشغيل البناء ثم التدقيق مرتين، لأن جدول الحفظ في القسم 24 يُملأ من نتيجة التدقيق السابقة. البصمتان المتوقعتان:

- الوثيقة: `f0d0b5469b6beb8a2c04a612650684658994068ae62ffd3e3167b9e5b71e96e6`
- سجل الفروع: `08265e272c31d3a9ed2c4b7305f00d39f47098f1358f9ada7d740d1eba3fb881`

أُجريت هذه الإعادة في مجلد نظيف من الأرشيف وحده، فنتجت الوثيقة وسجل الفروع بالبصمتين نفسيهما.

## حدود ما تثبته

- التدقيق يثبت النقل والبنية وسلامة الخطة آليًا. لا يثبت صواب كل قرار هندسي.
- يعتمد المدقق على سجلات البناء في تصنيف ما لم يُنقل حرفيًا، فاستقلاله جزئي. يستطيع المراجع فحص هذه السجلات سطرًا سطرًا.
- الأدوات تحتاج Python 3 ومكتبته القياسية فقط.
