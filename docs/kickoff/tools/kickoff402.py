# VCGF — Vibe Coding Governance Framework
# SPDX-FileCopyrightText: 2026 Eng. Hamada Sami
# SPDX-License-Identifier: Apache-2.0
# Founder & Maintainer: Eng. Hamada Sami
"""Development kickoff tables extracted from the Revision 4.0.2 document.

Reads only the final document. Writes work-packages.csv, gates.csv and
backlog-issues.csv (GitHub-import friendly). Nothing here adds plan content:
every value is copied from sections 22.18, 23.1 and 23.2.

usage: kickoff402.py DOC OUT_DIR
"""
import csv, os, re, sys

WPRX = r'(?:W00|U\d{2}(?:-core|-full)?)'
RESEARCH = {'U39', 'U41', 'U42', 'U46-core', 'U46-full'}


def cells(row):
    t = re.sub(r'`[^`]*`', lambda m: m.group(0).replace('|', '¦'), row.strip()).replace('\\|', '¦')
    return [p.strip().replace('¦', '|') for p in t.split('|')[1:-1]]


def table_after(L, head):
    a = next(i for i, l in enumerate(L) if l.startswith(head))
    out = []
    for l in L[a + 1:]:
        if l.startswith('### ') or l.startswith('## '):
            break
        if l.startswith('|') and not re.fullmatch(r'\|[-: |]+\|', l.strip()):
            out.append(cells(l))
    return out


def plain(s):
    return re.sub(r'\[([^\]]+)\]\([^)]*\)', r'\1', s).replace('**', '').strip()


def main(doc, out):
    L = open(doc, encoding='utf-8').read().split('\n')
    os.makedirs(out, exist_ok=True)
    refs = {}
    for c in table_after(L, '### 22.18 '):
        m = re.search(rf'`({WPRX})`', c[0])
        if m:
            refs[m.group(1)] = int(c[2])
    wps = []
    for c in table_after(L, '### 23.1 '):
        if not re.fullmatch(WPRX, c[0]):
            continue
        dep = c[2]
        trans = sorted(set(re.findall(WPRX, ' '.join(re.findall(r'\(([^)]*متع[^)]*)\)', dep)))))
        dep_wo = re.sub(r'\([^)]*متع[^)]*\)', '', dep)
        cond = re.findall(rf'({WPRX})\s*\(حافة مشروطة', dep_wo)
        mand = [x for x in re.findall(WPRX, dep_wo) if x not in cond]
        ph = c[1]
        if c[0] in RESEARCH:
            level = 'بحثي (يحتاج RFC)'
        elif 'اختياري' in ph:
            level = 'اختياري'
        elif ph.strip()[:1] in '01':
            level = 'ملتزم'
        else:
            level = 'مخطط'
        n = re.match(r'\d', ph).group(0)
        gate = 'GATE-6+' if ('+' in ph or 'اختياري' in ph) else f'GATE-{n}'
        if c[0] in RESEARCH:
            gate = 'بعد RFC وقبول حزمته'
        wps.append(dict(wp_id=c[0], phase=ph, commitment=level, first_gate=gate,
                        accepted_after=' '.join(mand) or '—', conditional_deps=' '.join(cond),
                        transitive_waits=' '.join(trans), deliverable=plain(c[3]),
                        annex_additions=plain(c[4]) if len(c) > 4 else '',
                        evidence_refs=refs.get(c[0], 0), status='NOT_STARTED',
                        tests=f'TC-{c[0]}-P TC-{c[0]}-N TC-{c[0]}-F', doc_section='23.1'))
    with open(os.path.join(out, 'work-packages.csv'), 'w', encoding='utf-8', newline='') as fh:
        w = csv.DictWriter(fh, fieldnames=list(wps[0])); w.writeheader(); w.writerows(wps)
    gates = []
    keys = ['gate', 'phase_exit', 'entry_and_delivery', 'success_conditions', 'blocked_reasons', 'annex_condition',
            'extra_acceptance_blocker', 'u49_condition']
    for c in table_after(L, '### 23.2 '):
        if c and c[0].startswith('GATE'):
            gates.append({k: plain(v) for k, v in zip(keys, c)})
    with open(os.path.join(out, 'gates.csv'), 'w', encoding='utf-8', newline='') as fh:
        w = csv.DictWriter(fh, fieldnames=keys); w.writeheader(); w.writerows(gates)
    issues = []
    for p in wps:
        body = (f"**الحزمة:** {p['wp_id']} · **المرحلة:** {p['phase']} · **الالتزام:** {p['commitment']} · **البوابة:** {p['first_gate']}\n\n"
                f"**يُقبل بعد:** {p['accepted_after']}"
                + (f"\n\n**حواف مشروطة (بعد RFC):** {p['conditional_deps']}" if p['conditional_deps'] else '')
                + (f"\n\n**انتظار متعدٍ:** {p['transitive_waits']}" if p['transitive_waits'] else '')
                + f"\n\n**التسليم:** {p['deliverable']}\n\n**إضافة الملاحق:** {p['annex_additions']}\n\n"
                f"**الاختبارات الإلزامية:** {p['tests']} (14.3)، وحقول التشغيل السبعة (22.16).\n\n"
                f"**مراجع محلية دليلها في هذه الحزمة:** {p['evidence_refs']} (22.18)\n\n"
                f"**المصدر:** docs/strategy/vcgf-unified-master-blueprint.ar.md، الأقسام 15 و23.1 و23.2. "
                f"لا يبدأ العمل قبل بوابة البدء في 20.3، ولا يُقبل دون مراجع غير المؤلف (17.6).")
        labels = [f"phase-{p['phase'].split()[0]}", 'research' if p['wp_id'] in RESEARCH else p['first_gate'], 'vcgf-r4.0.2']
        labels.append('rfc-required' if p['wp_id'] in RESEARCH else 'committed' if p['commitment'] == 'ملتزم' else 'planned')
        issues.append(dict(title=f"[{p['wp_id']}] {p['deliverable'][:90]}", body=body, labels=','.join(labels),
                           milestone='research' if p['wp_id'] in RESEARCH else p['first_gate'], depends_on=p['accepted_after']))
    with open(os.path.join(out, 'backlog-issues.csv'), 'w', encoding='utf-8', newline='') as fh:
        w = csv.DictWriter(fh, fieldnames=list(issues[0])); w.writeheader(); w.writerows(issues)
    print(len(wps), 'packages;', len(gates), 'gates;', len(issues), 'issues;',
          sum(1 for p in wps if p['commitment'] == 'ملتزم'), 'committed')


if __name__ == '__main__':
    main(*sys.argv[1:3])
