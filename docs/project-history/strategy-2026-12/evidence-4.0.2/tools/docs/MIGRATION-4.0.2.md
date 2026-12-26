<!--
VCGF — Vibe Coding Governance Framework
SPDX-FileCopyrightText: 2026 Eng. Hamada Sami
SPDX-License-Identifier: Apache-2.0
Founder & Maintainer: Eng. Hamada Sami
Email: i@hamada.io
GitHub: https://github.com/Vibe-Coding-Commons
-->

# ترحيل سجل الفروع إلى Revision 4.0.2

كان سجل 4.0.1 ملفًا واحدًا يولّده المولد من جديد في كل بناء، فتضيع أي بيانات يدوية أضيفت إليه. في 4.0.2 صار ثلاثة ملفات، ولكل منها كاتب وقاعدة (22.17.2 في الوثيقة):

| الملف | الكاتب | يُعاد توليده؟ |
| --- | --- | --- |
| `branch-register/vcgf-branch-template.csv` | المولد | نعم، كاملًا |
| `vcgf-local-branch-register.csv` | الفريق؛ والمولد بالدمج وحده | لا. يضيف الدمج ويعلّم، ولا يمس حقلًا يدويًا |
| `branch-register/vcgf-branch-run-log.csv` | المشغّل | لا. إلحاقي فقط |

## ما الذي نُقل

- الصفوف الـ966 كلها، بالمعرّف والمرجع والعائلة والفرع وحزمة الدليل والبوابة كما في 4.0.1.
- `definition_status` و`design_status` و`applicability` و`not_applicable_reason` وحقول التصميم الخمسة كما هي. نُقل `evidence_ref` إلى `evidence_plan`، لأنه في مرحلة التصميم خطة دليل لا دليل.
- أُضيف `rule_version = 1` لكل فرع، و`design_hash` يُحسب من حقول التصميم عند `DESIGNED` وحدها، و`reevaluation` فارغًا.
- حقول التشغيل في 4.0.1 (`execution_status` و`test_result` و`observed_decision` و`conformance_status` و`implementation_sha`) كانت كلها بقيمها الابتدائية في الصفوف الـ966. لذلك بدأ سجل التشغيل بلا صفوف. لو وُجدت قيمة غير ابتدائية لنُقلت سطرًا في سجل التشغيل بمحاولة رقم 1 وبيئة `UNKNOWN_4.0.1`.

## الرجوع

`branch_store.py rollback` يعيد صيغة 4.0.1 من سجل العمل وسجل التشغيل. أعاد البناء الملف بايتيًا مطابقًا لسجل 4.0.1 المؤرشف (البصمة `08265e272c31d3a9ed2c4b7305f00d39f47098f1358f9ada7d740d1eba3fb881`)، ويفشل البناء إن لم يتطابق. الفروع اليتيمة (`ORPHANED`) لا تدخل صيغة 4.0.1، لأنها لا توجد فيها.

## قواعد الدمج

1. فرع جديد في القالب يدخل سجل العمل بحالة البدء: `NAMED` و`PENDING` و`NOT_DESIGNED`.
2. تغيّر `rule_version` يضع `REEVALUATION_REQUIRED` ويُبقي التصميم و`design_rule_version` السابق. ولا تُحمل نتيجة `PASS` إلى الإصدار الجديد، لأن مفتاح سجل التشغيل يتضمن إصدار القاعدة.
3. فرع خرج من القالب يصير `ORPHANED` ولا يُحذف.
4. إذا كان الدمج سيغيّر حقلًا يدويًا يتوقف برسالة `DataLossError` ولا يكتب شيئًا.
5. الكتابة ذرية: ملف مؤقت ثم استبدال. والانقطاع قبل الاستبدال يترك الملف السابق كما هو.
