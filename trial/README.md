# 试做（trial）目录

| 文件 | 内容 |
|---|---|
| `attempt-a.md` | 候选 A 的记录与判分（`deepseek-v4.1-flash-1017`，Rakazo agent 1358） |
| `candidate_a.diff` | 候选 A 的实际补丁（只改 `escape.py`，46 行） |
| `attempt-a.log` | `pytest` 与 `rubric/checks.py` 的原始输出 |

## 复跑

```bash
rm -rf /tmp/trial && git clone <repo> /tmp/trial

# the graded tree must be its own git checkout with the shipped tree committed
cp -r /tmp/trial/env/project /tmp/trial-env && cd /tmp/trial-env
git init -q . && git add -A && git commit -qm shipped

git apply /tmp/trial/trial/candidate_a.diff     # -> src/miniesc/escape.py, +23/-2
PYTHONPATH=src uv run --with pytest python -m pytest -q                       # 16 passed
uv run --with pytest python /tmp/trial/rubric/checks.py --project .           # 79/100
```

Two things to know before you run this:

1. `git apply ../../trial/candidate_a.diff` **from inside `env/project`** exits 0
   and changes nothing when the tree is a git checkout (git resolves the patch
   paths against the repo root). Apply the patch from the directory that holds
   the `src/` tree, as above.
2. `rubric/checks.py` reads the candidate tree with `git diff HEAD` and
   `git ls-files --others`, so the tree must be a git checkout whose HEAD is
   the shipped tree — hence the `git init` + commit above. On a plain unzip of
   the delivery zip (no `.git`), the same command reports **73/100** instead of
   79/100, and the reference fix scores 73/100 instead of 100/100.
   `scripts/verify.sh` does all of this for you in a temp directory.

## 局限

试做者与出题者是同一模型实例；材料隔离了参考解，但先验知识无法排除。
要得到独立盲测分，换一个未参与出题的模型，按 `task/instruction.md` 重跑，
用同一 `rubric/checks.py` 评分即可。
