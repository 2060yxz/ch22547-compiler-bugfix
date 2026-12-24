# ch22547 — mini compiler/interpreter Bug-Fixing task (PERF-104)

A self-contained *code bug fixing* task package for the **compiler / interpreter**
domain: a miniature compiler with an allocation-site escape analysis whose
precision regressed, producing avoidable heap traffic and GC pressure.

Everything is pure standard-library Python 3.11+, so the task is reproducible
without a network, a database or a GPU.

## Layout (Harbor five-piece)

| piece | path | content |
|---|---|---|
| task | `task/instruction.md`, `task/task.yaml` | what the solver is asked to do, blocking criteria, metadata |
| env | `env/project/` | the shipped (buggy) project: lexer, parser, escape analysis, runtime, fixtures, tests, Dockerfile |
| solution | `solution/perf-104.patch`, `solution/README.md` | reference fix + two tests, root-cause write-up |
| rubric | `rubric/rubric.md`, `rubric/checks.py` | five scoring dimensions, all runnable |
| trial | `trial/` | a strong-model attempt with its raw output and score |

## The bug in one paragraph

`escape.py` decided that *any* object stored into a container had to be heap
allocated, instead of tracking whether the container itself escapes. A second
gap: `bag.rows[i] = rec` could not resolve the container expression `bag.rows`
at all. Result: frame-local records were heap allocated one by one (20
allocations in `local_bag.mini`, 2 in `field_chain.mini`, 7 in `field_bag.mini`)
while a precise analysis needs 0. The runtime's dangling-reference guard keeps
the fix honest: promoting a genuinely escaping object raises `DanglingReference`
instead of silently corrupting memory.

## Which commands reproduce the published numbers

| what you want | command | expected |
|---|---|---|
| the three expected failures on the shipped tree | `cd env/project && PYTHONPATH=src uv run --with pytest python -m pytest -q` | `3 failed, 13 passed` |
| allocation report | `cd env/project && PYTHONPATH=src python -m miniesc.cli stats fixtures/*.mini` | local_bag heap 20, field_chain 2, field_bag 7 |
| reference fix -> all green + rubric score, in one shot | `bash scripts/verify.sh` | `3 failed, 13 passed` then `21 passed` then rubric `total: 100` |

`scripts/verify.sh` is the reproduction of record: it copies `env/project` to a
temp directory, `git init`s it, applies `solution/perf-104.patch` there and
prints the pytest results and the rubric score. Everything it prints is
reproduced verbatim in `docs/verification-log.md`.

Two environment requirements, both satisfied by `uv`:
* `pytest` is not in the Python standard library — use
  `uv run --with pytest python -m pytest -q` (or `pip install pytest`).
* `rubric/checks.py` reads the graded tree with `git diff HEAD` and
  `git ls-files --others`, so the tree it is pointed at must be a git checkout
  whose HEAD is the shipped tree. Point it at a plain unzip and it reports
  73/100 instead of 100/100, for the same tree and the same patch.

## Run it

```bash
# tests (3 expected failures on the shipped tree: that is the task)
cd env/project && PYTHONPATH=src uv run --with pytest python -m pytest -q

# allocation report
cd env/project && PYTHONPATH=src python -m miniesc.cli stats fixtures/*.mini

# apply the reference fix and check everything (shipped tree -> patch -> tests -> rubric)
bash scripts/verify.sh
```

`scripts/verify.sh` is the one-command reproduction: it copies the tree to a
temp directory, `git init`s it, applies the reference patch there and prints the
pytest results and the rubric score (3 failed / 13 passed -> 21 passed ->
100/100).

`pytest` is not part of the Python standard library. If `python -m pytest`
fails with "No module named pytest", run the tests through
`uv run --with pytest python -m pytest -q` (as above) — `uv` is the only
requirement, no network access needed beyond the first package download.
The same applies to `rubric/checks.py`: run it as
`uv run --with pytest python rubric/checks.py --project env/project`, otherwise
it reports 0/100 with `"pytest": "no output"` because it could not run the
suite at all.

Docker (provided, **not executed in this environment** — the build machine has no
docker daemon; everything above was run with the local Python 3.13.5):

```bash
cd env/project && docker compose run --rm test
```

## Verified numbers

| fixture | heap_allocs shipped | after fix | stack_allocs |
|---|---|---|---|
| local_bag.mini | 20 | **0** | 4 → 24 |
| field_chain.mini | 2 | **0** | 1 → 3 |
| field_bag.mini | 7 | **0** | 1 → 8 |
| returned.mini | 1 | 1 | 0 |
| closure_capture.mini | 2 | 2 | 0 |
| extern_sink.mini | 2 | 2 | 0 |
| nested_return.mini | 2 | 2 | 0 |

`pytest`: 3 failed / 13 passed → 21 passed. Rubric on the reference fix:
**100/100**. Raw output: `docs/verification-log.md`.

## Sources and licensing

All code, fixtures and text were written for this package; there is no
third-party code, no real production data, no credentials and no personal data.
Released under the MIT licence for use in AI training and evaluation, including
rewriting and derived tasks. See `docs/sources-and-license.md`.

Author: github.com/2060yxz
