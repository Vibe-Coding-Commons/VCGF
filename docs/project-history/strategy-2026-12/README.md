<!--
VCGF — Vibe Coding Governance Framework
SPDX-FileCopyrightText: 2026 Eng. Hamada Sami
SPDX-License-Identifier: Apache-2.0
Founder & Maintainer: Eng. Hamada Sami
Email: i@hamada.io
GitHub: https://github.com/Vibe-Coding-Commons
-->

# أرشيف مصادر المخطط الموحد — ديسمبر 2026

هذا المجلد أرشيف للتتبع فقط. المرجع التشغيلي الوحيد هو [المخطط الرئيسي الموحد](../../strategy/vcgf-unified-master-blueprint.ar.md). لا تُنفَّذ خطط هذه المصادر بوصفها backlog إضافيًا، وعند أي تعارض يحسمه المخطط الرئيسي وسجل القرارات فيه.

## الملفات المؤرشفة

كل ملف مصدر يبدأ بترويسة SPDX من 11 سطرًا يفرضها `scripts/validate-attribution.py`. البايتات الأصلية تبدأ من السطر 12 دون أي تعديل.

| المعرّف | الملف | الوصف | البايتات الأصلية | SHA-256 للبايتات الأصلية |
| --- | --- | --- | ---: | --- |
| A | [source-a-strategic-report.ar.md](source-a-strategic-report.ar.md) | التقرير الاستراتيجي الأول (رؤية ومعمارية وسجل ميزات F01–F32) | 91,178 | `34597f49fdc96b048aea827161b8d1444207119f3e0990a14d5a8c2fcd578917` |
| B | [source-b-technical-report.ar.md](source-b-technical-report.ar.md) | التقرير الفني المبني على فحص ساكن للمستودع عند `cd6c2d5` (فجوات G1–G15 وميزات F1–F20) | 67,875 | `bb51adef3f09d6782d8c73743485ab6eeebb596d878d1765f66eac165ea0d2a9` |
| C | [source-c-merged-technical-report.ar.md](source-c-merged-technical-report.ar.md) | النسخة الفنية الموسعة: B بعد دمج أطر A فيه (فجوات G1–G19 وميزات F1–F31 بترقيم جديد). فهرس F→U في القسم 15.5 من المخطط الرئيسي | 109,896 | `54f6cd548e3ca35b1a0a2e6a21f1d4ed072f297de1577ef8c90dc721c9bc9c69` |
| R2 | [revision-2.0.ar.md](revision-2.0.ar.md) | Revision 2.0 كاملة، ومنها ملاحقها A وB وC | 514,265 | `629e9c71caf58d75f23f0ebe37a196ae2058b2e6b3171df59e2d935c3e7e6385` |
| R3 | [revision-3.0.ar.md](revision-3.0.ar.md) | Revision 3.0: دمج سابق للملاحق بأداة أخرى، ومنه سجل صيغ R2 المستبدلة. دُققت في Revision 4.0 (C51–C66) | 1,328,307 | `1476440db0d59b10357f6ebaf3594715b57658755b7946ff9d1bb75579ecb4df` |
| SQ | [annex-software-quality.ar.md](annex-software-quality.ar.md) | دليل حوكمة التطوير وجودة البرمجيات: 18 محورًا و126 بندًا | 92,522 | `b8050808ac27d501d88aa29a26f71de99b0c6dac1cb4798fbd0f680a26e4fb87` |
| UX | [annex-adaptive-ux.ar.md](annex-adaptive-ux.ar.md) | ملحق التجربة المتكيّفة للجوال والتابلت: A01–A12 | 40,844 | `a674f078cd4e89d7e40cf1438d1083b4f64f6ff8f2b45f14e0defaa09ecb2bd9` |
| INV | [annex-invoice-ux-demo.html](annex-invoice-ux-demo.html) | نموذج الفواتير التفاعلي (HTML وCSS وJavaScript) | 23,869 | `22ca574b9e9acfefd35194ba8e6b0f023fc4466a3e7480cf49302d94497aaf1b` |
| PS | [annex-platform-settings.ar.md](annex-platform-settings.ar.md) | ملحق إعدادات المنصات المتوسطة والكبيرة: PS-01–PS-64 | 123,340 | `d7c164079f1ebf18f95cc5a71d78024daa9357b0c6572ae3425c2815483a17e1` |
| OPS | [annex-operations-governance.ar.md](annex-operations-governance.ar.md) | ملحق حوكمة العمليات والتكاملات والاستيراد والترقيم: 120 قاعدة وT01–T24 | 174,385 | `2b4ac24ec8d35cb085b09ebd03e95d93b8e3770157fe0a9b39521ce08040b19a` |
| R4.0 | [revision-4.0.ar.md.txt](revision-4.0.ar.md.txt) | Revision 4.0 قبل معالجة التدقيق المستقل، نصًا خامًا لا يُعرض | 1,097,408 | `4745e9f39a103016e8ec54125f0fa76115c34fa0bc8f16e58cb3211ad2e19ed0` |
| M110 | [master-blueprint-1.1.0.ar.md.txt](master-blueprint-1.1.0.ar.md.txt) | المخطط الرئيسي الموحد 1.1.0، نصًا خامًا لا يُعرض لأن روابطه النسبية لا تصح من هنا | 243,052 | `b597f25b35cf859f58bb57631f956af85777328d0403af46693cd238d5f4b603` |

للتحقق من ملف:

```text
tail -n +12 docs/project-history/strategy-2026-12/source-a-strategic-report.ar.md | sha256sum
tail -n +12 docs/project-history/strategy-2026-12/source-b-technical-report.ar.md | sha256sum
tail -n +12 docs/project-history/strategy-2026-12/source-c-merged-technical-report.ar.md | sha256sum
tail -n +12 docs/project-history/strategy-2026-12/revision-3.0.ar.md | sha256sum
```

الأمر نفسه يصلح لكل ملف في الجدول، ومنها ملف HTML وملفا `.txt`.

## تقارير المراجعة والأدلة

| الملف | ما هو |
| --- | --- |
| [revision-4.0-audit.ar.md](revision-4.0-audit.ar.md) | تدقيق Revision 4.0 الذي أجراه مؤلفها، محفوظ كما صدر |
| [revision-4.0.1-audit.ar.md](revision-4.0.1-audit.ar.md) | معالجة الملاحظات D01–D30 للتدقيق المستقل، وإعادة تدقيق Revision 4.0.1، والتقييم |
| [evidence-4.0.1/README.md](evidence-4.0.1/README.md) | أداتا البناء والتدقيق وسجلاتهما، وطريقة إعادة البناء من هذا الأرشيف وحده |
| [revision-4.0.2-audit.ar.md](revision-4.0.2-audit.ar.md) | تقرير Revision 4.0.2 بجولتيها، ونتائج الاختبارات والقيود |
| [evidence-4.0.2/README.md](evidence-4.0.2/README.md) | أدوات 4.0.2، والمدققان، وعينات القبول، وأمر واحد يعيد كل النتائج |
| [r402-round1/README.md](r402-round1/README.md) | الجولة الأولى من 4.0.2 محفوظة كما وصلت |
| `r401/` | نص 4.0.1 وسجلها بايتيًا، ومذكرة المراجعة عليها، وتكليف 4.0.2 |
| [ARCHIVES-OUTSIDE-REPO.md](ARCHIVES-OUTSIDE-REPO.md) | أرشيفات ZIP الأصلية: في حزمة التسليم وحدها، ببصماتها |

ليست هذه مصادر مؤرشفة، بل سجلات مراجعة.

## مصادر لم تُؤرشف هنا

| المصدر | السبب | البصمة |
| --- | --- | --- |
| المخطط الموحد السابق (Unified Master Blueprint، 3,176 سطرًا) | حلّ محلّه المخطط الرئيسي الحالي. متنه التشغيلي مدمج بعد التصحيح، وملحقاه هما الملفان A وB أعلاه | `a47f2cd123ec10c05866dcca84fcfb2690ba36f4a6815e027c73da8ca6f717ae` |

## حدود هذا الأرشيف

- البصمات تثبت سلامة البايتات منذ الأرشفة فقط. لا تثبت صحة المحتوى، ولا هوية المؤلف، ولا توقيعًا.
- المصدر C هو النسخة المدمجة من وثيقة Claude Docs بتاريخ 2026-12-13، وقد أُرفق ملحقًا في Revision 2.0.
- المصدر A يحتوي معرفات استشهاد من محادثة أخرى (مثل `turn403894view2`) لا يمكن فتحها خارجها. أُبقيت كما هي لأن الملف محفوظ حرفيًا.
- أرقام المصدر B ناتجة عن فحص ساكن عند `cd6c2d5` بتاريخ 2026-12-13، دون تشغيل اختبارات المستودع.
