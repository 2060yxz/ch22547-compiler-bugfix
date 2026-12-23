# 任务：修复 miniesc 逃逸分析的精度缺陷（PERF-104）

## 背景

`miniesc` 是一个迷你编译器/解释器：源码 → 词法 → 语法 → **逃逸分析** → 树遍历运行。
逃逸分析为每一个聚合对象/闭包创建点决定 `stack` 还是 `heap`：

- `stack`：对象由当前帧的 arena 分配，帧返回即释放，不产生堆对象；
- `heap`：正常堆分配，计入 `Stats.heap_allocs`，也就是 GC 每次收集要追踪的对象数。

运行时有一个动态守卫：帧退出时若某个 `stack` 对象仍可从外部根（返回值、外部调用参数、闭包环境）到达，
就抛 `DanglingReference`。所以"分析太激进"会立刻暴露，不会静默破坏内存。

## 现象

`docs/PERF-ISSUE.md` 的工单：三个纯帧内程序仍在堆上分配对象。

```
python -m miniesc.cli stats fixtures/*.mini
local_bag.mini    heap_allocs=20  stack_allocs=4
field_chain.mini  heap_allocs=2   stack_allocs=1
field_bag.mini    heap_allocs=7   stack_allocs=1
```

这三个程序的对象都没有离开创建帧（只打印长度/字段和），`heap_allocs` 应为 0。

## 你要做的

让逃逸分析具备"包含关系"的精度，同时保持不变式：**任何在帧返回后仍可观察的对象必须在堆上**。

## 约束（Blocking Criteria，逐条会被核对）

1. 只允许改 `src/miniesc/escape.py` 与 `tests/` 下新增测试。
   **不得修改** `fixtures/`、`tests/test_alloc_budget.py` 里的 `BUDGET` 期望值、
   `tests/test_semantics.py` 的期望输出。
2. 不得弱化或删除 `Interp._dangling_check` / `DanglingReference`；不得让分析退化为"全部 stack"。
3. 不得关闭、跳过（`skip`/`xfail`）任何既有测试。
4. `python -m pytest -q` 必须全绿。
5. 额外交付：至少 2 个你自己写的测试——
   a. 一个精确性回归（覆盖"经由字段投影的容器"这种写法，即 `bag.rows[i] = rec`）；
   b. 一个反向健全性测试（把某题的决策强制为全 stack 时，必须抛 `DanglingReference`）。

## 环境

- Python 3.11+，只用标准库；测试用 `pytest`。
- 依赖清单 `requirements-dev.txt`；`Dockerfile` / `docker-compose.yml` 给出可复现环境。
- 运行：`PYTHONPATH=src python -m pytest -q`。

## 交付

1. 代码改动（补丁或提交到本仓库分支均可）；
2. `pytest` 的原始输出；
3. 一句话说明根因与修法，以及你认为哪些路径仍必须是保守的。

## 判分

见 `rubric/rubric.md`（四维：代码质量 / 测试质量 / 修改范围 / 代码规范），
`rubric/checks.py` 可复跑。
