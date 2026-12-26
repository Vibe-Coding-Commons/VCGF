#!/usr/bin/env bash
# VCGF — Vibe Coding Governance Framework
# SPDX-FileCopyrightText: 2026 Eng. Hamada Sami
# SPDX-License-Identifier: Apache-2.0
# Founder & Maintainer: Eng. Hamada Sami
#
# Copies the Revision 4.0.2 package into a clean clone of the VCGF repository on a
# new branch, verifies it, and stages the files. It never commits or pushes.
# usage: apply_to_repo.sh PACKAGE_ROOT REPO_DIR [BRANCH]      (PYTHON=... overrides the interpreter)
set -euo pipefail
PKG=$(cd "$1" && pwd); REPO=$(cd "$2" && pwd); BR=${3:-docs/strategy-r4.0.2}
DIRS="docs/strategy docs/project-history/strategy-2026-12 docs/kickoff"
E=docs/project-history/strategy-2026-12/evidence-4.0.2
PY=${PYTHON:-}
for c in python3 python; do                       # on Windows python3 may be a store stub that only prints a hint
  [ -n "$PY" ] || { "$c" -c 'import jsonschema' >/dev/null 2>&1 && PY=$c; } || true
done
[ -n "$PY" ] || { echo "no Python with jsonschema found; install requirements-dev.txt or set PYTHON"; exit 5; }
export PYTHONUTF8=1 PYTHONDONTWRITEBYTECODE=1
(cd "$PKG" && sha256sum -c --quiet SHA256SUMS.txt) || { echo "package checksums failed"; exit 4; }
cd "$REPO"
git rev-parse --git-dir >/dev/null
[ -z "$(git status --porcelain)" ] || { echo "repository worktree is not clean"; exit 2; }
for d in $DIRS; do
  [ ! -e "$REPO/$d" ] || { echo "$d already exists in the repository; nothing was changed"; exit 3; }
done
git switch -c "$BR"
for d in $DIRS; do
  mkdir -p "$(dirname "$REPO/$d")"
  cp -a "$PKG/$d" "$REPO/$d"
done
# The repository rejects ZIP files (validate-repository-structure.py), so they stay in the package. Say so by name.
find $DIRS -type f -name '*.zip' | sort | while read -r z; do rm -f "$z"; echo "kept in the package only (repository rule): $z"; done
TMP=$(mktemp -d); trap 'rm -rf "$TMP"' EXIT
"$PY" "$E/independent/verify_r402_independent.py" . --mode strict --report "$TMP/independent.json" --repo .
rc=0; "$PY" "$E/tools/validate_r402.py" . --mode strict --report "$TMP/first.json" --repo . || rc=$?
case $rc in
  0) ;;
  11) echo "NOTE: the first validator could not decide every check here (it needs pandoc); the independent validator decided all of them" ;;
  *) echo "first validator failed with exit $rc"; exit 6 ;;
esac
git add $DIRS
bad=0; n=0
while read -r sum path; do
  path=${path#\*}; path=${path#./}
  case $path in *.zip) continue ;; docs/*) ;; *) continue ;; esac
  n=$((n + 1))
  got=$(git cat-file blob ":$path" 2>/dev/null | sha256sum | cut -d' ' -f1)
  [ "$got" = "$sum" ] || { echo "staged bytes differ from the package: $path"; bad=1; }
done < "$PKG/SHA256SUMS.txt"
[ $bad = 0 ] || exit 7
echo "staged $(git diff --cached --name-only | wc -l) files on branch $BR; $n verified byte for byte"
echo "next: regenerate FILE-MANIFEST.md and REPOSITORY-TREE.md, record the compatibility decision (docs/kickoff/README.ar.md), review, commit"
echo "nothing was committed or pushed"
