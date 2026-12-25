# SPDX-FileCopyrightText: 2026 Eng. Hamada Sami
# SPDX-License-Identifier: Apache-2.0

import argparse
from bisect import bisect_left
from collections import Counter, defaultdict
import csv
from dataclasses import dataclass
from datetime import datetime, timezone
from difflib import SequenceMatcher
import hashlib
import io
import json
import os
from pathlib import Path
import re
import time
import traceback
import unicodedata
from urllib.parse import unquote, urlsplit

S = Path("docs/strategy")
H = Path("docs/project-history/strategy-2026-12")
PATHS = {
    "DOC": S / "vcgf-unified-master-blueprint.ar.md",
    "WORK": S / "vcgf-local-branch-register.csv",
    "TEMPLATE": S / "branch-register/vcgf-branch-template.csv",
    "RUNLOG": S / "branch-register/vcgf-branch-run-log.csv",
    "BASE": H / "r401/revision-4.0.1.ar.md.txt",
    "BASE_REGISTER": H / "r401/vcgf-local-branch-register-4.0.1.csv",
    "INVOICE": H / "annex-invoice-ux-demo.html",
}
RECORD_TYPES = ("wp_record", "local_trace_record", "decision_record")
PATHS.update({kind: S / "schemas" / f"{kind}.schema.json" for kind in RECORD_TYPES})
PINS = {
    "BASE": (11, "f0d0b5469b6beb8a2c04a612650684658994068ae62ffd3e3167b9e5b71e96e6"),
    "BASE_REGISTER": (0, "08265e272c31d3a9ed2c4b7305f00d39f47098f1358f9ada7d740d1eba3fb881"),
    "INVOICE": (11, "22ca574b9e9acfefd35194ba8e6b0f023fc4466a3e7480cf49302d94497aaf1b"),
}
CHECKS = (
    "inputs preservation structure file_links matrix packages gates reverse_index batches journeys "
    "branch_template branch_register run_log json_contracts decisions invoice statements history records"
).split()
FAMILIES = {"Q": 126, "A": 12, "PS-": 64, "AUD-": 30, "BIN-": 20, "API-": 30, "IMP-": 25, "NUM-": 15}
PKG = r"W00|U[0-9]{2}(?:-core|-full)?"
GATE = r"GATE-[0-9]+\+?"
REF = r"Q[0-9]{3}|(?:[ATX]|PS-|AUD-|BIN-|API-|IMP-|NUM-|OTP-|INV-)[0-9]{2}"
RESEARCH = {"U39", "U41", "U42", "U46", "U46-core", "U46-full"}
MATRIX_SECTIONS = ("22.6", "22.7", "22.8", "22.11")
EXTRA_SECTIONS = "0.7.1 0.7.2 22.16.1 22.17.1 22.17.2 24.7.1 24.10 24.11 24.12".split()
TEMPLATE_COLUMNS = "branch_id ref family branch evidence_wp first_evidence_gate rule_version".split()
DESIGN_FIELDS = "input runner expected_effect prohibited_effect faulty_sample evidence_plan".split()
WORK_COLUMNS = (TEMPLATE_COLUMNS + "definition_status applicability not_applicable_reason design_status".split()
                + DESIGN_FIELDS + "design_hash design_rule_version reevaluation".split())
RUN_COLUMNS = (
    "branch_id rule_version implementation_sha environment_id attempt execution_status test_result "
    "observed_decision enforcement_outcome observed_effect evidence_validity conformance_status "
    "evidence_ref evidence_sha256 design_hash recorded_at"
).split()
LINK = re.compile(r"\[([^\[\]\n]*)\]\(([^)\n]+)\)")
ANCHOR = re.compile(r'<a\s+id=["\']([^"\']+)["\']\s*>', re.I)
CODE = re.compile(r"(?<!\x60)(\x60+)(?!\x60)(.*?)\1(?!\x60)")
HEADING = re.compile(r"^ {0,3}(#{1,6})[ \t]+(.+?)\s*$")
NUMBER = re.compile(r"^(\d+(?:\.\d+)*)(?:\.?(?:\s|$))")
FENCE = re.compile(r"^ {0,3}(\x60{3,}|~{3,})(.*)$")


def sha(data):
    return hashlib.sha256(data).hexdigest()


def lines(text):
    return text.removesuffix("\n").split("\n") if text else []


def plain(text):
    return LINK.sub(r"\1", re.sub(r"<a\b[^>]*></a>", "", text)).replace("\x60", "")


def tokens(pattern, text):
    return re.findall(rf"(?<![A-Za-z0-9_-])(?:{pattern})(?![A-Za-z0-9_-])", plain(text))


def first(pattern, text):
    return next(iter(tokens(pattern, text)), "")


def number(text):
    match = re.search(r"[0-9]+", text)
    return int(match[0]) if match else None


def ids(prefix, start, end, width=2):
    return {f"{prefix}{n:0{width}d}" for n in range(start, end + 1)}


def refs(text, pattern=REF):
    pattern = rf"(?:{pattern})"
    result = []
    for match in re.finditer(
        rf"(?<![A-Za-z0-9_-])(?:TC-)?({pattern})(?![A-Za-z0-9_-])"
        rf"(?:–(?:TC-)?({pattern})(?![A-Za-z0-9_-]))?", plain(text)
    ):
        left, right = match.groups()
        if right:
            a, b = re.search(r"[0-9]+$", left), re.search(r"[0-9]+$", right)
            if left[:a.start()] == right[:b.start()] and int(a[0]) <= int(b[0]):
                result.extend(sorted(ids(left[:a.start()], int(a[0]), int(b[0]), len(a[0]))))
                continue
            result.append(right)
        result.append(left)
    return result


def family(ref):
    return re.sub(r"-?[0-9]+$", "", ref)


def phase(text):
    match = re.search(r"[0-9]+\+?", text)
    return match[0] if match else ""


def gate_rank(gate):
    return (number(gate) if number(gate) is not None else -1, gate.endswith("+"))


def table_cells(line):
    value = line.strip()
    if not value.startswith("|"):
        return None
    protected = {i for match in CODE.finditer(value) for i in range(match.start(), match.end())}
    cuts = [0]
    for i, c in enumerate(value[1:], 1):
        if c == "|" and i not in protected:
            escapes = len(value[:i]) - len(value[:i].rstrip("\\"))
            if escapes % 2 == 0:
                cuts.append(i)
    if cuts[-1] != len(value) - 1:
        cuts.append(len(value))
    return [value[a+1:b].strip() for a, b in zip(cuts, cuts[1:])]


@dataclass
class Fence:
    start: int
    end: int | None
    mark: str
    info: str


@dataclass
class Table:
    line: int
    header: list
    rows: list


class Document:
    def __init__(self, text):
        self.lines = lines(text)
        self.headings = []
        self.fences = []
        self.visible = {}
        self.sections = {}
        self.tables = []
        self.table_errors = []
        active = None
        for n, line in enumerate(self.lines, 1):
            marker = FENCE.match(line)
            if active:
                if (marker and marker[1][0] == active.mark[0]
                        and len(marker[1]) >= len(active.mark) and not marker[2].strip()):
                    active.end = n
                    active = None
                continue
            if marker:
                active = Fence(n, None, marker[1], marker[2].strip())
                self.fences.append(active)
                continue
            self.visible[n] = line
            if match := HEADING.match(line):
                title = re.sub(r"\s+#+$", "", match[2])
                section = NUMBER.match(plain(title))
                self.headings.append((n, len(match[1]), title, section[1] if section else ""))
        section_levels = {}
        for i, (n, level, _, section) in enumerate(self.headings):
            if section and level < section_levels.get(section, 7):
                end = next((m for m, depth, _, _ in self.headings[i+1:] if depth <= level), len(self.lines)+1)
                self.sections[section] = (n, end)
                section_levels[section] = level
        self._parse_tables()

    def _parse_tables(self):
        n = 1
        while n <= len(self.lines):
            header = table_cells(self.visible.get(n, ""))
            if not header:
                n += 1
                continue
            sep = table_cells(self.visible.get(n+1, ""))
            if not sep or not all(re.fullmatch(r":?-+:?", c) for c in sep):
                self.table_errors.append((n, plain(header[0]), "separator", sep))
                while table_cells(self.visible.get(n+1, "")):
                    n += 1
                n += 1
                continue
            table = Table(n, header, [])
            self.tables.append(table)
            if len(sep) != len(header):
                self.table_errors.append((n+1, plain(header[0]), len(header), len(sep)))
            n += 2
            while cells := table_cells(self.visible.get(n, "")):
                if len(cells) == len(header):
                    table.rows.append((n, cells))
                else:
                    ident = next(iter(refs(cells[0])), "") or first(PKG + "|" + GATE, cells[0])
                    self.table_errors.append((n, ident or plain(cells[0]), len(header), len(cells)))
                n += 1

    def in_section(self, line, section):
        start, end = self.sections.get(section, (0, 0))
        return start <= line < end

    def prose(self, section=None):
        return ((n, line) for n, line in self.visible.items() if not self.in_section(n, "24.10")
                and (section is None or self.in_section(n, section)))

    def section_tables(self, section):
        return [t for t in self.tables if self.in_section(t.line, section)]

    def rows(self, section, table=None):
        tables = self.section_tables(section)
        if table is None:
            return [row for t in tables for row in t.rows]
        return tables[table].rows if table < len(tables) else []


class Report:
    def __init__(self):
        self.inputs = {}
        self.errors = []
        self.checks = {
            name: dict(status="PASS" if name not in ("history", "records") else "NOT_REQUESTED",
                       mandatory=name not in ("history", "records"), errors=0, measured={}, note=None)
            for name in CHECKS
        }

    def error(self, check, code, ident, expected, observed, line=None, file="DOC", message=None):
        self.errors.append(dict(code="E-" + code, check=check, file=PATHS.get(file, file).as_posix()
                                if file in PATHS else str(file), line=line, id=str(ident),
                                expected=expected, observed=observed, message=message or code.replace("-", " ").lower()))
        self.checks[check]["status"] = "FAIL"
        self.checks[check]["errors"] += 1

    def undecided(self, check, note):
        state = self.checks[check]
        if state["status"] != "FAIL":
            state["status"] = "UNDECIDED"
        state["note"] = note

    def measure(self, check, **values):
        self.checks[check]["measured"].update(values)

    def emitter(self, check, file="DOC"):
        def emit(code, ident, expected, observed, line=None, message=None):
            self.error(check, code, ident, expected, observed, line, file, message)
        return emit


def load_inputs(root, report):
    texts = {}
    raw = {}
    for key, path in PATHS.items():
        try:
            data = (root / path).read_bytes()
        except FileNotFoundError:
            err = report.emitter("inputs", key)
            err("INPUT-MISSING", path.as_posix(), "present", None)
            continue
        complete = data
        report.inputs[path.as_posix()] = {"sha256": sha(complete), "bytes": len(complete)}
        if key in PINS:
            skip, expected = PINS[key]
            data = b"".join(data.splitlines(keepends=True)[skip:])
            if sha(data) != expected:
                report.emitter("inputs", key)("INPUT-PIN", path.as_posix(), expected, sha(data))
        raw[key] = data
        try:
            decoded = complete.decode("utf-8")
        except UnicodeDecodeError as exc:
            report.emitter("inputs", key)("INPUT-ENCODING", path.as_posix(), "UTF-8", "invalid UTF-8",
                                          complete.count(b"\n", 0, exc.start) + 1)
        else:
            texts[key] = decoded if data is complete else data.decode("utf-8")
    return texts, raw


def dependencies_ready(report, check, texts, keys, doc=None, sections=()):
    missing = [key for key in keys if key not in texts]
    if doc:
        missing += [section for section in sections if section not in doc.sections]
    if missing:
        report.undecided(check, "Unavailable prerequisites: " + ", ".join(missing))
    return not missing


def slug(title):
    normalized = plain(title).lower()
    return "".join(c for c in normalized if c in "-_ " or unicodedata.category(c)[0] in "LMN").replace(" ", "-")


def anchors(doc):
    explicit = {}
    duplicates = []
    for line, text in doc.visible.items():
        for tag in ANCHOR.finditer(CODE.sub("", text)):
            if tag[1] in explicit:
                duplicates.append((tag[1], line))
            explicit.setdefault(tag[1], line)
    generated = {}
    counter = Counter()
    for line, _, title, _ in doc.headings:
        name = slug(title)
        index = counter[name]
        while (candidate := name if index == 0 else f"{name}-{index}") in generated:
            index += 1
        counter[name] = index + 1
        generated[candidate] = line
    return explicit | generated, duplicates


def check_structure(doc, base, report):
    err = report.emitter("structure")
    for fence in doc.fences:
        if fence.end is None:
            err("STRUCT-FENCE", fence.mark, "closing fence", None, fence.start)
    seen = {}
    prev = 0
    for line, level, title, section in doc.headings:
        ident = section or title
        if level > prev + 1:
            err("STRUCT-HEADING-JUMP", ident, prev + 1, level, line)
        prev = level
        if section and 2 <= level <= 4:
            if section in seen:
                err("STRUCT-SECTION-DUP", section, "unique", seen[section][1], line)
            seen[section] = level, line
    required = {s: depth for _, depth, _, s in base.headings if s and 2 <= depth <= 4} if base else {}
    required.update(dict.fromkeys(EXTRA_SECTIONS, None))
    for section, level in required.items():
        actual, line = seen.get(section, (None, None))
        if actual is None or (level and level != actual):
            err("STRUCT-SECTION-MISSING", section, level or "present", actual, line)
    targets, duplicates = anchors(doc)
    for name, line in duplicates:
        err("STRUCT-ANCHOR-DUP", name, "unique", "repeated", line)
    if base:
        for name in sorted(anchors(base)[0].keys() - targets.keys()):
            err("STRUCT-ANCHOR-LOST", name, "resolves", None)
    for line, value in doc.prose():
        for match in LINK.finditer(CODE.sub(lambda m: m[0] if m.end() < len(value) and
                                             value[m.end()] == "]" else "", value)):
            target = match[2]
            if target.startswith("#") and unquote(target[1:]) not in targets:
                err("STRUCT-LINK", unquote(target[1:]), "resolves", None, line)
    for line, ident, expected, observed in doc.table_errors:
        if not doc.in_section(line, "24.10"):
            err("STRUCT-TABLE", ident, expected, observed, line)
    report.measure("structure", headings=len(doc.headings), anchors=len(targets), tables=len(doc.tables))
    if base is None:
        report.undecided("structure", "BASE unavailable for section and anchor comparison")


def check_file_links(doc, root, repo, report):
    err = report.emitter("file_links")
    unresolved = False
    count = 0
    for n, value in doc.prose():
        for match in LINK.finditer(value):
            target = match[2]
            if target.startswith(("#", "/")):
                continue
            try:
                parsed = urlsplit(target)
            except ValueError:
                err("LINK-FILE", target, "valid relative link", target, n)
                continue
            if parsed.scheme or not parsed.path:
                continue
            count += 1
            relative = S / unquote(parsed.path)
            found = False
            for tree in (root, repo):
                if tree is not None:
                    try:
                        candidate = (tree / relative).resolve()
                        found = candidate.is_relative_to(tree) and candidate.exists()
                    except (OSError, ValueError):
                        continue
                    if found:
                        break
            if not found:
                if repo is None:
                    unresolved = True
                else:
                    err("LINK-FILE", target, "existing target", None, n)
    if unresolved:
        report.undecided("file_links", "Some relative targets require --repo")
    report.measure("file_links", links=count)

HISTORY_ENTRY = re.compile(
    r"^\*\*(K[0-9]+) · [^·]+ · 4\.0\.1 السطر ([0-9]+) "
    r"\(\x60([a-f0-9]+)\x60\) ← 4\.0\.2 السطر ([0-9]+)\.\*\* (.+)$"
)
DROP_LABEL = "الرموز المسقطة عمدًا: "
ADD_MARKER = "إضافة 4.0.2"
CRITICAL = re.compile(
    rf"(?<![A-Za-z0-9_-])(?:{REF}|{PKG}|{GATE})(?![A-Za-z0-9_-])"
    r"|\b(?:لا|ليس|ليست|لن|لم|غير|دون|بلا|بدون|ولا|ولم|ولن|وليس|NOT|not)\b"
    r"|(?<![A-Za-z0-9_])[A-Z][A-Z_]{3,}(?![A-Za-z0-9_])"
    r"|\d+(?:[.,]\d+)*"
)


def history_entries(doc, base, report):
    err = report.emitter("preservation")
    names, edits, targets, drops = set(), set(), set(), {}
    start, end = doc.sections["24.10"]
    consumed = set()
    for line in range(start+1, end):
        text = doc.lines[line-1]
        if line in consumed or not text.startswith("**K"):
            continue
        match = HISTORY_ENTRY.fullmatch(text)
        if not match:
            err("PRES-HISTORY", re.search(r"K\d+", text)[0] if re.search(r"K\d+", text) else "24.10",
                "history entry", text, line)
            continue
        ident, old_no, digest, new_no, reason = match.groups()
        old_no, new_no = int(old_no), int(new_no)
        old = base.lines[old_no-1] if 1 <= old_no <= len(base.lines) else None
        opening = line + 1
        while opening < end and not doc.lines[opening-1].strip():
            opening += 1
        block = doc.lines[opening-1:opening+2]
        declared = []
        if DROP_LABEL in reason:
            declaration = reason.split(DROP_LABEL, 1)[1]
            parts = declaration.removesuffix(".").split("،")
            declared = [part.strip().strip("\x60") for part in parts]
            if any(not re.fullmatch(r"\x60[^\x60]+\x60", part.strip()) for part in parts):
                err("PRES-HISTORY", ident, "comma-separated code spans", declaration, line)
        if (old is None or not re.fullmatch(r"[a-f0-9]{16}", digest)
                or not sha(old.encode("utf-8")).startswith(digest)
                or block != ["\x60"*5+"text", old, "\x60"*5] or ident in names or old_no in edits):
            err("PRES-HISTORY", ident, "unique entry matching pinned base text and digest", text, line)
        consumed.update(range(opening, opening+3))
        names.add(ident)
        if old is None:
            continue
        edits.add(old_no)
        drops[ident] = declared
        if (not 1 <= new_no <= len(doc.lines) or start <= new_no < end
                or doc.lines[new_no-1] == old):
            err("PRES-POINTER", ident, "different current line outside 24.10", new_no, line)
            continue
        targets.add(new_no)
        lost = Counter(CRITICAL.findall(old)) - Counter(CRITICAL.findall(doc.lines[new_no-1]))
        if lost != Counter(declared):
            err("PRES-TOKEN", ident, dict(lost), dict(Counter(declared)), new_no)
    for fence in doc.fences:
        if start < fence.start < end and fence.start not in consumed:
            err("PRES-HISTORY", "24.10", "fence belonging to a history entry", fence.info, fence.start)
    return names, edits, targets, drops


def unique_alignment(left, right):
    counts = Counter(text for _, text in left)
    other = Counter(text for _, text in right)
    positions = {text: j for j, (_, text) in enumerate(right) if other[text] == 1}
    tails, tails_nodes, nodes, parents = [], [], [], []
    for i, (_, value) in enumerate(left):
        if counts[value] != 1 or value not in positions:
            continue
        j = positions[value]
        k = bisect_left(tails, j)
        parents.append(tails_nodes[k-1] if k else -1)
        nodes.append((i, j))
        if k == len(tails):
            tails.append(j)
            tails_nodes.append(len(nodes)-1)
        else:
            tails[k] = j
            tails_nodes[k] = len(nodes)-1
    result = []
    cursor = tails_nodes[-1] if tails else -1
    while cursor >= 0:
        result.append(nodes[cursor])
        cursor = parents[cursor]
    return result[::-1]


def align_lines(left, right):
    # Unique lines bound the repeated-line alignment to local gaps.
    anchors_ = [(-1, -1), *unique_alignment(left, right), (len(left), len(right))]
    for (i, j), (end_i, end_j) in zip(anchors_, anchors_[1:]):
        a = [text for _, text in left[i+1:end_i]]
        b = [text for _, text in right[j+1:end_j]]
        if a == b:
            yield from ((i+1+k, j+1+k) for k in range(len(a)))
        elif len(a) * len(b) <= 1_000_000:
            matcher = SequenceMatcher(None, a, b, autojunk=False)
            for x, y, length in matcher.get_matching_blocks():
                yield from ((i+1+x+k, j+1+y+k) for k in range(length))
        else:
            positions = defaultdict(list)
            for k, value in enumerate(b):
                positions[value].append(k)
            cursor = 0
            for k, value in enumerate(a):
                options = positions[value]
                index = bisect_left(options, cursor)
                if index < len(options):
                    cursor = options[index] + 1
                    yield i+1+k, j+cursor
        if end_i < len(left):
            yield end_i, end_j


def compatibility_lines(doc, base, edits, targets):
    old_slugs = {slug(title) for n, _, title, _ in base.headings if n in edits}
    original = set(base.lines)
    compatibility = set()
    for n, _, _, _ in doc.headings:
        if n not in targets:
            continue
        cursor = n - 2
        while cursor > 0:
            anchor = ANCHOR.match(doc.lines[cursor-1])
            if (not anchor or anchor[1] not in old_slugs or doc.lines[cursor-1] in original
                    or not re.fullmatch(r'<a id="[^"]+"></a>', doc.lines[cursor-1])
                    or doc.lines[cursor].strip()):
                break
            compatibility.update((cursor, cursor+1))
            cursor -= 2
    return compatibility


def check_preservation(doc, base, report):
    err = report.emitter("preservation")
    names, edits, targets, drops = history_entries(doc, base, report)
    compatibility = compatibility_lines(doc, base, edits, targets)
    left = [(n, line) for n, line in enumerate(base.lines, 1) if n not in edits]
    right = [(n, line) for n, line in enumerate(doc.lines, 1)
             if n not in targets and n not in compatibility and not doc.in_section(n, "24.10")]
    matches = list(align_lines(left, right))
    used_left = {i for i, _ in matches}
    used_right = {right[j][0] for _, j in matches}
    for i, (n, value) in enumerate(left):
        if i not in used_left:
            err("PRES-LOST", f"base:{n:04d}", value, None, n)
    run = []
    heading_lines = {n for n, _, _, _ in doc.headings}
    for n, value in enumerate([*doc.lines, "<end>"], 1):
        if n <= len(doc.lines) and not doc.in_section(n, "24.10") and n not in used_right and n not in targets:
            if value.strip():
                run.append((n, value))
            continue
        if not value.strip():
            continue
        if run:
            anchor_only = (n in targets and n in heading_lines
                           and all(re.fullmatch(r'<a id="[^"]+"></a>', text.strip()) for _, text in run))
            if not anchor_only and not any(ADD_MARKER in text for _, text in run):
                line, _ = run[0]
                err("PRES-UNMARKED-ADD", str(line), ADD_MARKER, [text for _, text in run], line)
            run.clear()
    report.measure("preservation", base_lines=len(base.lines), identical=len(matches), edited=len(edits),
                   document_lines=len(doc.lines), declared_drops=drops,
                   lost=len(left)-len(matches), compatibility=len(compatibility),
                   added=len(doc.lines)-len(matches)-len(edits)-len(compatibility))
    return names


def clean_id(cell):
    return plain(cell).strip().strip("*")


def map_rows(doc, section, pattern, table=None):
    return {ident: (n, cells) for n, cells in doc.rows(section, table)
            if re.fullmatch(pattern, ident := clean_id(cells[0]))}


@dataclass
class Package:
    line: int
    stage: str
    deps: set
    research: set
    delivery_research: set
    cells: list


def parse_packages(doc, section="23.1", table=0):
    result = {}
    for ident, (n, cells) in map_rows(doc, section, PKG, table).items():
        if len(cells) < 3:
            continue
        dependency, *delivery = cells[2:]
        main = re.sub(r"\([^()]*\)", "", dependency)
        conditional = {dep for parenthesis in re.findall(r"\([^()]*\)", dependency)
                       if re.search("مشروط|متعد", parenthesis) for dep in tokens(PKG, parenthesis)}
        for match in re.finditer(rf"({PKG})\s*\(([^()]*)\)", plain(dependency)):
            if re.search("مشروط|متعد", match[2]):
                conditional.add(match[1])
        delivery_research = {dep for clause in " · ".join(delivery).split(" · ")
                             if "حافة مشروطة" in clause for dep in tokens(PKG, clause) if dep in RESEARCH}
        result[ident] = Package(n, phase(cells[1]), set(tokens(PKG, main)), conditional, delivery_research, cells)
    return result


@dataclass
class MatrixRow:
    line: int
    owner: str
    gate: str
    journeys: list


def matrix_rows(doc):
    for section in MATRIX_SECTIONS:
        for n, cells in doc.rows(section):
            if not clean_id(cells[0]).startswith("TC-"):
                continue
            ref = clean_id(cells[0]).removeprefix("TC-")
            evidence = next((cell for cell in cells[1:] if first(GATE, cell)), "")
            yield ref, MatrixRow(n, first(PKG, evidence), first(GATE, evidence),
                                 refs(cells[-1], r"T[0-9]{2}") if section == "22.11" else [])


def compare_members(err, code, owner, expected, observed, line=None):
    for member in sorted(expected ^ set(observed)):
        err(code, f"{owner}/{member}", member in expected, member in observed, line)


def check_matrix(doc, base, packages, report):
    err = report.emitter("matrix")
    expected = set().union(*(ids(prefix, 1, count, 3 if prefix == "Q" else 2)
                             for prefix, count in FAMILIES.items()))
    old = dict(matrix_rows(base)) if base else {}
    known = {}
    for ref, row in matrix_rows(doc):
        if ref not in expected:
            err("MATRIX-UNKNOWN", ref, "known reference", ref, row.line)
        if ref in known:
            err("MATRIX-DUP", ref, "one row", known[ref].line, row.line)
        known[ref] = row
        if packages is not None:
            if row.owner not in packages or row.owner in RESEARCH:
                err("MATRIX-OWNER", ref, "non-research package", row.owner, row.line)
            elif (gate := f"GATE-{packages[row.owner].stage}") != row.gate:
                err("MATRIX-GATE", ref, gate, row.gate, row.line)
        previous = old.get(ref)
        if previous and (previous.owner, previous.gate) != (row.owner, row.gate):
            err("MATRIX-BASE", ref, [previous.owner, previous.gate], [row.owner, row.gate], row.line)
    for ref in sorted(expected - known.keys()):
        err("MATRIX-MISSING", ref, "one row", None)
    counts = Counter((family(ref), row.gate) for ref, row in known.items())
    owners = Counter(row.owner for row in known.values())
    check_matrix_summary(doc, counts, owners, err)
    report.measure("matrix", references=len(known), packages=len(owners))
    if base is None or packages is None:
        report.undecided("matrix", "Package table or BASE matrix unavailable")


def check_matrix_summary(doc, counts, owners, err):
    tables = doc.section_tables("22.15")
    if tables:
        table = tables[0]
        for n, cells in table.rows:
            label = clean_id(cells[0])
            for header, value in zip(table.header[1:], cells[1:]):
                gate = first(GATE, header)
                expected = sum(count for (name, g), count in counts.items()
                               if (not gate or gate == g) and (label == "المجموع" or label == name))
                if number(value) != expected:
                    err("MATRIX-SUMMARY", f"{label}/{gate or 'total'}", expected, number(value), n)
    seen = set()
    for n, cells in doc.rows("22.15", 1):
        for package, value in zip(cells[::2], cells[1::2]):
            ident = clean_id(package)
            seen.add(ident)
            if number(value) != owners.get(ident) or ident not in owners:
                err("MATRIX-SUMMARY", ident, owners.get(ident), number(value), n)
    for ident in sorted(owners.keys() - seen):
        err("MATRIX-SUMMARY", ident, owners[ident], None)


def reachable(packages, ident, include_delivery=False):
    pending = [ident]
    found = set()
    while pending:
        member = pending.pop()
        package = packages.get(member)
        if package:
            edges = package.deps | package.research
            if include_delivery:
                edges.update(package.delivery_research)
            pending.extend(sorted(edges - found))
            found.update(edges)
    return found


def package_cycles(packages, err):
    done, stack = set(), []

    def visit(ident):
        if ident in stack:
            cycle = stack[stack.index(ident):] + [ident]
            err("PKG-CYCLE", ident, "acyclic", cycle, packages[ident].line)
        elif ident not in done and ident in packages:
            stack.append(ident)
            for dep in sorted(packages[ident].deps | packages[ident].research):
                visit(dep)
            stack.pop()
            done.add(ident)

    for ident in packages:
        visit(ident)


def check_package_prose(doc, packages, err):
    pattern = re.compile(
        rf"(?<![A-Za-z0-9_-])({PKG})(?![A-Za-z0-9_-])([^.;؛|·]{{0,45}}?)"
        rf"(?<!\w)بعد\s+(?:قبول\s+|اعتماد\s+)?(?:و)?({PKG})(?![A-Za-z0-9_-])"
        rf"((?:\s*[،,]\s*(?:و)?(?:{PKG})(?![A-Za-z0-9_-])|\s+و\s*(?:{PKG})(?![A-Za-z0-9_-]))*)"
    )
    own_rows = {p.line for p in packages.values()}
    for n, value in doc.prose():
        if n in own_rows:
            continue
        for match in pattern.finditer(plain(value)):
            ident = match[1]
            if ident not in packages or re.search(r"قبل|دون|لا\s|مشروط|إلى", match[2]):
                continue
            for dep in tokens(PKG, match[3] + match[4]):
                if dep not in reachable(packages, ident, include_delivery=True):
                    err("PKG-PROSE", f"{ident}/{dep}", "transitive dependency", dep, n)


def gate_rows(doc):
    return {gate: (n, cells) for n, cells in doc.rows("23.2", 0) if (gate := first(GATE, cells[0]))}


def check_research_text(doc, packages, err):
    rows = [(ident, p.line, p.cells[2:]) for ident, p in packages.items()]
    rows += [(gate, n, cells[1:]) for gate, (n, cells) in gate_rows(doc).items()]
    for ident, n, cells in rows:
        for cell in cells:
            for clause in re.split(r"؛|\.| · ", plain(cell)):
                if (set(tokens(PKG, clause)) & RESEARCH or re.search(r"جواز|\bpassport\b", clause, re.I)):
                    if not re.search(r"RFC|بحث|مشروط|متعد|قبل أي", clause):
                        err("PKG-TEXT-RESEARCH", ident, "research qualification", clause.strip(), n)


def check_packages(doc, base, packages, matrix, t_journeys, report):
    err = report.emitter("packages")
    research = parse_packages(doc, table=1)
    for index, group, expected in ((0, packages, 66), (1, research, 5)):
        seen = set()
        for n, cells in doc.rows("23.1", index):
            ident = clean_id(cells[0])
            if ident in seen:
                err("PKG-DUP", ident, "unique", ident, n)
            seen.add(ident)
        if len(group) != expected:
            tables = doc.section_tables("23.1")
            err("PKG-COUNT", "23.1", expected, len(group), tables[index].line if index < len(tables) else None)
    previous = parse_packages(base) | parse_packages(base, table=1) if base else {}
    all_packages = packages | research
    for ident, p in all_packages.items():
        for dep in sorted(set(tokens(PKG, p.cells[2])) | p.research):
            other = all_packages.get(dep)
            relation = f"{ident}/{dep}"
            if other is None and dep != "U46":
                err("PKG-UNDEFINED", relation, "defined dependency", dep, p.line)
            if ident in packages and dep in RESEARCH:
                if dep in p.deps and dep not in p.research:
                    err("PKG-RESEARCH", relation, "qualified dependency", dep, p.line)
            elif other and gate_rank(other.stage) > gate_rank(p.stage):
                err("PKG-PHASE", relation, p.stage, other.stage, p.line)
        old = previous.get(ident)
        declared = sorted(set(tokens(PKG, p.cells[2])))
        if old:
            prior = sorted(set(tokens(PKG, old.cells[2])))
            if (p.stage, declared) != (old.stage, prior):
                err("PKG-BASE", ident, [old.stage, prior], [p.stage, declared], p.line)
        if len(p.cells) >= 5 and ident in packages:
            owned = {ref for ref, row in matrix.items() if row.owner == ident}
            owned.update(t for t, row in t_journeys.items() if row.owner == ident)
            mentioned = set(refs(p.cells[4])) & owned
            if mentioned and mentioned != owned:
                err("PKG-ADDENDUM", ident, sorted(owned), sorted(mentioned), p.line)
    package_cycles(all_packages, err)
    for section, code, required in (
        ("17.8", "PKG-SUMMARY", {ident for ident, p in packages.items() if p.stage in {"0", "1", "2"}}),
        ("15.9", "PKG-U49", {"U49-core", "U49-full"}),
    ):
        summary = parse_packages(doc, section)
        for ident in sorted(required | summary.keys()):
            p, other = packages.get(ident), summary.get(ident)
            expected = [p.stage, sorted(p.deps)] if p else None
            observed = [other.stage, sorted(other.deps)] if other else None
            if not p or not other or expected != observed:
                err(code, ident, expected, observed, other.line if other else None)
    check_package_prose(doc, packages, err)
    check_research_text(doc, packages, err)
    report.measure("packages", packages=len(packages), research=len(research),
                   dependencies=sum(len(p.deps) for p in packages.values()))
    if base is None:
        report.undecided("packages", "BASE unavailable for package comparison")


def check_gates(doc, base, packages, report):
    err = report.emitter("gates")
    gates = gate_rows(doc)
    previous = gate_rows(base) if base else {}
    for ident in ["GATE-"+str(n) for n in range(7)] + ["GATE-6+"]:
        if ident not in gates:
            err("GATE-MISSING", ident, "present", None)
    for ident, (n, cells) in gates.items():
        for cell in (*cells[2:3], *cells[5:6], *cells[7:8]):
            for package in tokens(PKG, cell):
                if package in packages and gate_rank(packages[package].stage) > gate_rank(ident):
                    err("GATE-PHASE", f"{ident}/{package}", ident, packages[package].stage, n)
        if ident in previous:
            old_cells = previous[ident][1]
            for old, new in zip(old_cells[3:], cells[3:]):
                if old != new:
                    err("GATE-BASE", ident, old, new, n)
        if ident in {"GATE-2", "GATE-3"}:
            wanted = ("U49-core", "322/322", "control_ids") if ident == "GATE-2" else ("U49-full",)
            paragraphs = [value for line, value in doc.prose("23.2")
                          if line > max(row[0] for row in gates.values()) and not value.startswith("|")]
            variant = "U49-core" if ident == "GATE-2" else "U49-full"
            if (len(cells) < 8 or not all(term in cells[-1] for term in wanted)
                    or not any("رفض" in p and variant in p for p in paragraphs)):
                err("GATE-U49", ident, [*wanted, "rejection path"], cells[-1], n)
    report.measure("gates", gates=len(gates))
    if base is None:
        report.undecided("gates", "BASE unavailable for gate comparison")


@dataclass
class Journey:
    line: int
    rules: list
    owner: str
    gate: str
    support: list
    cells: list


def parse_t(doc):
    out = {}
    for n, cells in doc.rows("14.12.2"):
        if (ident := next(iter(refs(cells[0], r"T[0-9]{2}")), "")) and len(cells) >= 3:
            out[ident] = Journey(n, refs(cells[1]), first(PKG, cells[2]), first(GATE, cells[2]),
                                 refs(cells[2]), cells)
    return out


def parse_x(doc):
    return map_rows(doc, "14.11.2", r"X[0-9]{2}")


def check_reverse_index(doc, packages, matrix, t_rows, x_rows, report):
    err = report.emitter("reverse_index")
    owners = defaultdict(set)
    t_owners = defaultdict(set)
    x_owners = defaultdict(set)
    for ref, row in matrix.items():
        owners[row.owner].add(ref)
    for ident, row in t_rows.items():
        t_owners[row.owner].add(ident)
    for ident, (_, cells) in x_rows.items():
        if len(cells) >= 4:
            for package in tokens(PKG, cells[3]):
                x_owners[package].add(ident)
    seen = Counter()
    package_names = set()
    for n, cells in doc.rows("22.18"):
        if len(cells) < 6:
            continue
        ident = clean_id(cells[0])
        members = refs(cells[3])
        if ident in package_names:
            err("RIDX-DUP", ident, "one package row", "repeated", n)
        package_names.add(ident)
        expected_phase = packages[ident].stage if ident in packages else None
        if phase(cells[1]) != expected_phase:
            err("RIDX-PHASE", ident, expected_phase, cells[1], n)
        if number(cells[2]) != len(members):
            err("RIDX-COUNT", ident, len(members), number(cells[2]), n)
        for ref in members:
            seen[ref] += 1
            actual = matrix[ref].owner if ref in matrix else None
            if actual != ident:
                err("RIDX-OWNER", f"{ident}/{ref}", actual, ident, n)
            if seen[ref] > 1:
                err("RIDX-DUP", f"{ident}/{ref}", "unique", seen[ref], n)
        for ref in sorted(owners[ident] - set(members)):
            err("RIDX-MISSING", f"{ident}/{ref}", "present", None, n)
        compare_members(err, "RIDX-T", ident, t_owners[ident], refs(cells[4], r"T[0-9]{2}"), n)
        compare_members(err, "RIDX-X", ident, x_owners[ident], refs(cells[5], r"X[0-9]{2}"), n)
    for ident in sorted((owners.keys() | t_owners.keys() | x_owners.keys()) - package_names):
        for members, code in ((owners, "RIDX-MISSING"), (t_owners, "RIDX-T"), (x_owners, "RIDX-X")):
            for member in sorted(members[ident]):
                err(code, f"{ident}/{member}", "present", None)
    report.measure("reverse_index", references=sum(seen.values()), packages=len(package_names))


def batch_for(ref, row):
    if row.gate != "GATE-2":
        return None
    if row.owner != "U11-full":
        return "مسار مستقل"
    name = family(ref)
    if name == "PS":
        return "B2" if number(ref) <= 35 else "B3"
    return {"Q": "B1", "AUD": "B4", "BIN": "B4", "API": "B5", "IMP": "B6", "NUM": "B6"}.get(name)


def check_batches(doc, matrix, report):
    err = report.emitter("batches")
    expected = {ref: batch_for(ref, row) for ref, row in matrix.items()}
    seen = set()
    lanes = {}
    for n, cells in doc.rows("22.20"):
        if len(cells) < 4:
            continue
        label = clean_id(cells[0])
        members = refs(cells[3])
        lanes[label] = n
        if number(cells[2]) != len(members):
            err("BATCH-COUNT", label, len(members), number(cells[2]), n)
        for ref in members:
            if expected.get(ref) != label:
                err("BATCH-MEMBER", f"{label}/{ref}", expected.get(ref), label, n)
            if ref in seen:
                err("BATCH-DUP", f"{label}/{ref}", "unique", ref, n)
            seen.add(ref)
    for ref, label in expected.items():
        if label and ref not in seen:
            err("BATCH-MISSING", f"{label}/{ref}", "present", None, lanes.get(label))
    report.measure("batches", references=len(seen), lanes=len(lanes))


def journey_count(err, section, expected, actual, n=None):
    for ident in sorted(expected - actual.keys()):
        err("JRN-COUNT", ident, "present", None, n)
    for ident in sorted(actual.keys() - expected):
        err("JRN-COUNT", ident, "known journey", actual[ident][0], n)


def check_late(doc, matrix, t_rows, err):
    actual = map_rows(doc, "14.13", r"T[0-9]{2}")
    links = journeys = 0
    for ident, journey in t_rows.items():
        late = {rule: matrix[rule].gate for rule in journey.rules if rule in matrix
                and gate_rank(matrix[rule].gate) > gate_rank(journey.gate)}
        earliest = max([journey.gate, *late.values()], key=gate_rank)
        links += len(late)
        journeys += bool(late)
        n, cells = actual.get(ident, (None, []))
        observed = None
        if len(cells) >= 4:
            observed = [first(PKG, cells[1]), first(GATE, cells[1]),
                        dict(zip(refs(cells[2]), tokens(GATE, cells[2]))), first(GATE, cells[3])]
        expected = [journey.owner, journey.gate, late, earliest]
        if observed != expected:
            err("JRN-LATE", ident, expected, observed, n)
    totals = [(n, re.search(r"(\d+) صلة في (\d+) رحلة", value)) for n, value in doc.prose("14.13")
              if "**النتيجة:**" in value]
    n, match = next(iter(totals), (None, None))
    observed = [int(i) for i in match.groups()] if match else None
    if observed != [links, journeys] or [links, journeys] != [20, 13]:
        err("JRN-LATE", "14.13", [links, journeys], observed, n)


def check_transfer(doc, matrix, journeys, err):
    expected = {ref: [row.owner, row.gate] for ref, row in matrix.items() if row.owner == "U49-full"}
    expected.update({ref: [row.owner, row.gate] for ref, row in journeys.items() if row.owner == "U49-full"})
    rejection = set(expected)
    for ref in ("Q089", "Q091"):
        if ref in matrix:
            expected[ref] = [matrix[ref].owner, matrix[ref].gate]
    actual = {}
    for n, cells in doc.rows("22.19"):
        if len(cells) < 4:
            continue
        ident = clean_id(cells[1])
        assignment = [first(PKG, cells[3]), first(GATE, cells[3])]
        if ident in actual or expected.get(ident) != assignment:
            err("JRN-TRANSFER", ident, expected.get(ident), assignment, n)
        actual[ident] = assignment
    for ident in sorted(expected.keys() - actual.keys()):
        err("JRN-TRANSFER", ident, expected[ident], None)
    if len(doc.rows("22.19")) != 30:
        err("JRN-TRANSFER", "22.19", 30, len(doc.rows("22.19")))
    n, value = next(((n, p) for n, p in doc.prose("15.9") if p.startswith("**إن رُفض U49")), (None, ""))
    # The two unchanged U43 references are named separately in this paragraph.
    compare_members(err, "JRN-TRANSFER", "15.9", rejection, set(refs(value)) - {"Q089", "Q091"}, n)
    n, cells = map_rows(doc, "22.14", PKG).get("U49", (None, ["", ""]))
    compare_members(err, "JRN-TRANSFER", "U49", rejection, refs(cells[-1]), n)


def check_journeys(doc, base, packages, matrix, t_rows, x_rows, report):
    err = report.emitter("journeys")
    otp = map_rows(doc, "14.11.3", r"OTP-[0-9]{2}")
    t_cells = {ident: (j.line, j.cells) for ident, j in t_rows.items()}
    for section, prefix, count, items in (
        ("14.12.2", "T", 24, t_cells), ("14.11.2", "X", 10, x_rows), ("14.11.3", "OTP-", 17, otp)
    ):
        journey_count(err, section, ids(prefix, 1, count), items)
        seen = set()
        for n, cells in doc.rows(section):
            ident = next(iter(refs(cells[0], re.escape(prefix) + r"[0-9]{2}")), "")
            if ident and ident in seen:
                err("JRN-COUNT", ident, "unique", "repeated", n)
            seen.add(ident)
    inv = r"INV-[0-9]{2}"
    invoices = {}
    for section in ("10.6.1", "10.9"):
        for n, cells in doc.rows(section):
            ident = first(inv, cells[0])
            if ident:
                if ident in invoices:
                    err("JRN-COUNT", ident, "unique", "repeated", n)
                invoices[ident] = n, cells
    journey_count(err, "10.6.1/10.9", ids("INV-", 1, 9), invoices)
    t_edges = {(ident, ref) for ident, row in t_rows.items() for ref in row.rules}
    matrix_edges = {(ident, ref) for ref, row in matrix.items() for ident in row.journeys}
    previous_journeys = parse_t(base) if base else {}
    for ident, ref in sorted(t_edges ^ matrix_edges):
        previous = previous_journeys.get(ident)
        t_changed = previous is not None and (ref in previous.rules) != ((ident, ref) in t_edges)
        line = t_rows[ident].line if ident in t_rows and (t_changed or ref not in matrix) else matrix[ref].line
        err("JRN-T-EDGE", f"{ident}/{ref}", (ident, ref) in matrix_edges, (ident, ref) in t_edges, line)
    if len(t_edges) != 184 and t_edges == matrix_edges:
        err("JRN-T-EDGE", "14.12.2", 184, len(t_edges))
    for ident, row in t_rows.items():
        expected = f"GATE-{packages[row.owner].stage}" if row.owner in packages else None
        if expected != row.gate:
            err("JRN-T-OWNER", ident, expected, [row.owner, row.gate], row.line)
        for ref in row.support:
            if ref.startswith("X"):
                if ref not in x_rows or ident not in refs(x_rows[ref][1][-1], r"T[0-9]{2}"):
                    err("JRN-X-LINK", f"{ident}/{ref}", "return link", None, row.line)
            elif ref not in matrix:
                err("JRN-X-REF", f"{ident}/{ref}", "known reference", ref, row.line)
    for ident, (n, cells) in x_rows.items():
        if len(cells) < 5:
            continue
        known = matrix.keys() | t_rows.keys()
        for ref in refs(cells[2] + " " + cells[4]):
            if ref not in known:
                err("JRN-X-REF", f"{ident}/{ref}", "known reference or journey", ref, n)
        for package in tokens(PKG, cells[3]):
            if package not in packages:
                err("JRN-X-REF", f"{ident}/{package}", "known package", package, n)
    if base:
        old_t = {ident: (j.line, j.cells) for ident, j in parse_t(base).items()}
        for new, old in ((t_cells, old_t), (x_rows, parse_x(base)), (otp, map_rows(base, "14.11.3", r"OTP-[0-9]{2}"))):
            for ident, (n, cells) in new.items():
                if ident in old and cells != old[ident][1]:
                    err("JRN-BASE", ident, old[ident][1], cells, n)
    else:
        report.undecided("journeys", "BASE unavailable for journey comparison")
    check_late(doc, matrix, t_rows, err)
    check_transfer(doc, matrix, t_rows, err)
    report.measure("journeys", t=len(t_rows), x=len(x_rows), otp=len(otp), t_rule_edges=len(t_edges))


def csv_rows(text, columns, err, code):
    reader = csv.reader(io.StringIO(text, newline=""), strict=True)
    rows = []
    try:
        header = next(reader, [])
        if (columns is not None and header != columns) or "branch_id" not in header:
            err(code, "header", columns or "branch_id column", header, 1)
            if not header or len(header) != len(set(header)):
                return rows
        while True:
            n = reader.line_num + 1
            try:
                row = next(reader)
            except StopIteration:
                break
            if not row:
                continue
            if len(row) != len(header):
                err(code, row[0], len(header), len(row), n)
            else:
                rows.append((n, defaultdict(str, zip(header, row))))
    except csv.Error as exc:
        err(code, "csv", "valid CSV", str(exc), reader.line_num or 1)
    return rows


def positive(value):
    return bool(re.fullmatch(r"[0-9]*[1-9][0-9]*", value))


def check_branch_identity(err, n, row, expected):
    ident = row["branch_id"]
    for field, code in (("family", "FAMILY"), ("evidence_wp", "OWNER"), ("first_evidence_gate", "GATE")):
        if row[field] != expected[field]:
            err("REG-"+code, ident, expected[field], row[field], n)
    if (row["ref"], row["branch"]) != (expected["ref"], expected["branch"]):
        err("REG-UNKNOWN", ident, [expected["ref"], expected["branch"]], [row["ref"], row["branch"]], n)


def design_hash(row):
    return sha("\x1f".join(row[field] for field in DESIGN_FIELDS).encode("utf-8"))


def check_work_state(err, n, row, template):
    ident = row["branch_id"]
    for field, allowed in (
        ("definition_status", ("NAMED",)),
        ("applicability", ("PENDING", "APPLICABLE", "NOT_APPLICABLE")),
        ("design_status", ("NOT_DESIGNED", "DESIGNED")),
        ("reevaluation", ("", "REEVALUATION_REQUIRED", "ORPHANED")),
    ):
        if row[field] not in allowed:
            err("REG-ENUM", ident, list(allowed), row[field], n, field)
    designed = row["design_status"] == "DESIGNED"
    if designed:
        for field in DESIGN_FIELDS:
            if not row[field].strip():
                err("REG-DESIGN", ident, "non-empty", row[field], n, field)
    expected = design_hash(row) if designed else ""
    if row["design_hash"] != expected:
        err("REG-DESIGN-HASH", ident, expected, row["design_hash"], n)
    na = row["applicability"] == "NOT_APPLICABLE"
    if na != bool(row["not_applicable_reason"].strip()) or (na and designed):
        err("REG-NA", ident, "reason exactly for NOT_APPLICABLE, with no design", row["applicability"], n)
    current = template.get("rule_version", row["rule_version"])
    if row["reevaluation"] != "REEVALUATION_REQUIRED" and (
        row["rule_version"] != current or (designed and row["design_rule_version"] != current)
    ):
        err("REG-RULE-VERSION", ident, current, [row["rule_version"], row["design_rule_version"]], n)


def check_branches(text, matrix, report, template=None, base_register=None):
    is_template = template is None
    name, file = ("branch_template", "TEMPLATE") if is_template else ("branch_register", "WORK")
    err = report.emitter(name, file)
    if is_template:
        expected = {
            f"TC-{ref}-{branch}": dict(ref=ref, branch=branch, family=family(ref),
                                      evidence_wp=row.owner, first_evidence_gate=row.gate)
            for ref, row in matrix.items() for branch in "PNF"
        }
    else:
        expected = template
    rows = {}
    for n, row in csv_rows(text, TEMPLATE_COLUMNS if is_template else WORK_COLUMNS, err, "REG-COLUMNS"):
        ident = row["branch_id"]
        if ident in rows:
            err("REG-DUP", ident, "unique", ident, n)
        rows[ident] = row
        if ident in expected:
            check_branch_identity(err, n, row, expected[ident])
        elif is_template or row["reevaluation"] != "ORPHANED":
            err("REG-UNKNOWN", ident, "known branch or tracked orphan", ident, n)
        if not positive(row["rule_version"]):
            err("REG-ENUM", ident, "positive rule version", row["rule_version"], n, "rule_version")
        if not is_template:
            check_work_state(err, n, row, expected.get(ident, {}))
    required = expected.keys()
    if base_register is not None:
        required = required | {row["branch_id"] for _, row in csv_rows(base_register, None, err, "REG-COLUMNS")}
    for ident in sorted(required - rows.keys()):
        err("REG-MISSING", ident, "present", None)
    report.measure(name, named=len(rows))
    if not is_template:
        report.measure(name, applicability_decided=sum(r["applicability"] != "PENDING" for r in rows.values()),
                       not_applicable=sum(r["applicability"] == "NOT_APPLICABLE" for r in rows.values()),
                       designed=sum(r["design_status"] == "DESIGNED" for r in rows.values()), run=0, passed=0)
    return rows


def backticks(value):
    return re.findall(r"\x60([^\x60]+)\x60", value)


def run_enums(doc):
    out = {}
    for n, cells in doc.rows("22.16"):
        if len(cells) >= 2 and clean_id(cells[0]) in RUN_COLUMNS:
            out[clean_id(cells[0])] = set(backticks(cells[1]))
    for table in doc.section_tables("12.1"):
        if table.header[0].startswith("الحالة"):
            out["conformance_status"] = {clean_id(c[0]) for _, c in table.rows}
            break
    return out


def check_run_state(n, row, err):
    ident = row["branch_id"]
    status, result, effect, validity, conformance = (row[key] for key in (
        "execution_status", "test_result", "observed_effect", "evidence_validity", "conformance_status"))
    if status != "RUN" and result:
        err("RUN-NOT-EXECUTED", ident, "", result, n)
    if result == "PASS":
        if (not re.fullmatch(r"(?:[0-9a-fA-F]{40}|[0-9a-fA-F]{64})", row["implementation_sha"])
                or not re.fullmatch(r"[0-9a-fA-F]{64}", row["evidence_sha256"])
                or not row["evidence_ref"].strip() or not validity):
            err("RUN-EVIDENCE", ident, "implementation and evidence identity and validity", "incomplete", n)
    allowed_invalid = {"EVIDENCE_INVALID", "INDETERMINATE"} if effect == "UNKNOWN_EXTERNAL" else {"EVIDENCE_INVALID"}
    if ((validity in {"INCOMPLETE", "CORRUPT"} and conformance not in allowed_invalid)
            or (conformance == "PASS" and result != "PASS")
            or (status in {"ENV_UNAVAILABLE", "NOT_RUN"} and conformance != "NOT_TESTED")):
        err("RUN-CONFORMANCE", ident, "conformance consistent with execution and evidence", conformance, n)
    if ((row["enforcement_outcome"] == "PREVENTED" and effect != "NONE")
            or (result == "PASS" and (effect == "UNKNOWN_EXTERNAL" or
                                      (ident.endswith("-N") and effect in {"WRITE_OCCURRED", "PARTIAL"})))):
        err("RUN-EFFECT", ident, "effect consistent with enforcement and result", effect, n)


def out_of_scope_design(branch):
    return (branch["reevaluation"] == "REEVALUATION_REQUIRED"
            and branch["applicability"] == "NOT_APPLICABLE"
            and branch["not_applicable_reason"].strip()
            and branch["design_status"] == "NOT_DESIGNED"
            and not branch["design_hash"]
            and all(branch[field].strip() for field in DESIGN_FIELDS))


def check_run_log(doc, text, template, work, report):
    err = report.emitter("run_log", "RUNLOG")
    rows = csv_rows(text, RUN_COLUMNS, err, "RUN-COLUMNS")
    enums = run_enums(doc)
    if not all(enums.get(field) for field in RUN_COLUMNS[5:12]):
        report.undecided("run_log", "One or more run enumerations are unavailable")
    keys = set()
    ran, passed = 0, 0
    for n, row in rows:
        ident = row["branch_id"]
        current = template.get(ident, {}).get("rule_version")
        branch = work.get(ident)
        if branch is None and current is None:
            err("RUN-UNKNOWN-BRANCH", ident, "known branch", ident, n)
        for field, values in enums.items():
            if values and row[field] not in values and (row[field] or field in {"execution_status", "conformance_status"}):
                err("RUN-ENUM", ident, sorted(values), row[field], n, field)
        key = tuple(row[field] for field in RUN_COLUMNS[:5])
        normalized = (*key[:4], int(key[4]) if positive(key[4]) else key[4])
        if normalized in keys or not positive(key[4]):
            err("RUN-KEY", ident, "unique key and positive attempt", list(key), n)
        keys.add(normalized)
        version = row["rule_version"]
        if not positive(version) or (current and positive(current) and int(version) > int(current)):
            err("RUN-RULE-VERSION", ident, current, version, n)
        check_run_state(n, row, err)
        if row["execution_status"] == "RUN":
            if branch and out_of_scope_design(branch):
                continue
            if not branch or branch["design_status"] != "DESIGNED" or branch["applicability"] == "NOT_APPLICABLE":
                err("RUN-UNDESIGNED", ident, "designed applicable branch", branch["design_status"] if branch else None, n)
            if current and positive(version) and positive(current) and int(version) == int(current):
                ran += 1
                passed += row["test_result"] == "PASS"
    report.measure("run_log", rows=len(rows), run=ran, passed=passed)
    report.measure("branch_register", run=ran, passed=passed)
    return rows


def check_history(previous, work, runs, report):
    report.checks["history"]["status"] = "PASS"
    err = report.emitter("history", "WORK")
    emit_run = report.emitter("history", "RUNLOG")
    for key in ("WORK", "RUNLOG"):
        if key not in previous:
            report.undecided("history", f"Previous {key} unavailable")
    if "WORK" in previous:
        for n, row in csv_rows(previous["WORK"], WORK_COLUMNS, err, "HIST-BRANCH"):
            ident = row["branch_id"]
            current = work.get(ident)
            if current is None:
                err("HIST-BRANCH", ident, "present", None, n)
                continue
            allowed_resets = set()
            if row["applicability"] == "APPLICABLE" and row["design_status"] == "DESIGNED" and out_of_scope_design(current):
                allowed_resets.add("design_status")
            if (current["reevaluation"] == "REEVALUATION_REQUIRED" and row["applicability"] == "NOT_APPLICABLE"
                    and current["applicability"] == "APPLICABLE" and not current["not_applicable_reason"].strip()):
                allowed_resets.add("not_applicable_reason")
            reset_values = {"applicability": "PENDING", "design_status": "NOT_DESIGNED"}
            for field in (*DESIGN_FIELDS, "applicability", "not_applicable_reason", "design_status"):
                if field in allowed_resets:
                    continue
                old, new = row[field], current[field]
                empty = {"", reset_values.get(field, "")}
                if (old.strip() not in empty and old != new
                        and (new.strip() in empty or current["reevaluation"] != "REEVALUATION_REQUIRED")):
                    err("HIST-DESIGN", ident, old, new, n, field)
    if "RUNLOG" in previous:
        old_runs = csv_rows(previous["RUNLOG"], RUN_COLUMNS, emit_run, "HIST-RUN")
        for index, (n, row) in enumerate(old_runs):
            if index >= len(runs) or row != runs[index][1]:
                emit_run("HIST-RUN", row["branch_id"], "unchanged prefix", None, n)
    versions = defaultdict(set)
    for _, row in runs:
        for field in ("evidence_ref", "evidence_sha256"):
            if row[field] and positive(row["rule_version"]):
                versions[row["branch_id"], field, row[field]].add(int(row["rule_version"]))
    for n, row in runs:
        if positive(row["rule_version"]) and any(
            int(row["rule_version"]) > min(versions[row["branch_id"], field, row[field]])
            for field in ("evidence_ref", "evidence_sha256") if row[field]
        ):
            emit_run("HIST-CARRY", row["branch_id"], "new evidence for new rule", row["evidence_ref"], n)


class ObjectPairs(list):
    pass


def json_values(value, path="$", duplicates=None):
    if isinstance(value, ObjectPairs):
        result = {}
        for key, item in value:
            child = path + "." + key
            if key in result:
                duplicates.append(child)
            result[key] = json_values(item, child, duplicates)
        return result
    if isinstance(value, list):
        return [json_values(item, f"{path}[{i}]", duplicates) for i, item in enumerate(value)]
    return value


def reject_constant(value):
    raise ValueError(f"Invalid JSON constant {value}")


def json_load(text):
    duplicates = []
    value = json.loads(text, object_pairs_hook=ObjectPairs, parse_constant=reject_constant)
    if isinstance(value, list) and not isinstance(value, ObjectPairs):
        records = []
        for item in value:
            paths = []
            records.append((json_values(item, duplicates=paths), paths))
        return records
    return [(json_values(value, duplicates=duplicates), duplicates)]


@dataclass
class Record:
    value: dict
    ident: str
    file: str
    line: int | None

    def error(self, report, code, path, expected, observed):
        report.error("json_contracts", "JSON-"+code, f"{self.ident}:{path}", expected, observed, self.line, self.file)


def records_from_text(text, file, line, report, example=False):
    try:
        decoded = json_load(text)
    except (ValueError, RecursionError) as exc:
        report.error("json_contracts", "JSON-SYNTAX", "1:$", "valid JSON", str(exc),
                     (line or 1) + getattr(exc, "lineno", 1) - 1, file)
        return []
    records = []
    for pos, (value, duplicates) in enumerate(decoded, 1):
        if example and (not isinstance(value, dict) or "record_type" not in value):
            continue
        if not isinstance(value, dict):
            value = {"record_type": None}
        ident = next((value[k] for k in ("decision_id", "work_package_id", "rule_id", "id")
                      if isinstance(value.get(k), str) and value[k]), str(pos))
        record = Record(value, ident, file, line)
        for path in duplicates:
            record.error(report, "DUPKEY", path, "unique key", "repeated")
        records.append(record)
    return records


def schema_validators(texts, report):
    schemas = {}
    version = None
    try:
        import jsonschema
        from referencing import Registry
    except ImportError:
        report.undecided("json_contracts", "jsonschema is unavailable")
        return schemas, version
    for kind in RECORD_TYPES:
        if kind not in texts:
            continue
        err = report.emitter("json_contracts", kind)
        try:
            entries = json_load(texts[kind])
            schema, duplicates = entries[0]
            if (duplicates or not isinstance(schema, dict)
                    or schema.get("$schema") != "https://json-schema.org/draft/2020-12/schema"):
                raise ValueError("Expected a unique-key Draft 2020-12 schema")
            jsonschema.Draft202012Validator.check_schema(schema)
            properties = schema.get("properties", {})
            constant = properties.get("record_schema_version", {}).get("const")
            if not isinstance(constant, str) or not constant or (version is not None and constant != version):
                raise ValueError("record_schema_version must pin the shared constant")
            version = constant
            schemas[kind] = schema
        except (ValueError, IndexError, AttributeError, jsonschema.SchemaError, RecursionError) as exc:
            err("SCHEMA-INVALID", "$", "valid schema with shared version", str(exc).splitlines()[0])
    return {kind: jsonschema.Draft202012Validator(schema, registry=Registry(),
                                                format_checker=jsonschema.Draft202012Validator.FORMAT_CHECKER)
            for kind, schema in schemas.items()}, version


def json_path(parts):
    return "$" + "".join(f"[{p}]" if isinstance(p, int) else "." + p for p in parts)


def check_json_state(record, report):
    data = record.value
    if data.get("record_type") not in ("wp_record", "local_trace_record"):
        return
    tests = data.get("tests") if data.get("record_type") == "wp_record" else [data]
    if not isinstance(tests, list):
        return
    for index, test in enumerate(tests):
        if not isinstance(test, dict):
            continue
        path = "$" if test is data else f"$.tests[{index}]"
        runs = test.get("execution_status") == "RUN"
        result = test.get("test_result")
        if not runs and result is not None:
            record.error(report, "STATE", path + ".test_result", None, result)
        if runs and result == "PASS" and not test.get("evidence_ref"):
            record.error(report, "STATE", path + ".evidence_ref", "evidence reference", test.get("evidence_ref"))
        if data.get("status") == "ACCEPTED" and not (runs and result == "PASS"):
            record.error(report, "STATE", path, "RUN and PASS", [test.get("execution_status"), result])
    if data.get("status") == "ACCEPTED" and not data.get("reviewer_id"):
        record.error(report, "STATE", "$.reviewer_id", "reviewer", data.get("reviewer_id"))


def json_list(value):
    return value if isinstance(value, list) else []


def json_string(value):
    return value if isinstance(value, str) else ""


def check_json_relations(record, packages, matrix, journeys, report):
    data = record.value

    def compare(path, expected, observed):
        if expected != observed:
            record.error(report, "RELATION", path, expected, observed)

    if data.get("record_type") == "wp_record" and packages is not None:
        ident = json_string(data.get("work_package_id"))
        p = packages.get(ident)
        if p is None:
            record.error(report, "RELATION", "$.work_package_id", "known package", ident)
            return
        compare("$.phase", number(p.stage), data.get("phase"))
        if "gate" in data:
            compare("$.gate", "GATE-"+p.stage, data["gate"])
        for key in ("depends_on", "dependencies"):
            if key in data:
                value = data[key]
                actual = sorted(json_string(item) for item in value) if isinstance(value, list) else value
                compare("$."+key, sorted(p.deps), actual)
        known = {f"TC-{ident}", f"TC-{ident.split('-')[0]}"}
        known.update(f"TC-{ref}" for ref, row in (matrix or {}).items() if row.owner == ident)
        known.update(f"TC-{ref}" for ref, row in (journeys or {}).items() if row.owner == ident)
        for i, item in enumerate(json_list(data.get("tests"))):
            if isinstance(item, dict):
                test = json_string(item.get("id"))
                if re.sub(r"-[PNF]$", "", test) not in known:
                    record.error(report, "RELATION", f"$.tests[{i}].id", "test for "+ident, test)
    if data.get("record_type") == "local_trace_record" and matrix is not None:
        rule = json_string(data.get("rule_id"))
        row = matrix.get(rule)
        if row is None:
            record.error(report, "RELATION", "$.rule_id", "matrix reference", rule)
            return
        compare("$.test_id", "TC-"+rule, data.get("test_id"))
        compare("$.work_package", row.owner, data.get("work_package"))
        if "phase_gate" in data:
            compare("$.phase_gate", row.gate, data["phase_gate"])
        if data.get("scenario") is not None and data["scenario"] not in row.journeys:
            record.error(report, "RELATION", "$.scenario", row.journeys, data["scenario"])


def check_json(doc, texts, external, packages, matrix, journeys, report):
    schemas, version = schema_validators(texts, report)
    examples = []
    if doc:
        for fence in doc.fences:
            if fence.info == "json" and fence.end and not doc.in_section(fence.start, "24.10"):
                examples.extend(records_from_text("\n".join(doc.lines[fence.start:fence.end-1]),
                                                  "DOC", fence.start+1, report, example=True))
    types = Counter(json_string(record.value.get("record_type")) for record in examples)
    if doc:
        for kind, minimum in (("wp_record", 2), ("local_trace_record", 1)):
            if types[kind] < minimum:
                report.emitter("json_contracts")("JSON-MISSING", kind, minimum, types[kind])
    for record in examples + external:
        data = record.value
        kind = json_string(data.get("record_type"))
        if kind not in RECORD_TYPES:
            record.error(report, "TYPE", "$.record_type", list(RECORD_TYPES), data.get("record_type"))
        elif kind in schemas:
            validator = schemas[kind]
            for failure in sorted(validator.iter_errors(data), key=lambda item: (json_path(item.path), item.message)):
                record.error(report, "SCHEMA", json_path(failure.path), failure.validator_value, failure.instance)
        for field in ("release_authorized", "deployment_authorized"):
            if field in data:
                record.error(report, "DERIVED", "$."+field, "absent", data[field])
        for index, control in enumerate(json_list(data.get("control_ids"))):
            if refs(json_string(control)):
                record.error(report, "CONTROL-REF", f"$.control_ids[{index}]", "official control id", control)
        check_json_relations(record, packages, matrix, journeys, report)
        check_json_state(record, report)
    report.measure("json_contracts", examples=dict(types), external=len(external), schema_version=version)
    if len(schemas) != len(RECORD_TYPES) or doc is None or packages is None or matrix is None or journeys is None:
        report.undecided("json_contracts", "One or more schema, document, package or matrix prerequisites unavailable")
    return examples, version


AUTHORITIES = {
    "annex_content_acceptance": "founder", "document_adoption": "founder", "u49_decision": "founder",
    "research_promotion": "founder", "remediation_approval": "founder", "phase_acceptance": "gate_owner",
    "release_authorization": "release_manager", "deployment_authorization": "environment_owner",
    "exception_grant": "decision_owner",
}
DEC_ID = r"DEC-[0-9]{4}-[0-9]{3}"


def check_decision_table(doc, report):
    err = report.emitter("decisions")
    enums = {clean_id(c[0]): set(backticks(c[1])) for _, c in doc.rows("0.7.1") if len(c) >= 2}
    seen = set()
    for n, cells in doc.rows("0.7.2"):
        if len(cells) < 6:
            continue
        ident, kind, verdict, effect, approver, reviewer = map(clean_id, cells[:6])
        if ident == "—" and verdict == "لا سجل" and effect == "—" and all(
            name in AUTHORITIES for name in backticks(cells[1])
        ):
            continue
        if (not re.fullmatch(DEC_ID, ident) or ident in seen or kind not in AUTHORITIES
                or verdict not in enums.get("verdict", ()) or effect not in enums.get("effect_status", ())):
            err("DEC-TABLE", ident, "valid unique decision row", [kind, verdict, effect], n)
        seen.add(ident)
        if kind in {"document_adoption", "phase_acceptance"} and verdict == "APPROVED":
            if reviewer in {"", "—", approver}:
                err("DEC-NO-REVIEWER", ident, "independent reviewer", reviewer, n)
    report.measure("decisions", table_decisions=len(seen))


def date_time(value):
    if isinstance(value, str):
        try:
            result = datetime.fromisoformat(value)
            return result if result.tzinfo else result.replace(tzinfo=timezone.utc)
        except ValueError:
            return None
    return None


def decision_issues(data, as_of):
    if as_of is None:
        return {}
    issues = {}
    start = date_time(data.get("effective_from"))
    decided = date_time(data.get("decided_at"))
    end = date_time(data.get("expires_at"))
    if not start or not decided or max(start, decided) > as_of:
        issues["NOT-YET"] = ["effective by as-of", data.get("effective_from")]
    if end and end <= as_of:
        issues["EXPIRED"] = ["expires after as-of", data.get("expires_at")]
    for field, code in (("revoked_by", "REVOKED"), ("superseded_by", "SUPERSEDED")):
        if data.get(field):
            issues[code] = [None, data[field]]
    if data.get("effect_status") != "EFFECTIVE" or issues:
        issues["STATUS"] = ["EFFECTIVE and current", data.get("effect_status")]
    authority = AUTHORITIES.get(json_string(data.get("decision_type")))
    if data.get("authority") != authority:
        issues["AUTHORITY"] = [authority, data.get("authority")]
    return issues


def effective(data, kind, as_of, verdict="APPROVED"):
    return (as_of is not None and data.get("decision_type") == kind and data.get("verdict") == verdict
            and not decision_issues(data, as_of))


def decision_scope(data):
    scope = data.get("scope")
    return scope if isinstance(scope, dict) else {}


def check_authorization(record, field, decisions, packages, as_of, report):
    data = record.value
    decision_id = data.get(field)
    if not isinstance(decision_id, str) or not decision_id:
        return
    package = data.get("work_package_id") or data.get("work_package") or record.ident
    ident = f"{package}/{decision_id}"

    def emit(code, expected, observed):
        report.error("decisions", "DEC-"+code, ident, expected, observed, record.line, record.file)

    lookup = decisions.get(decision_id)
    if not lookup:
        emit("UNKNOWN", "decision record", None)
        return
    decision = lookup.value
    if decision.get("decision_type") != field:
        emit("TYPE", field, decision.get("decision_type"))
    if decision.get("verdict") != "APPROVED":
        emit("VERDICT", "APPROVED", decision.get("verdict"))
    for code, (expected, actual) in decision_issues(decision, as_of).items():
        emit(code, expected, actual)
    if field == "phase_acceptance":
        scope = decision_scope(decision)
        p = packages.get(json_string(package)) if packages else None
        gate = data.get("gate") or data.get("phase_gate") or ("GATE-"+p.stage if p else None)
        if package not in json_list(scope.get("work_packages")) and (
            gate is None or gate not in json_list(scope.get("gates"))
        ):
            emit("SCOPE", [package, gate], scope)
    for key, code in (("artifact_sha256", "ARTIFACT"), ("environment_id", "ENVIRONMENT")):
        relevant = key in decision or key in data
        if relevant and data.get(key) != decision.get(key) and (field == "deployment_authorization"
                                                                or field == "release_authorization" and code == "ARTIFACT"):
            emit(code, decision.get(key), data.get(key))
    if field == "deployment_authorization" and as_of is not None:
        release_id = json_string(decision.get("release_authorization_ref"))
        release = decisions.get(release_id)
        artifact = decision.get("artifact_sha256") or data.get("artifact_sha256")
        if (not release or not artifact or release.value.get("artifact_sha256") != artifact
                or not effective(release.value, "release_authorization", as_of)):
            emit("RELEASE-REF", "effective release for same artifact", release_id)


def check_decisions(doc, raw_doc, example_records, external, packages, matrix, journeys, as_of, report):
    if doc:
        check_decision_table(doc, report)
    decisions = {}
    duplicate_ids = set()
    for item in external:
        if item.value.get("record_type") != "decision_record":
            continue
        ident = json_string(item.value.get("decision_id"))
        if not ident:
            continue
        if ident in decisions or ident in duplicate_ids:
            report.error("decisions", "DEC-DUP", ident, "unique decision id", ident, item.line, item.file)
            decisions.pop(ident, None)
            duplicate_ids.add(ident)
        else:
            decisions[ident] = item
    for record in example_records + external:
        for field in ("phase_acceptance", "release_authorization", "deployment_authorization"):
            check_authorization(record, field, decisions, packages, as_of, report)
    promotions = set()
    rejected_u49 = False
    revision = None
    if doc:
        for _, _, title, _ in doc.headings:
            if match := re.search(r"Revision ([0-9.]+)", title):
                revision = match[1]
                break
    for item in decisions.values():
        data = item.value
        kind = data.get("decision_type")
        scope = decision_scope(data)
        if kind == "document_adoption" and doc and raw_doc is not None:
            digest = sha(raw_doc)
            named_hash = scope.get("document_sha256", data.get("artifact_sha256"))
            named_revision = scope.get("document_revision", scope.get("revision"))
            if (named_hash, named_revision) != (digest, revision):
                report.error("decisions", "DEC-SCOPE", item.ident, [digest, revision],
                             [named_hash, named_revision], item.line, item.file)
        if kind in ("document_adoption", "phase_acceptance") and data.get("verdict") == "APPROVED":
            reviewer = data.get("reviewer_id")
            if not reviewer or reviewer in (data.get("approver_id"), scope.get("author_id")):
                report.error("decisions", "DEC-NO-REVIEWER", item.ident, "independent reviewer",
                             reviewer, item.line, item.file)
        if effective(data, "research_promotion", as_of):
            promotions.update(json_string(x) for x in json_list(scope.get("features")))
        if kind == "u49_decision" and data.get("verdict") == "REJECTED" and as_of is not None:
            rejected_u49 |= not (decision_issues(data, as_of).keys() - {"STATUS"})
    if rejected_u49:
        for ident, row in ((matrix or {}) | (journeys or {})).items():
            if row.owner in {"U49-core", "U49-full"}:
                report.emitter("decisions")("DEC-U49-REJECTED", ident, "alternative owner", row.owner, row.line)
    if packages is not None and as_of is not None:
        for record in example_records + external:
            data = record.value
            if data.get("record_type") != "wp_record" or data.get("status") != "ACCEPTED":
                continue
            ident = json_string(data.get("work_package_id"))
            for feature in sorted({p.split("-")[0] for p in reachable(packages, ident) & RESEARCH} - promotions):
                report.error("decisions", "DEC-RESEARCH", f"{ident}/{feature}", "effective promotion",
                             None, record.line, record.file)
    report.measure("decisions", external_decisions=len(decisions))
    if doc is None or as_of is None or packages is None or matrix is None or journeys is None:
        report.undecided("decisions", "Document, date or relationship prerequisites unavailable")


def check_invoice(doc, payload, report):
    err = report.emitter("invoice")
    candidates = [f for f in doc.fences if not doc.in_section(f.start, "24.10")
                  and (f.info.lower() == "html" and len(f.mark) == 4
                       or doc.in_section(f.start, "10.6.1") and
                       (f.info.lower() == "html" or len(f.mark) == 4))]
    good = [f for f in candidates if f.end and doc.lines[f.start-1] == "\x60"*4+"html"]
    if len(good) != 1 or len(candidates) != 1:
        n = candidates[-1].start if candidates else None
        err("INV-FENCE", "invoice", "one exact four-backtick html fence", len(good), n)
    if len(good) == 1 and payload is not None:
        fence = good[0]
        expected = payload.split(b"\n")
        joined = "\n".join(doc.lines[fence.start:fence.end-1]).encode("utf-8")
        actual = joined.split(b"\n")
        if expected != actual:
            for index in range(max(len(actual), len(expected))):
                a = actual[index] if index < len(actual) else b""
                b = expected[index] if index < len(expected) else b""
                if a != b:
                    err("INV-PAYLOAD", "invoice", b.decode("utf-8"), a.decode("utf-8"), fence.start+index+1)
                    break
        report.measure("invoice", payload_lines=len(actual))
    if payload is None:
        report.undecided("invoice", "INVOICE unavailable for payload comparison")
    html = re.compile(r"<\s*/?\s*([a-z][\w:-]*)\b([^<>]*)>", re.I)
    forbidden = set("script style iframe object embed link meta form input button svg".split())
    visible = dict(doc.prose())
    source = "\n".join(CODE.sub("", visible.get(n, "")) for n in range(1, len(doc.lines)+1))
    linebreaks = [match.start() for match in re.finditer("\n", source)]
    for tag in html.finditer(source):
        name = tag[1].lower()
        n = bisect_left(linebreaks, tag.start()) + 1
        if name in forbidden:
            err("INV-EXEC", name, "no executable element", name, n)
        for attr in re.finditer(r"\s(on[\w:-]+)\s*=", tag[2], re.I):
            attr_line = bisect_left(linebreaks, tag.start(2) + attr.start(1)) + 1
            err("INV-EXEC", attr[1].lower(), "no event handler", attr[1], attr_line)


def check_statements(doc, history_ids, version, examples, template, work, report):
    err = report.emitter("statements")
    if version:
        for pattern, prose in ((r"إصداره \x60([^\x60]+)\x60", True), (r"^\| \x60record_schema_version\x60 \| \x60([^\x60]+)\x60", False)):
            n, match = next(((n, m) for n, value in doc.prose("20.7") if (m := re.search(pattern, value))),
                            (None, None))
            actual = match[1] if match else None
            if actual != version:
                err("STMT-SCHEMA-VERSION", "record_schema_version", version, actual, n)
        for record in examples:
            actual = record.value.get("record_schema_version")
            if actual != version:
                err("STMT-SCHEMA-VERSION", f"{record.ident}:$.record_schema_version", version, actual, record.line)
    if history_ids is not None:
        additions = set()
        for n, value in doc.visible.items():
            if ADD_MARKER in value:
                additions.update(re.findall(r"\bA[0-9]{2}\b", value.split(ADD_MARKER, 1)[1]))
        gaps = map_rows(doc, "24.11", r"H[0-9]{2}")
        for prefix, observed in (("K", history_ids), ("A", additions), ("H", set(gaps))):
            n, match = next(((n, m) for n, value in doc.prose("0.8")
                             if (m := re.search(rf"\x60{prefix}([0-9]+)\x60–\x60{prefix}([0-9]+)\x60", value))),
                            (None, None))
            claimed = ids(prefix, int(match[1]), int(match[2])) if match else set()
            if observed != claimed:
                err("STMT-RANGE", prefix, sorted(observed), sorted(claimed), n)
        measured = report.checks["preservation"]["measured"]
        fields = ("base_lines", "identical", "edited", "lost", "document_lines", "added")
        rows = doc.rows("24.11", 2)
        regular = []
        compatibility = []
        for n, cells in rows:
            ident = clean_id(cells[0])
            row = (n, ident, number(cells[-1]))
            if ident.startswith("أسطر مراسي التوافق"):
                compatibility.append(row)
            else:
                regular.append(row)
        for group, keys in ((regular, fields), (compatibility, ("compatibility",))):
            if len(group) != len(keys):
                err("STMT-COUNT", "24.11", len(keys), len(group), group[0][0] if group else None)
            for (n, ident, observed), key in zip(group, keys):
                if observed != measured[key]:
                    err("STMT-COUNT", ident, measured[key], observed, n)
        if len(regular) == len(fields) and len(compatibility) == 1:
            claims = dict(zip(fields, (entry[2] for entry in regular)))
            claims["compatibility"] = compatibility[0][2]
            if all(count is not None for count in claims.values()):
                total = sum(claims[key] for key in ("identical", "edited", "added", "compatibility"))
                if claims["document_lines"] != total:
                    err("STMT-COUNT", "24.11", total, claims["document_lines"], regular[4][0])
    status = report.checks["branch_register"]["measured"]
    snapshot = any(status.get(k, 0) for k in ("applicability_decided", "designed", "run"))
    report.measure("statements", release_snapshot=bool(snapshot))
    for index, (n, cells) in enumerate(doc.rows("22.17.1", 0)):
        actual = number(cells[-1])
        fields = ("named", "applicability_decided", "not_applicable", "designed", "run", "passed")
        if index == 0 and template is not None and len(template) != actual:
            err("STMT-COUNT", clean_id(cells[0]), len(template), actual, n)
        elif 0 < index < len(fields) and work is not None and not snapshot and status.get(fields[index]) != actual:
            err("STMT-COUNT", clean_id(cells[0]), status.get(fields[index]), actual, n)
    if work and any(row["applicability"] == "PENDING" for row in work.values()):
        seen = set()
        for section in ("22.17", "22.17.1"):
            for n, cells in doc.rows(section, 0):
                if n not in seen and re.search(r"[0-9]\s*[%٪]", cells[-1]):
                    err("STMT-PERCENT", clean_id(cells[0]), "no percentage while pending", cells[-1], n)
                seen.add(n)
    if any(value is None for value in (history_ids, version, template, work)):
        report.undecided("statements", "Preservation, schema or register measurements unavailable")


def read_records(directory, root, report):
    report.checks["records"]["status"] = "PASS"
    records = []
    if not directory.is_dir():
        report.undecided("records", "Records directory unavailable")
        report.emitter("json_contracts", directory.name)("JSON-SYNTAX", "1:$", "readable records directory", None)
        return records
    for path in sorted(directory.rglob("*.json")):
        try:
            name = Path(os.path.relpath(path, root)).as_posix()
        except ValueError:
            name = path.relative_to(directory).as_posix()
        try:
            text = path.read_bytes().decode("utf-8")
        except (OSError, UnicodeError):
            report.emitter("json_contracts", name)("JSON-SYNTAX", "1:$", "readable UTF-8 JSON", None)
            continue
        records.extend(records_from_text(text, name, None, report))
    report.measure("records", records=len(records))
    return records


def reference_date(doc):
    if doc:
        for _, value in doc.prose():
            if value.startswith("| التاريخ المرجعي |"):
                match = re.search(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value)
                if match:
                    return date_time(match[0] + "T23:59:59.999999+00:00")
    return None


def validate(texts, raw, root, repo, report, external=(), previous=None, as_of=None):
    docs = {key: Document(texts[key].replace("\r\n", "\n")) for key in ("DOC", "BASE") if key in texts}
    doc, base = docs.get("DOC"), docs.get("BASE")
    as_of = as_of or reference_date(doc)
    report.as_of = as_of
    ready = lambda name, keys=(), sections=(): dependencies_ready(report, name, texts, keys, doc, sections)
    history_ids = packages = matrix = journeys = x_journeys = template = work = None
    runs = []
    if ready("preservation", ("DOC", "BASE"), ("24.10",)):
        history_ids = check_preservation(doc, base, report)
    if ready("structure", ("DOC",)):
        check_structure(doc, base, report)
    if ready("file_links", ("DOC",)):
        check_file_links(doc, root, repo, report)
    if doc:
        packages = parse_packages(doc) if doc.section_tables("23.1") else None
        matrix = dict(matrix_rows(doc)) if all(doc.section_tables(s) for s in MATRIX_SECTIONS) else None
        journeys = parse_t(doc) if doc.section_tables("14.12.2") else None
        x_journeys = parse_x(doc) if doc.section_tables("14.11.2") else None
    if ready("matrix", ("DOC",), (*MATRIX_SECTIONS, "22.15")):
        check_matrix(doc, base, packages, report)
    if ready("packages", ("DOC",), ("23.1", "17.8", "15.9", "23.2")):
        check_packages(doc, base, packages or {}, matrix or {}, journeys or {}, report)
        if any(value is None for value in (packages, matrix, journeys)):
            report.undecided("packages", "Package, matrix or journey tables unavailable")
    if ready("gates", ("DOC",), ("23.2",)):
        check_gates(doc, base, packages or {}, report)
        if packages is None:
            report.undecided("gates", "Package table unavailable for phase checks")
    if ready("reverse_index", ("DOC",), ("22.18",)):
        if any(value is None for value in (matrix, packages, journeys, x_journeys)):
            report.undecided("reverse_index", "Matrix, package or journey tables unavailable")
        else:
            check_reverse_index(doc, packages, matrix, journeys, x_journeys, report)
    if ready("batches", ("DOC",), ("22.20",)):
        if matrix is None:
            report.undecided("batches", "Matrix unavailable")
        else:
            check_batches(doc, matrix, report)
    if ready("journeys", ("DOC",), ("14.12.2", "14.11.2", "14.11.3", "10.6.1", "10.9",
                                   "14.13", "22.19", "22.14", "15.9")):
        if any(value is None for value in (packages, matrix, journeys, x_journeys)):
            report.undecided("journeys", "Package, matrix or journey tables unavailable")
        else:
            check_journeys(doc, base, packages, matrix, journeys, x_journeys, report)
    if ready("branch_template", ("TEMPLATE",)):
        if matrix is None:
            report.undecided("branch_template", "Matrix unavailable")
        else:
            template = check_branches(texts["TEMPLATE"], matrix, report)
    if ready("branch_register", ("WORK",)):
        if template is None:
            report.undecided("branch_register", "Template unavailable")
        else:
            work = check_branches(texts["WORK"], matrix, report, template, texts.get("BASE_REGISTER"))
            if "BASE_REGISTER" not in texts:
                report.undecided("branch_register", "BASE_REGISTER unavailable")
    if ready("run_log", ("DOC", "RUNLOG"), ("22.16", "14.3", "12.1")):
        if template is None or work is None:
            report.undecided("run_log", "Template or register unavailable")
        else:
            runs = check_run_log(doc, texts["RUNLOG"], template, work, report)
    examples, version = check_json(doc, texts, list(external), packages, matrix, journeys, report)
    check_decisions(doc, raw.get("DOC"), examples, list(external), packages, matrix, journeys, as_of, report)
    if ready("invoice", ("DOC",)):
        check_invoice(doc, raw.get("INVOICE") if "INVOICE" in texts else None, report)
    if ready("statements", ("DOC",), ("0.8", "20.7", "22.17", "22.17.1", "24.11")):
        check_statements(doc, history_ids, version, examples, template, work, report)
    if previous is not None:
        if work is None or "RUNLOG" not in texts:
            report.undecided("history", "Current register or run log unavailable")
        else:
            check_history(previous, work, runs, report)
    return report


def parser():
    cli = argparse.ArgumentParser(description="Validate the Revision 4.0.2 engineering package")
    cli.add_argument("root", type=Path)
    cli.add_argument("--mode", required=True, choices=("report", "strict"))
    cli.add_argument("--report", required=True, type=Path)
    cli.add_argument("--repo", type=Path)
    cli.add_argument("--records", type=Path)
    cli.add_argument("--previous", type=Path)
    cli.add_argument("--as-of")
    args = cli.parse_args()
    if args.as_of:
        args.as_of = date_time(args.as_of)
        if args.as_of is None:
            cli.error("--as-of must be ISO8601")
    return args


def result(report, failed):
    if failed:
        return "TOOL_FAILURE", 70
    if any(error["code"] == "E-INPUT-MISSING" for error in report.errors):
        return "BLOCKED_MISSING_INPUT", 12
    if report.errors:
        return "REJECTED", 10
    if any(check["mandatory"] and check["status"] != "PASS" for check in report.checks.values()):
        return "BLOCKED_UNDECIDED", 11
    return "PASS", 0


def main():
    args = parser()
    root = args.root.resolve()
    report = Report()
    report.as_of = args.as_of
    failed = False
    try:
        texts, raw = load_inputs(root, report)
        fault = os.environ.get("VCGF_INDEPENDENT_FAULT")
        if fault == "crash":
            raise RuntimeError("VCGF_INDEPENDENT_FAULT=crash")
        if fault == "hang":
            while True:
                time.sleep(60)
        external = read_records(args.records.resolve(), root, report) if args.records is not None else []
        previous = None
        if args.previous is not None:
            previous = {}
            for key in ("WORK", "RUNLOG"):
                try:
                    previous[key] = (args.previous / PATHS[key]).read_bytes().decode("utf-8")
                except (OSError, UnicodeError):
                    pass
        validate(texts, raw, root, args.repo.resolve() if args.repo else None, report, external, previous, args.as_of)
    except Exception:
        failed = True
        traceback.print_exc()
        for name, check in report.checks.items():
            if check["mandatory"] and check["status"] == "PASS":
                report.undecided(name, "Validation interrupted by tool failure")
    verdict, code = result(report, failed)
    if args.mode == "report" and code in (10, 11, 12):
        code = 0
    codes = sorted({error["code"] for error in report.errors})
    output = {
        "$comment": "SPDX-FileCopyrightText: 2026 Eng. Hamada Sami; SPDX-License-Identifier: Apache-2.0",
        "tool": "verify_r402_independent.py", "tool_version": "4.0.2", "mode": args.mode,
        "as_of": report.as_of.astimezone(timezone.utc).isoformat() if report.as_of else None,
        "verdict": verdict, "exit_code": code, "inputs": report.inputs, "checks": report.checks,
        "error_count": len(report.errors), "error_codes": codes, "errors": report.errors,
    }
    try:
        args.report.write_bytes((json.dumps(output, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode("utf-8"))
    except OSError:
        print("REPORT_WRITE_FAILURE", len(report.errors), " ".join(codes))
        return 13
    print(verdict, len(report.errors), " ".join(codes))
    return code


if __name__ == "__main__":
    raise SystemExit(main())
