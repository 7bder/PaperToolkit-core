# 50 · 排障

> 阅读顺序 #50 · 先看症状，再看原因与处置。红色不一定是 bug，很多是「正确红」。

## 症状 → 原因 → 处置

| 症状 | 原因 | 处置 |
|---|---|---|
| `RESULT: BLOCKED` | 前置任务未完成（断言可能全过） | 先做前置；看 `[blocked] 前置 task-… 未完成` |
| `RESULT: FAIL` | 有断言不通过 | 看失败项：缺文件/数字不符/孤儿/表格不达标 |
| `[形态错]` rc=2 | 用法/契约/路径/schema/空断言/waiver 格式错 | 按提示修形态，不是补内容 |
| `工单已过期` | `analysis/manifest.json` 指纹变了 | 重跑 `gen-worklist-track.py` |
| `RESULT: DRIFT` | 技能副本与技能仓不一致 | `python install.py --project .` 重装 |
| `recompute` 不一致 | 数字被改 / 输入变了 / 局部运行当最终 | 重跑干净全量；不要手改 `summary.json` |
| `trace` 孤儿 | claim 未落正文 / 引用未用 / step 未用 | 补正文 `C-<n>` 标记、补引用、或删孤儿 |
| `trace` `stale` | step 的 `source_hash`/`outcome` 变 | 重新核对引用该 summary 键的正文/图 |
| `count_distinct` 红 | 复制凑数 / 整列「全文」/ 条目不足 | 逐条填真实定位，行数覆盖 `items` |
| `review-pair` P-2 红 | 意见未裁定（`pending`） | 作者逐条填 `accept/reject/defer` |
| `paper_type=review` rc=1 | review 链未实现 | 当前只用 `empirical` 档 |
| 未实现 mode 无 yaml | 该 mode 是设计态 | 见 [20-starting-points.md](20-starting-points.md) |

## 正确红（不要误当 bug）

| 现象 | 为什么是正确的 |
|---|---|
| P5 追溯任务 `FAIL`，因为 P2 没做 | claim 不存在，矩阵当然没有 claim；先做 P2 |
| `review-pair` P-2 红 | 30 条意见尚未由作者裁定；这是 G22 人工闸门 |
| 新 step 的 `recompute` 先红 | 骨架的 `compute()` 抛 `NotImplementedError`；实现 notebook 后才转绿 |
| `new-step` 缺 plan rc=1 | 「无方案不开跑」是硬门；先写 `analysis/plan-<round>.md` |
| `globs(per_dir)` 红 | 每个 step 目录必须四件套齐，不是总数凑够 |

## 形态错（rc=2）常见来源

- manifest `schema` 不是 `2`；
- 断言数组为空；
- 路径是绝对路径或含 `..`；
- `files` 断言指向目录；
- waiver 不足 5 列或有空值；
- `count_distinct` 表头列名对不上；
- `params` 缺稳健性段且未 `--allow-single-params`；
- `--id` 不是 `NN-kebab`。

## 工单状态

| 状态 | 含义 | 处置 |
|---|---|---|
| `todo` | 未完成 | 做任务 |
| `done` | 目标路径已落盘且前置完成 | 无需动作 |
| `blocked` | 前置未完成（即使目标文件已在盘） | 先做前置 |

## 重装/升级

```bash
python install.py --project . --check   # 先看是否漂移
python install.py --project .           # 重装；只覆盖 skills/papertoolkit/
```

重装不会动论文产物；`build/` 等运行期产物不计漂移。旧项目升级后，下游任务可能由 `FAIL` 变 `BLOCKED`，属预期。

## 还是不对

1. 先跑 `python tools/verify.py --list` 确认任务在清单里；
2. 跑 `python tools/verify.py task-<id>` 看具体断言；
3. 看 `tools/verify-manifest.json` 的断言是否与预期一致；
4. 记 `00-admin/99-skill-feedback.md` 一行（含最小复现 + 临时绕过），不要停论文。
