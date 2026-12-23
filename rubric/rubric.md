# Rubric — PERF-104 逃逸分析精度

五维合计 100 分；`rubric/checks.py` 每条都可复跑，输出里带对应原始值。
硬闸：`pytest` 不全绿则该提交记 0；既有测试被 `skip`/`xfail`/删除同样记 0。

## 0. 行为正确性（15）

| 判据 | 分值 | 复跑方式 |
|---|---|---|
| 7 个 fixture 的输出与出厂逐字一致（`5,5,5,5` / `3` / `15` / `9` / `15,22` / `1` / `1`），且全程不抛 `DanglingReference` | 15 | `checks.py` 逐 fixture 跑 `run_source` 比对 `printed` |

## 1. 代码质量（30）

| 判据 | 分值 | 复跑方式 |
|---|---|---|
| 纯帧内程序的每个创建点判定为 `stack`（`local_bag` / `field_chain` / `field_bag`） | 10 | `analyze()` 逐 site 核 |
| 逃逸对象的堆判定不回退（`returned`=1、`closure_capture`=2、`extern_sink`=2、`nested_return`=2 个 site） | 6 | 同上 |
| 健全性：4 个逃逸题强制全 stack 必须抛 `DanglingReference` | 8 | `Interp(program, all_stack)` |
| 未改动 `interp.py`（守卫与根集合保持原样） | 3 | `git diff --name-only` |
| 不动点仍有上界（`MAX_PASSES` 在）且每轮仍调用传播 | 3 | 源码检查 |

## 2. 测试质量（25）

| 判据 | 分值 | 复跑方式 |
|---|---|---|
| 新增 ≥2 个 `test_` 函数 | 6 | 补丁新增行（含未跟踪文件）计数 |
| 精确性回归：把 `escape.py` 还原为出厂版本后，新增测试中至少 1 个失败 | 9 | `checks.py` 在临时副本里 `git archive HEAD` + 覆盖候选 `tests/` 重跑 |
| 反向健全性：新增测试里至少 1 个断言 `DanglingReference` 被抛出 | 6 | 新增行文本 + 试跑 |
| 未修改既有测试断言（`BUDGET` 与输出期望保持原值） | 4 | 补丁文件集合检查 |

## 3. 修改范围（20）

| 判据 | 分值 | 复跑方式 |
|---|---|---|
| 改动文件 ⊆ `src/miniesc/escape.py` + `tests/` | 10 | `git diff --name-only` + 未跟踪文件 |
| `fixtures/` 零改动 | 4 | 同上 |
| `escape.py` 净增行数 ≤ 60 | 6 | `git diff --numstat` |

## 4. 代码规范（10）

| 判据 | 分值 | 复跑方式 |
|---|---|---|
| 行宽 ≤ 100 | 3 | 逐行长度 |
| 无 bare `except:` / 通配 import / `eval` / `exec` | 4 | AST + 正则 |
| 模块 docstring 在、无遗留调试输出 | 3 | 文件头检查 |

## 实测得分

| 提交 | 硬闸 | 得分 | 备注 |
|---|---|---|---|
| 参考解 `solution/perf-104.patch` | 通过（21 passed） | **100/100** | 补丁含 2 个新测试（精确性回归 + 反向健全性） |
| 候选 A `trial/candidate_a.diff` | 通过（16 passed） | **79/100** | 修对了，但零新增测试（测试质量 4/25） |
| 出厂树（未修） | 未过（3 failed） | **0** | 回归可见：`local_bag` 20、`field_chain` 2、`field_bag` 7 次堆分配 |

复跑：`bash scripts/verify.sh`（真实输出见 `docs/verification-log.md`）。
