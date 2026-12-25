<!--
VCGF — Vibe Coding Governance Framework
SPDX-FileCopyrightText: 2026 Eng. Hamada Sami
SPDX-License-Identifier: Apache-2.0
Founder & Maintainer: Eng. Hamada Sami
Email: i@hamada.io
GitHub: https://github.com/Vibe-Coding-Commons
-->

# أدلة Revision 4.0.2: الأدوات والنتائج وطريقة الإعادة

هذا المجلد يعيد بناء Revision 4.0.2 من مصادرها المؤرشفة، ويتحقق منها بمدقق مستقل وباختبارات طفرات. أدوات 4.0.1 باقية كما هي في `../evidence-4.0.1/` سجلًا تاريخيًا.

## المحتوى

| المسار | ما فيه |
| --- | --- |
| `tools/build402.py` | البناء الكامل في مجلد نظيف: مولد 4.0.1 مرتين مع مدققه، ثم التحقق من بصمة 4.0.1، ثم مرحلة 4.0.2 وسجل الفروع والمخططات |
| `tools/r402.py` و`r402_text.py` و`r402_blocks.py` | مرحلة 4.0.2: كل تعديل مُعلن بمعرّفه، والنص السابق يُكتب في 24.10 |
| `tools/branch_store.py` | القالب وسجل العمل وسجل التشغيل: ترحيل، ودمج لا يمس البيانات اليدوية، ورجوع |
| `tools/validate_r402.py` | المدقق الأول؛ لا يستورد شيئًا من المولد |
| `independent/CONTRACT.md` | عقد المدقق الثاني: مدخلاته ورموزه وقواعده |
| `independent/verify_r402_independent.py` و`independent/tests/` | المدقق الثاني واختبارات وحداته. كتبهما منفّذ لم يُعطَ المدقق الأول ولا المولد |
| `independent/acceptance_r402.py` | عينات القبول وتوقعاتها ومشغّلها، منفصلة عن المدقق الثاني |
| `tools/mutate_r402.py` | مولد الطفرات الحتمي ومشغّلها، وإعادة تجارب المراجعة على مدقق 4.0.1 |
| `tools/trace402.py` | خريطة التتبع وإثباتا الاكتمال داخل المتن وقابلية الاستعادة بايتيًا |
| `tools/prepare_inputs.py` | يستخرج مدخلات البناء من الأرشيف بعد التحقق من بصماتها |
| `tools/schemas/` | مصدر مخططات JSON المنشورة في `docs/strategy/schemas/` |
| `tools/finalize402.py` | أمر واحد يعيد البناء مرتين، والتتبع، والمدققين، واختبارات الوحدات، وعينات القبول، وجدول الإغلاق |
| `logs/` | سجلات التشغيل. الطوابع الزمنية والمدد فيها تتغير بين التشغيلات |
| `results/` | نسخ من مخرجات التحقق وملفات الإغلاق والتتبع والطفرات |

## الإعادة

الطريقة المختصرة، ومجلد العمل جديد في كل مرة:

```bash
python3 docs/project-history/strategy-2026-12/evidence-4.0.2/tools/finalize402.py . <نسخة من المستودع> /tmp/vcgf-final
```

تخرج بالرمز 0 إذا تحققت كل شروط البوابة النهائية فقط. وهذه الخطوات نفسها منفصلة.

من جذر المستودع، وفي مجلدات مؤقتة جديدة:

```bash
H=docs/project-history/strategy-2026-12/evidence-4.0.2/tools
python3 $H/prepare_inputs.py . /tmp/vcgf-src
python3 /tmp/vcgf-src/tools/build402.py /tmp/vcgf-src /tmp/vcgf-build
diff -r /tmp/vcgf-build/out/docs/strategy docs/strategy && echo identical
python3 -I $H/validate_r402.py . --mode strict --report /tmp/v.json --repo .
python3 $H/mutate_r402.py . <مجلد بناء 4.0.1> . /tmp/vcgf-mut
I=docs/project-history/strategy-2026-12/evidence-4.0.2/independent
python3 $I/verify_r402_independent.py . --mode strict --report /tmp/v2.json --repo .
python3 -m pytest $I/tests -q -p no:cacheprovider
python3 $I/acceptance_r402.py . . /tmp/vcgf-acc
```

المتطلبات: Python 3.12 فأحدث و`jsonschema` كما في `requirements-dev.txt`. ويحتاج المدقق الأول `pandoc` لفحص `invoice_render`، ودونه يرجع 11. ويعزل الخيار `-I` مكتبات المستخدم، فإن كانت `jsonschema` مثبتة هناك وحدها فاستعمل بيئة `venv`.

مجلد بناء 4.0.1 لاختبارات O01–O08 يُنشأ بتشغيل أدوات `../evidence-4.0.1/tools/` على المدخلات نفسها، مرتين للبناء والتدقيق. مجلد `build402.py` لا يصلح لها، لأن مولد 4.0.2 يكتب السجل باسم آخر (`base-r401-format-branch-register.csv`).

## رموز خروج المدقق

| الرمز | المعنى |
| ---: | --- |
| 0 | اجتياز كل الفحوص الإلزامية |
| 10 | رفض بيانات، مع رمز الخطأ والملف والسطر والمعرّف والمتوقع والمرصود |
| 11 | فحص إلزامي لم يُحسم، مثل روابط الملفات دون `--repo` أو غياب pandoc |
| 12 | مدخل مفقود |
| 13 | تعذرت كتابة التقرير |
| غيرها | تعطل الأداة، ولا يُعد رفضًا صحيحًا |

المدقق الثاني يستعمل الرموز نفسها، ويرجع 70 عند تعطل الأداة. خطافا الاختبار `VCGF_VALIDATOR_FAULT` و`VCGF_INDEPENDENT_FAULT` بقيمتي `crash` و`hang` لاختبارات N12 وحدها، ولا أثر لهما إن لم يُضبطا.

## ما لا تثبته هذه الأدلة

- لا تشغّل فرعًا واحدًا من الفروع الـ966 في منتج. نجاح أدوات الوثيقة ليس تشغيلًا لفرع.
- لا تطبق إصلاحات المستودع G25–G29، ولا تختبرها.
- لا تعتمد النسخة ولا تقبل مرحلة. القرارات في 0.7.2 من الوثيقة.
- لا تحل محل المراجع البشري المستقل في 17.6.
