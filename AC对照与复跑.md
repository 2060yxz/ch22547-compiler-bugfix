# 验收标准对照与复跑（AC1–AC4）

买方的四条验收标准逐条对应到**具体文件 + 可复跑命令 + 期望输出**。
所有命令只依赖 Python 3.10+ 标准库（pytest 可临时拉取），不联网、不需要容器、不需要私有凭据。

公开仓库：<https://github.com/2060yxz/ch22547-compiler-bugfix>
交付 commit：见 `git rev-parse HEAD`；`git ls-tree -r --name-only HEAD | wc -l` = 44（含本文件与 docs/verify/png/ 三张原始输出截图）。

```bash
git clone https://github.com/2060yxz/ch22547-compiler-bugfix ch22547 && cd ch22547
```

---

## AC1 —— 一道完整的「编译器/解释器 · Bug Fixing」题：任务、环境、参考解、Rubric、Blocking Criteria 齐全

| 件 | 文件 | 复跑命令 | 期望输出 |
|---|---|---|---|
| 任务 | `task/instruction.md`（+ `task/task.yaml`） | `head -50 task/instruction.md` | 题面 + 5 条 Blocking Criteria |
| 环境 | `env/project/`：`src/miniesc/`（6 个源文件）、`fixtures/*.mini`（7 个）、`tests/`（4 个测试文件）、`Dockerfile`、`docker-compose.yml`、`docs/PERF-ISSUE.md` | `ls env/project` | 可运行缺陷工程 |
| 参考解 | `solution/perf-104.patch`（改 1 个源文件 + 新增 2 个测试，`escape.py` 净增 22 行）+ `solution/README.md`（根因说明） | `cat solution/perf-104.patch` | unified diff |
| Rubric | `rubric/rubric.md`（含 5 条 Blocking Criteria，100 分制）+ `rubric/checks.py`（机器可执行判分器） | `head -60 rubric/rubric.md` | 四维分值与硬闸 |
| 出厂态复现 | — | `cd env/project && PYTHONPATH=src uv run --with pytest python -m pytest -q` | **3 failed, 13 passed**（失败三例即工单描述的三张 fixture，不是恒失败） |
| 参考解复现 | — | `git apply --directory=env/project solution/perf-104.patch` 后重跑上条 | **21 passed** |
| 总核验 | `scripts/verify.sh`（自建临时 git 仓库，路径自洽） | `bash scripts/verify.sh` | 第 4 步 21 passed；第 7 步 rubric 合计 **total = 100/100（硬闸 通过）** |
| 复跑日志 | `docs/verification-log.md` | `cat docs/verification-log.md` | 原始命令输出 |

> 注意：在 `env/project` 内部直接 `git apply ../../solution/perf-104.patch` 会被 git 按**仓库根**解析而静默 skip（回显 `Skipped patch`，测试仍是 3 failed）——这是 git 的行为，不是补丁坏了。要么用上面的 `--directory=env/project` 形式，要么直接用 `bash scripts/verify.sh`。

## AC2 —— Rubric 准确可执行，覆盖代码质量 / 测试质量 / 修改范围 / 代码规范

`rubric/rubric.md` 四维共 100 分（硬闸 + 代码质量 30 / 测试质量 25 / 修改范围 20 / 代码规范 10），
`rubric/checks.py` 是它的可执行实现，**判据不是自评**：

| 机制 | 做什么 |
|---|---|
| 硬闸 | 候选树 `pytest` 全绿；出厂树必须复现失败（反证） |
| 反证检查 1 | 把 `escape.py` 还原为出厂版本后，候选新增的测试必须**至少一个失败** |
| 反证检查 2 | 某题强制全部 stack 决策时必须抛 `DanglingReference` |
| 修改范围 | `git diff --numstat` 统计改动行数与文件清单，越权文件直接判负 |
| 代码规范 | AST 扫描命名异常、死代码、超长行、越权导入、外部符号命中 |

复跑：`python3 rubric/checks.py --project env/project`（需 git 工作区；或直接跑 `bash scripts/verify.sh`）。

## AC3 —— 附至少一个主流强模型试做结果（输出与判分）

| 件 | 文件 |
|---|---|
| 试做题面（只给 `task/instruction.md` + 出厂缺陷树 + 工单；**不给** `solution/`、`rubric/`） | `trial/attempt-a.md` |
| 模型原始输出（`pytest` 与 `checks.py` 的真实回包，逐字保留） | `trial/attempt-a.log` |
| 模型产出的候选补丁 | `trial/candidate_a.diff`（46 行，只改 `escape.py`） |

结果：**79/100**，硬闸通过（16 passed）。它抓住了正确根因（包含边、投影容器、不动点传播），
但没有写任何新测试 → 测试质量 4/25，正好落在评分设计想区分的地方。失分项与不利记录均保留在
`trial/attempt-a.md` 里。

**披露**：试做模型 `deepseek-v4.1-flash-1017` 与出题模型为同一实例，且题面已写明缺陷方向
⇒ 79/100 是「已知解法前提下的上界」，不是独立盲测。要独立数字，换一条未参与出题的模型通道，
跑同一 `rubric/checks.py` 即可，判分脚本不需要改。

## AC4 —— 附来源与授权说明

| 项 | 内容 |
|---|---|
| 来源 | `docs/sources-and-license.md`：逐项声明（引擎、测试、fixtures、参考解、脚本、文档全部自研合成，第三方清单为空） |
| 授权 | `LICENSE`（MIT + 评测与训练附加授权）：允许用于 AI 模型训练与评测、允许改写加工与衍生、允许公开再分发，需保留出处 |
| 数据合规 | 无真实生产数据、无有效凭证、无个人隐私、无无权交付的第三方内容；负载与 fixture 全部合成 |
| 复跑环境 | `env/project/Dockerfile` / `docker-compose.yml` 提供容器化复跑；本机亦可纯 Python 复跑（无 docker 亦可） |

---

## 一句话复现全部结论

```bash
git clone https://github.com/2060yxz/ch22547-compiler-bugfix && cd ch22547
cd env/project && PYTHONPATH=src uv run --with pytest python -m pytest -q   # 3 failed, 13 passed
cd ../.. && git apply --directory=env/project solution/perf-104.patch
cd env/project && PYTHONPATH=src uv run --with pytest python -m pytest -q   # 21 passed
cd ../.. && bash scripts/verify.sh                                          # total = 100/100
```
