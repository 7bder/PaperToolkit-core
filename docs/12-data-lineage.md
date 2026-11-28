# 12 · 从 raw 到图表的逻辑链

> 阅读顺序 #12 · 回答「每一步的输入从哪来、输出到哪去、代码在哪改、怎么证明可复现」。

## 一条链

```mermaid
flowchart LR
  RAW[raw/** 原始数据] --> S1[step 01 清洗]
  S1 --> O1[out/cleaned.parquet]
  O1 --> S2[step 02 特征/事件]
  S2 --> O2[out/events.parquet]
  O2 --> S3[step 03 指标]
  S3 --> SUM[summary.json]
  S3 --> S4[step 04 建模]
  S4 --> O4[out/model.parquet]
  O4 --> S5[step 05 图表]
  S5 --> FIG[figures/data/*.pdf]
  FIG --> REG[figures.md 登记]
  REG --> TRACE[24-trace-matrix.md]
```

每一步只做一件事；下游只读上游 `out/` 的落盘产物，**不允许内存态接力**。

## 每一步的四件套（Model A）

| 文件 | 角色 | 规则 |
|---|---|---|
| `notebook.ipynb` | **唯一可改的分析逻辑** | 人能读能改；干净全量运行可复现；末 cell 写 `summary.json` |
| `step.py` | **无头执行器** | 检查输入 → 无头执行 notebook → 校验 `summary.json`；**不含分析逻辑** |
| `step.md` | 说明书 | 目的/输入/输出/参数(含稳健性)/边界/假设与结局/claim 映射/复现命令 |
| `out/` + `summary.json` | 交接数据与结论 | 中间数据落 `out/`；结论键落 step 根 `summary.json` |

目录：

```
analysis/steps/01-clean/
├─ notebook.ipynb
├─ step.py
├─ step.md
├─ summary.json
└─ out/
   └─ cleaned.parquet
```

## 输入/输出边界

- **输入**只能是 `raw/**` 或前序 step 的 `out/`；不得引用随手放的临时文件。
- **输出**必须落本 step 的 `out/`；结论落 step 根 `summary.json`。
- `manifest.json` 的 `inputs` / `outputs` 登记每条边；`source_hash` 记录输入内容哈希。
- 下游只读上游 `out/` 落盘产物，禁止 notebook 内存态接力。

## 探索态 vs 判据态

这是 Model A 最重要的使用规则：

| 态 | 允许什么 | 产物算什么 |
|---|---|---|
| **探索态** | 改任一 cell → Run All Below；反复试 | 临时结果；不填 `outcome`、不当最终 |
| **判据态** | Restart & Run All，或 `python step.py` 无头执行 | `out/` + `summary.json` 以这次为准；`verify` 的 `recompute` 用它 |

**为什么必须再跑一次干净全量**：局部运行依赖内存态（前面 cell 的变量、随机种子、时间、过滤后的 `df`）。干净运行不依赖这些。`recompute` 跑的是 `step.py`（无头全量），不是你的局部运行；局部结果对不上就 FAIL，侥幸对上也可能是不可复现的巧合。

正式流程：

```text
改 cell → Run All Below（探索，允许）
      → Restart & Run All 或 python step.py（判据态，必须）
      → python tools/verify.py task-<id>（recompute 通过）
      → new-step --set-outcome confirmed（回填）
```

## notebook 卫生

- 无 `input()`；无隐藏状态；无绝对路径。
- 最后一格负责写 `summary.json`；键须覆盖 `SUMMARY_KEYS` 且非空。
- 提交前保存的 outputs 必须来自干净全量运行。
- 需要 IPython magic 时，优先写成普通 Python；无头执行器优先用 `nbclient`，缺失时退回纯 Python 执行（不支持 magic）。

## 图表集成

- 最后一步（或单独的 figure step）生成 `figures/data/*`。
- `figures/figures.md` 登记 `Fig.<n>` / `Table.<n>` ↔ step ↔ claim ↔ 文件。
- `20-lit/24-trace-matrix.md` 把 claim ↔ step ↔ figure 连起来；`trace` 判孤儿。
- 图源缺失只出 `% TODO(graphics)`，不猜、不生成数据源以外的图。

## 血缘机检（v1.1 只文档化）

当前**没有**「输入必须来自 raw 或前序 `out/`」的机检。文档先写规则，后续加 lineage 断言/守卫。

现有可用的检查：

- `recompute`：重跑 step，按 tolerance 比对 `summary.json`。
- `trace`：孤儿 claim / 引用 / 产物。
- `globs(per_dir)`：每个 step 目录四件套齐。
- `source_hash` / `fingerprint`：输入或 outcome 变 → 引用其 `summary_keys` 的正文/图表 `stale`。

## 临时文件

| 目录 | 用途 | 生命周期 |
|---|---|---|
| `<project>/scratch/` | **agent 临时文件** | gitignore，任务结束删除 |
| `analysis/steps/<id>/out/` | **论文中间数据** | 保留，属于逻辑链 |
| `archive/` | 被取代的旧 plan / notebook | 保留追溯，不删 |

不要把 `out/` 当临时目录清掉；也不要让 agent 的临时文件混进 `out/` 或 `analysis/`。

## 示例目录树

```
analysis/
├─ manifest.json
├─ plan-feasibility.md
├─ env/{requirements.txt,environment.yml,README.md}
└─ steps/
   ├─ 01-clean/{notebook.ipynb,step.py,step.md,summary.json,out/cleaned.parquet}
   ├─ 02-features/{...}
   ├─ 03-metrics/{...}
   ├─ 04-model/{...}
   └─ 05-figures/{...}
figures/{figures.md,data/,composite/,schematic/}
scratch/   # agent 临时，任务结束删
archive/   # 旧计划/旧 notebook，保留
```

## 示例命令

```bash
# 探索
jupyter lab analysis/steps/01-clean/notebook.ipynb

# 判据态：无头全量执行
python analysis/steps/01-clean/step.py
# 或
jupyter nbconvert --to notebook --execute --inplace \
    analysis/steps/01-clean/notebook.ipynb

# 机检
python tools/verify.py task-feasibility-round

# 追溯
python skills/papertoolkit/tools/trace-build.py --project .
```

## 与 manifest / verify / trace 的关系

| 机制 | 作用 |
|---|---|
| `manifest.json` | 链的唯一登记：`inputs` / `outputs` / `source_hash` / `fingerprint` |
| `verify.recompute` | 跑 `step.run`（`step.py`）复算，按 tolerance 比对 |
| `trace` | 判 claim / ref / product 孤儿 |
| `stale` | step 的 `source_hash` 或 `outcome` 变，引用其 `summary_keys` 的正文/图表须重新核对 |

> 每一步的「可改代码」是 `notebook.ipynb`；`step.py` 只是执行器。改完 notebook 后，判据态必须干净全量运行一次。
