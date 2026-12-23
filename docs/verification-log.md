# 验证记录（真实运行输出）

- 运行时间：2026-12-23 10:10（北京），本机 Debian trixie / Linux 6.18.18 / Python 3.13.5 / git 2.47.3 / uv 0.12.19
- 命令：`bash scripts/verify.sh`（一次跑完：出厂树测试 → 分配统计 → 打参考补丁 → 复跑测试 → rubric 打分）
- 下文为原样回显，未改一字（临时目录名与内存地址会随每次运行变化）

```
== environment ==
python: Python 3.13.5
git:    git version 2.47.3
uv:     uv 0.12.19 (x86_64-unknown-linux-gnu)
uname:  Linux 6.18.18.c1274-trim

== 1. shipped tree: pytest (regression visible, 3 failures expected) ==
FFF.............                                                         [100%]
=================================== FAILURES ===================================
____________________________ test_heap_alloc_budget ____________________________

    def test_heap_alloc_budget():
        failures = []
        for name, (heap, stack) in BUDGET.items():
            interp, _ = run_source(load(name))
            got = (interp.stats.heap_allocs, interp.stats.stack_allocs)
            if got != (heap, stack):
                failures.append(f"{name}: heap/stack {got}, budget {(heap, stack)}")
>       assert not failures, "allocation budget missed:\n  " + "\n  ".join(failures)
E       AssertionError: allocation budget missed:
E           local_bag.mini: heap/stack (20, 4), budget (0, 24)
E           field_chain.mini: heap/stack (2, 1), budget (0, 3)
E           field_bag.mini: heap/stack (7, 1), budget (0, 8)
E       assert not ['local_bag.mini: heap/stack (20, 4), budget (0, 24)', 'field_chain.mini: heap/stack (2, 1), budget (0, 3)', 'field_bag.mini: heap/stack (7, 1), budget (0, 8)']

tests/test_alloc_budget.py:34: AssertionError
_________________ test_no_heap_traffic_for_local_only_programs _________________

    def test_no_heap_traffic_for_local_only_programs():
        """The three local-only programs must produce zero heap allocations."""
        for name in ("local_bag.mini", "field_chain.mini", "field_bag.mini"):
            interp, _ = run_source(load(name))
>           assert interp.stats.heap_allocs == 0, (
                f"{name}: {interp.stats.heap_allocs} heap allocations, "
                f"heap sites {dict(interp.stats.heap_sites)}"
            )
E           AssertionError: local_bag.mini: 20 heap allocations, heap sites {2: 20}
E           assert 20 == 0
E            +  where 20 = Stats(heap_allocs=20, stack_allocs=4, heap_sites={2: 20}, stack_sites={1: 4}, calls=5).heap_allocs
E            +    where Stats(heap_allocs=20, stack_allocs=4, heap_sites={2: 20}, stack_sites={1: 4}, calls=5) = <miniesc.interp.Interp object at 0x7f65e2023a90>.stats

tests/test_alloc_budget.py:41: AssertionError
____________________ test_local_only_programs_are_all_stack ____________________

    def test_local_only_programs_are_all_stack():
        for name in LOCAL_ONLY:
            decisions = analyze(parse(load(name)))
            heap = {site: kind for site, kind in decisions.items() if kind == HEAP}
>           assert not heap, f"{name}: sites promoted to heap {sorted(heap)}"
E           AssertionError: local_bag.mini: sites promoted to heap [2]
E           assert not {2: 'heap'}

tests/test_escape_units.py:18: AssertionError
=========================== short test summary info ============================
FAILED tests/test_alloc_budget.py::test_heap_alloc_budget - AssertionError: a...
FAILED tests/test_alloc_budget.py::test_no_heap_traffic_for_local_only_programs
FAILED tests/test_escape_units.py::test_local_only_programs_are_all_stack - A...
3 failed, 13 passed in 0.07s

== 2. shipped tree: allocation stats (GC pressure) ==
[
  {
    "calls": 4,
    "fixture": "fixtures/closure_capture.mini",
    "heap_allocs": 2,
    "stack_allocs": 0
  },
  {
    "calls": 2,
    "fixture": "fixtures/extern_sink.mini",
    "heap_allocs": 2,
    "stack_allocs": 0
  },
  {
    "calls": 2,
    "fixture": "fixtures/field_bag.mini",
    "heap_allocs": 7,
    "stack_allocs": 1
  },
  {
    "calls": 2,
    "fixture": "fixtures/field_chain.mini",
    "heap_allocs": 2,
    "stack_allocs": 1
  },
  {
    "calls": 5,
    "fixture": "fixtures/local_bag.mini",
    "heap_allocs": 20,
    "stack_allocs": 4
  },
  {
    "calls": 2,
    "fixture": "fixtures/nested_return.mini",
    "heap_allocs": 2,
    "stack_allocs": 0
  },
  {
    "calls": 2,
    "fixture": "fixtures/returned.mini",
    "heap_allocs": 1,
    "stack_allocs": 0
  }
]

== 3. apply solution/perf-104.patch ==
 src/miniesc/escape.py | 24 ++++++++++++++++++++++--
 1 file changed, 22 insertions(+), 2 deletions(-)

== 4. fixed tree: pytest (all green expected) ==
.....................                                                    [100%]
21 passed in 0.05s

== 5. fixed tree: allocation stats ==
[
  {
    "calls": 4,
    "fixture": "fixtures/closure_capture.mini",
    "heap_allocs": 2,
    "stack_allocs": 0
  },
  {
    "calls": 2,
    "fixture": "fixtures/extern_sink.mini",
    "heap_allocs": 2,
    "stack_allocs": 0
  },
  {
    "calls": 2,
    "fixture": "fixtures/field_bag.mini",
    "heap_allocs": 0,
    "stack_allocs": 8
  },
  {
    "calls": 2,
    "fixture": "fixtures/field_chain.mini",
    "heap_allocs": 0,
    "stack_allocs": 3
  },
  {
    "calls": 5,
    "fixture": "fixtures/local_bag.mini",
    "heap_allocs": 0,
    "stack_allocs": 24
  },
  {
    "calls": 2,
    "fixture": "fixtures/nested_return.mini",
    "heap_allocs": 2,
    "stack_allocs": 0
  },
  {
    "calls": 2,
    "fixture": "fixtures/returned.mini",
    "heap_allocs": 1,
    "stack_allocs": 0
  }
]

== 6. fixed tree: dangling-reference guard (ESCAPING fixtures forced to stack) ==
returned.mini: DanglingReference(stack object from site #1 outlived frame 1)
nested_return.mini: DanglingReference(stack object from site #1 outlived frame 1)
closure_capture.mini: DanglingReference(stack object from site #1 outlived frame 1)
extern_sink.mini: DanglingReference(stack object from site #1 outlived frame 1)

== 7. rubric/checks.py on the fixed tree ==
| 维度 | 得分 |
|---|---|
| 行为正确性 | 15/15 |
| 代码质量 | 30/30 |
| 测试质量 | 25/25 |
| 修改范围 | 20/20 |
| 代码规范 | 10/10 |
| **合计** | **100/100**（硬闸 通过） |

```json
{
  "project": "/tmp/tmp.D9ae2L6DWt/proj",
  "gate_pytest_green": true,
  "scores": {
    "behaviour": 15,
    "code_quality": 30,
    "test_quality": 25,
    "scope": 20,
    "style": 10
  },
  "total": 100,
  "notes": {
    "pytest": "21 passed in 0.04s",
    "outputs_ok": [
      "local_bag.mini",
      "field_chain.mini",
      "field_bag.mini",
      "returned.mini",
      "closure_capture.mini",
      "extern_sink.mini",
      "nested_return.mini"
    ],
    "local_only_all_stack": true,
    "escaping_sites_expected": true,
    "guard_catches_all_stack": true,
    "interp_untouched": true,
    "fixpoint_bounded": true,
    "new_tests": [
      "test_all_stack_decisions_are_rejected",
      "test_field_projected_container_stays_on_stack",
      "test_field_projected_container_is_resolved_by_the_analysis"
    ],
    "new_tests_fail_on_shipped_code": [
      "FAILED tests/test_regression_precision.py::test_field_projected_container_stays_on_stack",
      "FAILED tests/test_regression_precision.py::test_field_projected_container_is_resolved_by_the_analysis",
      "2 failed, 3 passed, 16 deselected in 0.04s"
    ],
    "negative_test_present": true,
    "existing_expectations_untouched": true,
    "outside_allowed": [],
    "escape_net_added": 22,
    "style_issues": []
  }
}
```
