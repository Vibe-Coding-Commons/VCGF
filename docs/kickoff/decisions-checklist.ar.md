<!--
VCGF — Vibe Coding Governance Framework
SPDX-FileCopyrightText: 2026 Eng. Hamada Sami
SPDX-License-Identifier: Apache-2.0
Founder & Maintainer: Eng. Hamada Sami
Email: i@hamada.io
GitHub: https://github.com/Vibe-Coding-Commons
-->

# القرارات المطلوبة قبل بدء التطوير

هذه القرارات لم تصدر بعد. لا تُستنتج من وجود هذه الحزمة، ولا من نجاح التحقق التقني. كل قرار يُسجل في 0.7.2 من الوثيقة بنموذج 0.7.1، وبمخطط [`decision_record.schema.json`](../strategy/schemas/decision_record.schema.json).

| # | القرار | النوع في 0.7 | من يصدره | ما يترتب عليه |
| ---: | --- | --- | --- | --- |
| 1 | اعتماد Revision 4.0.2 ببصمتها مرجعًا تشغيليًا | `document_adoption` | المؤسس، مع مراجع مستقل غير المؤلف وغير المصدر (17.6) | يفتح بوابة البدء في 20.3 |
| 2 | قبول U49 أو رفضه | `u49_decision` | المؤسس | عند الرفض: حزمة بديلة للسجل ومدققه قبل GATE-2، وإعادة إسناد 22 مرجعًا و6 رحلات قبل GATE-3 (15.9) |
| 3 | تعيين المراجع الثاني أو تسجيل غيابه | قاعدة 17.6 | المؤسس | شرط لبوابة البدء ولقبول أي مرحلة |
| 4 | إذن بدء W00 ضمن التفويض | سجل حزمة W00 بعد بوابة البدء | المؤسس | يبدأ جرد خط الأساس دون أي تعديل في المستودع |
| 5 | تفويض إصلاحات المستودع G25–G29 | مراجعة PR عادية في المستودع | صاحب المستودع | يطبق ما أكده الفحص الساكن، ويختبره |

## ما لا يكفي وحده

- **معرّف قرار بلا سجل نافذ.** القرار نافذ فقط إذا كان `APPROVED` و`EFFECTIVE` وقت التقييم، ونطاقه يشمل الفعل، وسلطته تطابق نوعه.
- **قبول مرحلة.** لا يفوّض إصدارًا ولا نشرًا. تفويض الإصدار يُربط ببصمة الأثر، وتفويض النشر يُربط ببيئة محددة وبتفويض إصدار نافذ.
- **اعتماد معالجة ملاحظات.** لا يعتمد النسخة. القراران `DEC-2026-002` و`DEC-2026-003` في 0.7.2 من هذا النوع.

## صيغة السجل

مثال اصطناعي يوضح الحقول، ويجتاز المخطط. القيم فيه أمثلة، وليست قرارًا:

```json
{
  "record_type": "decision_record",
  "record_schema_version": "2.0.0",
  "decision_id": "DEC-2026-010",
  "decision_type": "document_adoption",
  "verdict": "APPROVED",
  "effect_status": "EFFECTIVE",
  "scope": {"document_revision": "4.0.2", "document_sha256": "ca69e5e8fa249df2916b898ce38a7e34e638309d9bca0964fca8ead289c1fb91"},
  "authority": "founder",
  "approver_id": "founder",
  "reviewer_id": "independent-reviewer-1",
  "decided_at": "2026-12-26T09:00:00Z",
  "effective_from": "2026-12-26T09:00:00Z",
  "expires_at": null,
  "revoked_by": null,
  "supersedes": null,
  "superseded_by": null,
  "evidence_refs": ["docs/project-history/strategy-2026-12/revision-4.0.2-audit.ar.md"],
  "conditions": ["مراجعة مستقلة وفق 17.6"]
}
```

بعد إضافة القرار إلى جدول 0.7.2، شغّل المدقق في الوضع الصارم. يرفض المدقق اعتماد نسخة بلا مراجع مستقل (`E-DEC-NO-REVIEWER`). ويرفض رفضَ U49 إذا بقيت مراجع مسندة إليه (`E-DEC-U49-REJECTED-OWNER`).
