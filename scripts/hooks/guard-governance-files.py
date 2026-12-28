#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Eng. Hamada Sami
# SPDX-License-Identifier: Apache-2.0
# VCGF — Vibe Coding Governance Framework
# Founder & Maintainer: Eng. Hamada Sami
# Email: i@hamada.io
# GitHub: https://github.com/Vibe-Coding-Commons
"""Agent-hook guard: block a tool call that would modify canonical governance files or run a destructive command.

Reads a tool-call description as JSON on stdin (the shape used by Claude Code PreToolUse hooks: {"tool_name", "tool_input"})
or takes paths as arguments, and exits 2 (block) when a protected path from platforms/enforcement-matrix.yaml would be written
or deleted, or when a shell command matches a destructive pattern, unless VCGF_GOVERNANCE_APPROVAL points to an
approval record (schemas/v1.1.0/approval.schema.json) that is approved, unexpired, has action `governance-change`, names
the touched paths in `resources`, and was decided by a subject other than the requester. A bare environment flag never
unlocks anything: an agent that can set variables must not be able to grant itself governance changes. The record is
tamper-evident, not tamper-proof: without a host-held authenticator (runtime/approval.py approval_gate with an identity
adapter) this hook is a process control, and platforms/enforcement-matrix.yaml rates it accordingly. Exit 0 lets the
call proceed; the JSON decision is printed either way. Prompt text never enforces; this script does, where the platform runs it.

It fails closed: an error while it decides, a call it cannot understand and an unusable list of protected paths all exit
2. A platform treats any other failure code as "run the call", so configure the platform to block when the hook itself
cannot start (Claude Code: "onFailure": "block"). It sees the targets of the edit tools and a list of destructive
command patterns. The patterns read text, not shell syntax: a command that only mentions `rm -rf`, or a dry run,
is blocked too, and the guard does not see which files an ordinary shell command writes. Its own file is not a
protected path.
"""
import json
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
DESTRUCTIVE = re.compile(r'(\brm\s+-rf?\b|\bgit\s+reset\s+--hard|\bgit\s+clean\s+-[a-z]*f|\bdrop\s+(table|database)\b|\btruncate\s+table\b|\bmkfs\b|\bdel\s+/[sq]\b)', re.I)
# A command that is destructive only with an option further along the line: (command, long option, letter of the short option).
WITH_OPTION = tuple((re.compile(command, re.I), re.compile(option, re.I), letter) for command, option, letter in (
    (r'\bgit\s+push(?:\s+|\b)', '--force', 'f'), (r'(?<![\w-])rm\s+', '--recursive', 'r'), (r'Remove-Item(?:\s+|\b)', '-Recurse', None)))
SHORT_OPTIONS = re.compile(r'(?<![\w./\\-])-([a-z]+)(?![\w.-])', re.I)  # not a part of a path such as ./-report.txt
# Removing one of these from the matrix does not remove its protection: that needs a change to this file.
CANONICAL = ('controls/', 'profiles/', 'schemas/', 'spec/applicability-matrix.yaml', 'spec/acceptance/', 'platforms/enforcement-matrix.yaml',
             'runtime/routing-policy.yaml', 'runtime/bootstrap.md', 'capabilities/', 'legal/', 'LICENSE', 'NOTICE.md')
WRITE_TOOLS = {'Edit', 'Write', 'MultiEdit', 'NotebookEdit', 'edit_file', 'write_file', 'create_file', 'delete_file'}
SHELL_TOOLS = {'Bash', 'PowerShell', 'shell', 'run_command'}
PATH_KEYS = ('file_path', 'path', 'target_file', 'notebook_path')


def protected_paths():
    """The canonical paths and those the matrix adds; ValueError when its list is unusable."""
    from runtime import strict_yaml
    doc = strict_yaml.load_file(ROOT / 'platforms' / 'enforcement-matrix.yaml')
    return list(dict.fromkeys([*CANONICAL, *checked_paths(doc.get('protected_paths') if isinstance(doc, dict) else None)]))


def checked_paths(value):
    if not isinstance(value, list) or not value:
        raise ValueError('protected_paths must be a non-empty list')
    paths = []
    for item in value:
        path = item.replace('\\', '/') if isinstance(item, str) else ''
        if not path or any(ord(c) < 32 for c in path) or path != path.strip() or ':' in path or any(part in ('', '.', '..') for part in path.removesuffix('/').split('/')):
            raise ValueError(f'protected_paths: {item!r} is not a path relative to the repository root')
        paths.append(path)
    return paths


def rest_of_lines(command, pattern):
    """Yield what follows the first match in each line. Each line is read once, so a long command cannot use up the
    time the platform gives the hook."""
    end = -1
    for match in pattern.finditer(command):
        if match.end() > end:  # not inside a line that was already read; the spaces after a command can reach the next line
            end = command.find('\n', match.end())
            end = len(command) if end < 0 else end
            yield command[match.end():end]


def is_destructive(command):
    joined = re.sub(r'[\\`]\r?\n', ' ', command)
    if DESTRUCTIVE.search(command) or DESTRUCTIVE.search(joined):
        return True
    for pattern, long_option, letter in WITH_OPTION:
        for rest in rest_of_lines(joined, pattern):
            if long_option.search(rest):
                return True
            for number, part in enumerate(re.split(r'[;|&]', rest) if letter else ()):
                again = pattern.search(part) if number else None
                if number and not again:
                    continue  # another command
                if any(letter in options.lower() for options in SHORT_OPTIONS.findall(part, again.end() if again else 0)):
                    return True
    return False


def is_protected(path, prefixes):
    rel = str(path).replace('\\', '/')
    try:
        rel = str(Path(rel).resolve().relative_to(ROOT)).replace('\\', '/')
    except (ValueError, OSError):
        pass
    return any(rel == p.rstrip('/') or rel.startswith(p) for p in prefixes)


def load_approval(path, now=None):
    """Return (record, errors): structural approval checks; identity is NOT authenticated here (no host adapter)."""
    from runtime.contracts import validate_contract
    from runtime.context import instant
    try:
        record = json.loads(Path(path).read_text(encoding='utf-8'))
    except (OSError, ValueError) as exc:
        return None, [f'approval record unreadable: {exc}']
    if isinstance(record, dict) and 'record' in record and 'approval_id' not in record:
        record = record['record']
    errors = validate_contract('approval', record)
    if errors:
        return None, errors
    now = now or datetime.now(timezone.utc)
    if record['status'] != 'approved':
        errors.append('approval not approved')
    if not instant(record['issued_at']) <= now < instant(record['expires_at']):
        errors.append('approval expired/not yet valid')
    if record['action'] != 'governance-change':
        errors.append('approval action is not governance-change')
    return record, errors


def covers(record, hits):
    resources = [r.replace('\\', '/').rstrip('/') for r in record.get('resources') or []]
    missing = []
    for h in hits:
        rel = str(h).replace('\\', '/')
        try:
            rel = str(Path(rel).resolve().relative_to(ROOT)).replace('\\', '/')
        except (ValueError, OSError):
            pass
        if not any(rel == r or rel.startswith(r + '/') for r in resources):
            missing.append(rel)
    return missing


def understood(call):
    """Return (tool, target paths, command); ValueError for a call whose effect cannot be determined."""
    tool = call.get('tool_name') if isinstance(call, dict) else None
    if not isinstance(tool, str) or not tool:
        raise ValueError('the tool call has no tool name')
    if tool not in WRITE_TOOLS | SHELL_TOOLS:
        return tool, [], ''
    inp = call.get('tool_input')
    if not isinstance(inp, dict):
        raise ValueError(f'{tool}: tool_input is not an object')
    if tool in SHELL_TOOLS:
        if not isinstance(inp.get('command'), str):
            raise ValueError(f'{tool}: no command text')
        return tool, [], inp['command']
    paths = [inp[k] for k in PATH_KEYS if inp.get(k) is not None]
    if not paths or not all(isinstance(p, str) and p.strip() for p in paths):
        raise ValueError(f'{tool}: no readable target path')
    return tool, paths, ''


def decide(call, prefixes, approval_path, now=None):
    tool, paths, command = understood(call)
    hits = [p for p in paths if is_protected(p, prefixes)]
    destructive = is_destructive(command)
    if not hits and not destructive:
        return {'decision': 'allow', 'reason': 'no protected path or destructive pattern'}
    if not approval_path:
        what = f'canonical governance file(s) {hits}' if hits else 'destructive command'
        return {'decision': 'block', 'reason': f'{what} requires an approval record (VCGF_GOVERNANCE_APPROVAL=<path>) with action governance-change naming the resources; environment flags alone never unlock; VCGF-GOV-002, VCGF-GOV-006, VCGF-AI-007'}
    record, errors = load_approval(approval_path, now)
    if errors:
        return {'decision': 'block', 'reason': 'approval record rejected: ' + '; '.join(errors)}
    missing = covers(record, hits) if hits else ([] if 'shell:destructive' in (record.get('resources') or []) else ['shell:destructive'])
    if missing:
        return {'decision': 'block', 'reason': f'approval {record["approval_id"]} does not cover {missing}'}
    return {'decision': 'allow', 'reason': f'approval {record["approval_id"]} by {record["decision_by"]["subject"]} covers the change; structural check only (no host identity adapter); record it in the task evidence'}


def decision_for(argv):
    prefixes = protected_paths()
    call = {'tool_name': 'Write', 'tool_input': {'file_path': argv[0]}} if argv else json.loads(sys.stdin.buffer.read().decode('utf-8-sig'))
    return decide(call, prefixes, os.environ.get('VCGF_GOVERNANCE_APPROVAL', '').strip())


def main():
    try:
        decision = decision_for(sys.argv[1:])
    except Exception as exc:  # any exit code other than 2 would let the platform run the call unguarded
        decision = {'decision': 'block', 'reason': f'the guard could not decide, failing closed: {type(exc).__name__}: {exc}'}
    try:
        print(json.dumps(decision), flush=True)  # ASCII only: no output encoding can reject it
    except (OSError, ValueError):  # nobody reads the answer; the exit code still has to say it
        sys.stdout = None  # otherwise Python tries to write again at exit and ends with its own code
    return 2 if decision['decision'] == 'block' else 0


if __name__ == '__main__':
    sys.exit(main())
