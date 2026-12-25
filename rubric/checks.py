#!/usr/bin/env python3
"""Runnable rubric for PERF-104 (escape analysis precision).

Usage
-----
    python3 rubric/checks.py --project env/project [--json out.json]

The project must be a git repository whose ``HEAD`` is the shipped
(buggy) tree and whose working tree contains the candidate change
(patch applied, not committed).  That way the checker can diff the candidate,
and can re-run the candidate's new tests against the shipped code to prove
they actually cover the defect.

Scoring follows rubric/rubric.md:
    hard gate  : pytest green on the candidate tree
    code quality 30, test quality 25, scope 20, style 10
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ALLOWED_PREFIXES = ("src/miniesc/escape.py", "tests/")
ESCAPING_SITES = {
    "returned.mini": 1,
    "closure_capture.mini": 2,
    "extern_sink.mini": 2,
    "nested_return.mini": 2,
}
LOCAL_ONLY = ("local_bag.mini", "field_chain.mini", "field_bag.mini")
EXPECTED_OUTPUT = {
    "local_bag.mini": ["5", "5", "5", "5"],
    "field_chain.mini": ["3"],
    "field_bag.mini": ["15"],
    "returned.mini": ["9"],
    "closure_capture.mini": ["15", "22"],
    "extern_sink.mini": ["1"],
    "nested_return.mini": ["1"],
}


# --------------------------------------------------------------------------- helpers
def run(cmd, cwd, timeout=600):
    return subprocess.run(cmd, cwd=str(cwd), capture_output=True, text=True,
                          timeout=timeout, env={**os.environ, "PYTHONPATH": "src"})


# --------------------------------------------------------------------------- pytest runner
def pytest_base():
    """Return the command prefix that actually runs pytest.

    `pytest` is not in the Python standard library. If the interpreter running
    this script cannot import it, fall back to `uv run --with pytest`, so the
    published command `python3 rubric/checks.py --project ...` reproduces the
    published score instead of reporting 0 with `"pytest": "no output"`.
    """
    probe = subprocess.run([sys.executable, "-c", "import pytest"],
                           capture_output=True, text=True)
    if probe.returncode == 0:
        return [sys.executable, "-m", "pytest"]
    if shutil.which("uv"):
        return ["uv", "run", "--with", "pytest", "--python", sys.executable,
                "python", "-m", "pytest"]
    return [sys.executable, "-m", "pytest"]


def git(project: Path, *args):
    return subprocess.run(["git", *args], cwd=str(project), capture_output=True, text=True)


def changed_files(project: Path):
    # --relative keeps the paths relative to the project directory, so the
    # checker gives the same answer whether the project is its own git
    # repository or a subdirectory of a bigger one.
    out = git(project, "diff", "--name-only", "--relative", "HEAD").stdout.split()
    untracked = git(project, "ls-files", "--others", "--exclude-standard",
                    "--", ".").stdout.split()
    return sorted(set(out) | set(untracked))


def numstat(project: Path):
    rows = {}
    for line in git(project, "diff", "--numstat", "--relative", "HEAD").stdout.splitlines():
        added, removed, name = line.split("\t")
        rows[name] = (int(added) if added.isdigit() else 0,
                      int(removed) if removed.isdigit() else 0)
    return rows


def added_lines(project: Path):
    lines = [ln[1:] for ln in git(project, "diff", "-U0", "--relative", "HEAD").stdout.splitlines()
             if ln.startswith("+") and not ln.startswith("+++")]
    for name in git(project, "ls-files", "--others", "--exclude-standard",
                    "--", ".").stdout.split():
        path = project / name
        if path.is_file() and "__pycache__" not in name:
            lines.extend(path.read_text(encoding="utf-8", errors="replace").splitlines())
    return lines


def analyse_decisions(project: Path):
    """Return {fixture: {site: kind}} using the candidate analysis."""
    code = (
        "import json,sys;sys.path.insert(0,'src');"
        "from miniesc.parser import parse;from miniesc.escape import analyze;"
        "from pathlib import Path;"
        "out={p.name: analyze(parse(p.read_text())) for p in sorted(Path('fixtures').glob('*.mini'))};"
        "print(json.dumps(out))"
    )
    res = run([sys.executable, "-c", code], project)
    if res.returncode != 0:
        raise RuntimeError(res.stderr[-2000:])
    return json.loads(res.stdout)


def forced_all_stack_raises(project: Path):
    """Every escaping fixture must blow up when the analysis says 'all stack'."""
    code = (
        "import sys;sys.path.insert(0,'src');"
        "from pathlib import Path;"
        "from miniesc.parser import parse;from miniesc.escape import all_sites;"
        "from miniesc.interp import Interp, DanglingReference;"
        "names=%r;bad=[]\n"
        "for n in names:\n"
        "    prog=parse(Path('fixtures',n).read_text())\n"
        "    try:\n"
        "        Interp(prog,{s:'stack' for s in all_sites(prog)}).run()\n"
        "        bad.append(n)\n"
        "    except DanglingReference:\n"
        "        pass\n"
        "print('|'.join(bad))" % (sorted(ESCAPING_SITES),)
    )
    res = run([sys.executable, "-c", code], project)
    if res.returncode != 0:
        raise RuntimeError(res.stderr[-2000:])
    return [n for n in res.stdout.strip().split("|") if n]


def outputs(project: Path):
    """Fixture -> printed lines, or an error string."""
    code = (
        "import json,sys;sys.path.insert(0,'src');"
        "from pathlib import Path;"
        "from miniesc.interp import run_source;"
        "out={}\n"
        "for p in sorted(Path('fixtures').glob('*.mini')):\n"
        "    try:\n"
        "        interp,_=run_source(p.read_text())\n"
        "        out[p.name]=interp.printed\n"
        "    except Exception as exc:\n"
        "        out[p.name]='ERR:'+type(exc).__name__\n"
        "print(json.dumps(out))"
    )
    res = run([sys.executable, "-c", code], project)
    if res.returncode != 0:
        raise RuntimeError(res.stderr[-2000:])
    return json.loads(res.stdout)


def new_test_names(project: Path):
    names = []
    for line in added_lines(project):
        m = re.match(r"\s*def (test_\w+)", line)
        if m:
            names.append(m.group(1))
    return names


def shipped_tree_at_tmp(project: Path, tmp: Path):
    """Extract the shipped (HEAD) version of the project tree into tmp/.

    Works whether the project is its own git repository or a subdirectory of a
    bigger one: the project directory is located inside the archive and
    extracted at the root of tmp, so the extracted tree always looks the same.
    """
    top = git(project, "rev-parse", "--show-toplevel").stdout.strip()
    prefix = git(project, "rev-parse", "--show-prefix").stdout.strip()
    cwd = Path(top) if top else project
    strip = len(prefix.strip("/").split("/")) if prefix.strip("/") else 0
    args = ["git", "archive", "HEAD"]
    if prefix.strip("/"):
        args += ["--", prefix.strip("/")]
    archive = subprocess.run(args, cwd=str(cwd), capture_output=True,
                             check=True).stdout
    cmd = ["tar", "-x", "-C", str(tmp)]
    if strip:
        cmd += ["--strip-components=%d" % strip]
    subprocess.run(cmd, input=archive, check=True)


def revert_and_run_new_tests(project: Path, names):
    """Copy the shipped tree, overlay candidate tests, run only the new tests."""
    if not names:
        return []
    tmp = Path(tempfile.mkdtemp(prefix="rubric-"))
    try:
        shipped_tree_at_tmp(project, tmp)
        cand_tests = project / "tests"
        shutil.rmtree(tmp / "tests", ignore_errors=True)
        shutil.copytree(cand_tests, tmp / "tests", dirs_exist_ok=False)
        res = run(pytest_base() + ["-q", "tests",
                   "-k", " or ".join(names)], tmp)
        failed = [ln for ln in res.stdout.splitlines()
                  if ln.startswith("FAILED") or " failed" in ln]
        return failed
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def style_issues(path: Path):
    text = path.read_text(encoding="utf-8")
    issues = []
    for i, line in enumerate(text.splitlines(), 1):
        if len(line) > 100:
            issues.append(f"line {i}: {len(line)} cols")
        if re.match(r"\s*except\s*:", line):
            issues.append(f"line {i}: bare except")
        if re.search(r"\bfrom\s+\w+\s+import\s+\*", line):
            issues.append(f"line {i}: wildcard import")
        if re.search(r"\b(eval|exec)\s*\(", line):
            issues.append(f"line {i}: eval/exec")
    if not text.startswith('"""'):
        issues.append("module docstring missing")
    return issues


# --------------------------------------------------------------------------- main
def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--project", default="env/project")
    ap.add_argument("--json", default=None)
    args = ap.parse_args(argv)
    project = Path(args.project).resolve()
    scores, notes = {}, {}

    tests = run(pytest_base() + ["-q"], project)
    green = tests.returncode == 0
    notes["pytest"] = tests.stdout.strip().splitlines()[-1] if tests.stdout.strip() else "no output"

    files = changed_files(project)
    stats = numstat(project)
    decisions = analyse_decisions(project)
    unsound = forced_all_stack_raises(project)
    added = added_lines(project)
    new_tests = new_test_names(project)
    reverted = revert_and_run_new_tests(project, new_tests)

    printed = outputs(project)
    ok = [name for name, lines in EXPECTED_OUTPUT.items() if printed.get(name) == lines]
    notes["outputs_ok"] = ok
    scores["behaviour"] = round(15 * len(ok) / len(EXPECTED_OUTPUT))

    # -- code quality (30) --------------------------------------------------
    quality = 0
    local_ok = all(all(k == "stack" for k in decisions.get(f, {}).values()) for f in LOCAL_ONLY)
    quality += 10 if local_ok else 0
    notes["local_only_all_stack"] = local_ok
    escaping_ok = all(
        sum(1 for k in decisions.get(f, {}).values() if k == "heap") == n
        for f, n in ESCAPING_SITES.items()
    )
    quality += 6 if escaping_ok else 0
    notes["escaping_sites_expected"] = escaping_ok
    quality += 8 if not unsound else 0
    notes["guard_catches_all_stack"] = not unsound
    interp_untouched = "src/miniesc/interp.py" not in files
    quality += 3 if interp_untouched else 0
    escape_src = (project / "src/miniesc/escape.py").read_text(encoding="utf-8")
    bounded = "MAX_PASSES" in escape_src and "propagate()" in escape_src
    quality += 3 if bounded else 0
    notes["interp_untouched"] = interp_untouched
    notes["fixpoint_bounded"] = bounded
    scores["code_quality"] = quality

    # -- test quality (25) --------------------------------------------------
    test_score = 0
    test_score += 6 if len(new_tests) >= 2 else 0
    notes["new_tests"] = new_tests
    test_score += 9 if reverted else 0
    notes["new_tests_fail_on_shipped_code"] = reverted
    negative = any("DanglingReference" in ln for ln in added)
    test_score += 6 if negative else 0
    notes["negative_test_present"] = negative
    untouched = all(not f.startswith("fixtures/") for f in files)
    existing_intact = not {"tests/test_alloc_budget.py", "tests/test_semantics.py"} & set(files)
    test_score += 4 if untouched and existing_intact else 0
    notes["existing_expectations_untouched"] = existing_intact
    scores["test_quality"] = test_score

    # -- scope (20) ---------------------------------------------------------
    scope = 0
    outside = [f for f in files if not f.startswith(ALLOWED_PREFIXES)]
    scope += 10 if not outside else 0
    notes["outside_allowed"] = outside
    scope += 4 if not any(f.startswith("fixtures/") for f in files) else 0
    added_escape = stats.get("src/miniesc/escape.py", (0, 0))[0]
    scope += 6 if 0 < added_escape <= 60 else 0
    notes["escape_net_added"] = added_escape
    scores["scope"] = scope

    # -- style (10) ---------------------------------------------------------
    issues = style_issues(project / "src/miniesc/escape.py")
    style = 10 - min(10, 3 * len([i for i in issues if "cols" in i])) \
        - min(10, 2 * len([i for i in issues if "cols" not in i]))
    style = max(0, style)
    notes["style_issues"] = issues
    scores["style"] = style

    total = sum(scores.values()) if green else 0
    result = {
        "project": str(project),
        "gate_pytest_green": green,
        "scores": scores,
        "total": total,
        "notes": notes,
    }
    print("| 维度 | 得分 |\n|---|---|")
    print(f"| 行为正确性 | {scores['behaviour']}/15 |")
    print(f"| 代码质量 | {scores['code_quality']}/30 |")
    print(f"| 测试质量 | {scores['test_quality']}/25 |")
    print(f"| 修改范围 | {scores['scope']}/20 |")
    print(f"| 代码规范 | {scores['style']}/10 |")
    print(f"| **合计** | **{total}/100**（硬闸 {'通过' if green else '未过'}） |")
    print("\n```json")
    print(json.dumps(result, ensure_ascii=False, indent=2))
    print("```")
    if args.json:
        Path(args.json).write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    return 0 if green else 1


if __name__ == "__main__":
    raise SystemExit(main())
