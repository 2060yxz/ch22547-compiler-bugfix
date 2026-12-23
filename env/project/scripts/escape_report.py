"""Escape-report tool: decisions + allocation stats per fixture.

    PYTHONPATH=src python scripts/escape_report.py fixtures/*.mini

Prints one JSON row per fixture so numbers can be diffed between the shipped
tree and a candidate fix.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from miniesc.escape import analyze  # noqa: E402
from miniesc.interp import Interp  # noqa: E402
from miniesc.parser import parse  # noqa: E402


def report(path: Path):
    program = parse(path.read_text(encoding="utf-8"))
    decisions = analyze(program)
    interp = Interp(program, decisions)
    try:
        interp.run()
    except Exception as exc:  # report the failure instead of crashing the sweep
        return {"fixture": path.name, "error": f"{type(exc).__name__}: {exc}"}
    return {
        "fixture": path.name,
        "heap_allocs": interp.stats.heap_allocs,
        "stack_allocs": interp.stats.stack_allocs,
        "heap_sites": sorted(site for site, kind in decisions.items() if kind == "heap"),
        "stack_sites": sorted(site for site, kind in decisions.items() if kind == "stack"),
    }


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    rows = [report(Path(p)) for p in argv]
    print(json.dumps(rows, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
