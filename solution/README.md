# Reference solution — PERF-104 (escape analysis precision)

Patch: **`solution/perf-104.patch`** — one source file plus two tests.

```
 src/miniesc/escape.py                     | 40 ++++++++++++++++----
 tests/test_guard_negative.py              | 25 +++++++++++++  (new)
 tests/test_regression_precision.py        | 30 +++++++++++++++  (new)
```

## Root cause

The analysis had no notion of *containment*. `contain(container, values)` did
one thing:

```python
self.escape(values)
```

Every object stored into any container was declared escaping, whatever the
container was. An object's fate was decided by whether some field or element
assignment wrote it somewhere, not by whether it could still be reached after
the frame returned — so frame-local helper records were heap allocated one by
one. That is the GC pressure in the ticket.

A second, related gap: `sites_of()` could not follow a *projected* container
(`bag.rows[i] = rec`). The container expression `bag.rows` resolved to the
empty set, which the analysis reads as "unknown container", so every store
through a field stayed conservative too.

## Fix

1. `contain()` records an edge instead of a verdict:

   ```python
   self.into[container] |= values
   if container in self.escaped:
       self.escape(values)
   ```

   A value is heap only when its container is heap, or when the container is
   unknown (a parameter, a call result, an opaque external call).

2. `propagate()` runs one round of edge propagation per fixpoint pass, so
   `box -> rec` inherits `box`'s escape once `box` is returned.

3. `sites_of()` projects `Field`/`Index` containers through `into`, which makes
   `bag.rows[i] = rec` resolve to the array stored in `bag` instead of
   "unknown".

## Why it stays sound

The three ways an object can outlive its frame are unchanged and still
conservative:

| route | code path |
|---|---|
| returned | `Return` → `escape(sites_of(value))` |
| captured by an escaping closure | closure site escaped → `free_vars` → `escape` |
| handed to an unknown callee / parameter | `contain(UNKNOWN, values)` → `escape` |

The runtime enforces the same invariant dynamically: `Interp._dangling_check`
raises `DanglingReference` when a stack object is still reachable from an
external root at frame exit, so an over-aggressive analysis fails loudly
instead of corrupting memory. `tests/test_guard_negative.py` pins that down.

## Verified result

| fixture | heap_allocs before → after | stack_allocs |
|---|---|---|
| local_bag.mini | 20 → **0** | 4 → 24 |
| field_chain.mini | 2 → **0** | 1 → 3 |
| field_bag.mini | 7 → **0** | 1 → 8 |
| returned.mini | 1 → 1 | 0 |
| closure_capture.mini | 2 → 2 | 0 |
| extern_sink.mini | 2 → 2 | 0 |
| nested_return.mini | 2 → 2 | 0 |

`pytest`: 3 failed / 13 passed before → **21 passed** after.
Rubric on this patch: **100/100**. Raw output in `docs/verification-log.md`.

## Apply

```bash
cd env/project && git apply ../../solution/perf-104.patch   # patch paths are relative to env/project
PYTHONPATH=src python -m pytest -q
```
