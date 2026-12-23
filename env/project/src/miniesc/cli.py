"""Command line entry point.

    python -m miniesc.cli run    fixtures/local_bag.mini
    python -m miniesc.cli escape fixtures/local_bag.mini
    python -m miniesc.cli stats  fixtures/*.mini
"""
import json
import sys

from .interp import Interp, run_source
from .parser import parse
from .escape import analyze


def _load(path):
    with open(path, "r", encoding="utf-8") as handle:
        return handle.read()


def cmd_run(path):
    interp, result = run_source(_load(path))
    for line in interp.printed:
        print(line)
    print(f"result={result}")
    print(json.dumps({
        "heap_allocs": interp.stats.heap_allocs,
        "stack_allocs": interp.stats.stack_allocs,
        "calls": interp.stats.calls,
    }, sort_keys=True))


def cmd_escape(path):
    program = parse(_load(path))
    decisions = analyze(program)
    for site in sorted(decisions):
        print(f"site #{site}: {decisions[site]}")


def cmd_stats(paths):
    rows = []
    for path in paths:
        try:
            interp, _ = run_source(_load(path))
        except Exception as exc:  # noqa: BLE001 - CLI summary wants the reason
            rows.append({"fixture": path, "error": f"{type(exc).__name__}: {exc}"})
            continue
        rows.append({
            "fixture": path,
            "heap_allocs": interp.stats.heap_allocs,
            "stack_allocs": interp.stats.stack_allocs,
            "calls": interp.stats.calls,
        })
    print(json.dumps(rows, indent=2, sort_keys=True))


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv:
        print(__doc__)
        return 2
    command, rest = argv[0], argv[1:]
    if command == "run":
        for path in rest:
            cmd_run(path)
    elif command == "escape":
        for path in rest:
            cmd_escape(path)
    elif command == "stats":
        cmd_stats(rest)
    else:
        print(f"unknown command {command!r}")
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
