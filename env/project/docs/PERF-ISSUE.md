# PERF-104: small objects are still heap allocated after the last change

**Reporter:** runtime team
**Component:** `src/miniesc/escape.py` (escape analysis)
**Severity:** performance (no wrong results observed)

## Symptom

Profiling the fixture programs shows the GC tracing far more objects than the
programs should create. `python -m miniesc.cli stats fixtures/*.mini` on the
current tree:

```
local_bag.mini    heap_allocs=20   stack_allocs=4
field_chain.mini  heap_allocs=2    stack_allocs=1
field_bag.mini    heap_allocs=7    stack_allocs=1
```

`local_bag.mini` builds five-element arrays of two-field records inside a
frame and only prints a length: nothing in it can be observed after
`build()` returns, so the whole program should run with zero heap allocations.
The same holds for `field_chain.mini` and `field_bag.mini`.

## What we know

* Correctness is fine: no fixture changes output and the runtime's
  dangling-reference guard never fires, so the analysis is sound today.
* The regression appeared with the aggregate-holding RFC: after it, any object
  that is *stored into* a container is treated as escaping, even when the
  container itself is frame-local.
* `heap_allocs` in `Stats` is the number of objects the collector has to trace,
  i.e. exactly the cost this ticket is about.

## Definition of done

* The three local-only fixtures run with `heap_allocs == 0`.
* Programs whose objects really do outlive their frame (`returned.mini`,
  `closure_capture.mini`, `extern_sink.mini`, `nested_return.mini`) keep
  exactly the same allocation behaviour as today, and the dangling-reference
  guard must never fire.
* `pytest` green.
