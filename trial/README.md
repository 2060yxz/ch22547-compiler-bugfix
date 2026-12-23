# 试做（trial）目录

| 文件 | 内容 |
|---|---|
| `attempt-a.md` | 候选 A 的记录与判分（`deepseek-v4.1-flash-1017`，Rakazo agent 1358） |
| `candidate_a.diff` | 候选 A 的实际补丁（只改 `escape.py`，46 行） |
| `attempt-a.log` | `pytest` 与 `rubric/checks.py` 的原始输出 |

## 复跑

```bash
rm -rf /tmp/trial && git clone <repo> /tmp/trial && cd /tmp/trial/env/project
git apply ../../trial/candidate_a.diff
PYTHONPATH=src python -m pytest -q          # 16 passed
uv run --with pytest python3 ../../rubric/checks.py --project .   # 79/100
```

## 局限

试做者与出题者是同一模型实例；材料隔离了参考解，但先验知识无法排除。
要得到独立盲测分，换一个未参与出题的模型，按 `task/instruction.md` 重跑，
用同一 `rubric/checks.py` 评分即可。
