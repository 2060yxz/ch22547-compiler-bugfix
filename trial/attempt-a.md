# 试做记录（候选 A）

- 试做模型：`deepseek-v4.1-flash-1017`（Rakazo agent 1358，openai-compatible）
- 试做时间：2026-12-23（北京 09:40–09:5x）
- 输入材料：`task/instruction.md` + `env/project/`（出厂缺陷树）+ `docs/PERF-ISSUE.md`
- 未提供材料：`solution/`、`rubric/`、`tests/` 之外的任何参考实现
- 产出：`trial/candidate_a.diff`（46 行补丁，只改 `src/miniesc/escape.py`）

## 结论

| 项 | 结果 |
|---|---|
| `pytest` | **16 passed**（硬闸通过） |
| 行为正确性 | 15/15（7 个 fixture 输出全对，无 `DanglingReference`） |
| 代码质量 | 30/30（三题判定全 stack、逃逸题堆判定不回退、守卫仍能抓全 stack） |
| 测试质量 | **4/25**（没写任何新测试 → 精确性回归 0、反向健全性 0，只保住"既有断言未改" 4 分） |
| 修改范围 | 20/20（只动 `escape.py`，净增 23 行） |
| 代码规范 | 10/10 |
| **合计** | **79/100** |

## 它做对了什么

1. 抓住了根因：`contain()` 只记"逃逸"、不记"包含关系"，改成记录 `into[container] |= values`，容器逃逸时再传播。
2. 补了 `propagate()`，把 `box -> rec` 这类包含边在不动点里传递，`nested_return.mini` 才能保持 2 个堆点。
3. 补了 `sites_of()` 对 `Field`/`Index` 的投影解析，`bag.rows[i] = rec` 才不再落到"未知容器"分支。

## 它漏了什么（正是评分拉开的地方）

- 没有交付任何新测试。评分维度里 21 分直接归零，因为无法证明这次修复被回归覆盖：
  出厂树跑 `tests/test_regression_precision.py` 会失败（2 failed），这条路它没走。
- 没有写反向健全性测试（把逃逸题强制全 stack 必须抛 `DanglingReference`）。
  出厂 `tests/test_soundness.py` 里已有同类断言，但它没意识到落选的原因是没有**新增**覆盖。

## 原始输出

见 `trial/attempt-a.log`（`pytest` 与 `rubric/checks.py` 的真实回包）。

## 流程诚实性说明

试做者与出题者、参考解作者是同一个模型实例。材料层面做了隔离（未把 `solution/`
和参考补丁交给试做步骤），但**无法排除先验知识污染**：这个分数应看作"同一模型在
已知解法前提下的上界"，不是独立第三方模型的盲测结果。要拿到盲测数字，需要换一个
未参与出题的模型重跑 `task/instruction.md`，评分口径不变。

复核命令：

```bash
cd env/project && git apply ../../trial/candidate_a.diff && uv run --with pytest python -m pytest -q
uv run --with pytest python3 ../../rubric/checks.py --project .
```
