#!/usr/bin/env bash
# Reproduce the PERF-104 verification end to end:
#   shipped tree -> reference patch -> allocation stats -> rubric.
set -uo pipefail
ROOT=$(cd "$(dirname "$0")/.." && pwd)
PY=${PY:-python3}
WORK=$(mktemp -d)
trap 'rm -rf "$WORK"' EXIT

run_pytest() { ( cd "$1" && uv run --with pytest "$PY" -m pytest -q ); }

echo "== environment =="
echo "python: $("$PY" -V 2>&1)"
echo "git:    $(git --version)"
echo "uv:     $(uv --version 2>/dev/null || echo 'n/a')"
echo "uname:  $(uname -sr)"

cp -r "$ROOT/env/project" "$WORK/proj"
rm -rf "$WORK/proj/.pytest_cache"
cd "$WORK/proj"
git init -q .
git add -A
git -c user.email=verify@local -c user.name=verify commit -qm shipped

echo
echo "== 1. shipped tree: pytest (regression visible, 3 failures expected) =="
run_pytest "$WORK/proj"

echo
echo "== 2. shipped tree: allocation stats (GC pressure) =="
PYTHONPATH=src "$PY" -m miniesc.cli stats fixtures/*.mini

echo
echo "== 3. apply solution/perf-104.patch =="
git apply "$ROOT/solution/perf-104.patch"
git --no-pager diff --stat

echo
echo "== 4. fixed tree: pytest (all green expected) =="
run_pytest "$WORK/proj"

echo
echo "== 5. fixed tree: allocation stats =="
PYTHONPATH=src "$PY" -m miniesc.cli stats fixtures/*.mini

echo
echo "== 6. fixed tree: dangling-reference guard (ESCAPING fixtures forced to stack) =="
PYTHONPATH=src "$PY" - <<'PYEOF'
import sys
from pathlib import Path
sys.path.insert(0, "src")
from miniesc.escape import all_sites
from miniesc.interp import DanglingReference, Interp
from miniesc.parser import parse

for name in ("returned.mini", "nested_return.mini", "closure_capture.mini", "extern_sink.mini"):
    program = parse(Path("fixtures", name).read_text())
    try:
        Interp(program, {site: "stack" for site in all_sites(program)}).run()
        print(f"{name}: NOT CAUGHT")
    except DanglingReference as exc:
        print(f"{name}: DanglingReference({exc})")
PYEOF

echo
echo "== 7. rubric/checks.py on the fixed tree =="
uv run --with pytest "$PY" "$ROOT/rubric/checks.py" --project "$WORK/proj"
