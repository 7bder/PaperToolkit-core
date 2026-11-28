# 40 · 命令参考

> **命令约定**：安装命令在**技能仓根**运行；其余命令在**论文项目根**运行。
> `skills/papertoolkit/` 是技能副本；`tools/verify.py` 是 vendored 到论文项目 `tools/` 的判据件；其余工具在 `skills/papertoolkit/tools/`，适配器在 `skills/papertoolkit/adapters/`。

## 环境前提

- Python 3（`-X utf8` 可避免 Windows 编码问题）；
- `pyyaml`（生成器/守卫需要）；
- Model A 的 step 执行器优先用 `nbformat` + `nbclient`；缺失时退回纯 Python 执行（不支持 IPython magic）。

## 安装与自检（技能仓根）

```bash
python install.py --project <论文目录>     # vendor 发布面到 skills/papertoolkit/ + tools/verify.py
python install.py --project <dir> --check  # rc=0 一致 / 1 漂移 / 2 未装或旧版无元数据
python install.py --selftest               # verify + 6 个守卫 + 安装自测
python install.py --list                   # 看 MANIFEST.in 发布面
```

## 资产清点（论文项目根）

```bash
python skills/papertoolkit/adapters/intake-scan.py --mode data-first --project .
```

产物：`00-admin/06-adoption.md`（三态表，默认 `pending`）。

## 生成工单（论文项目根）

```bash
python skills/papertoolkit/adapters/gen-worklist-track.py \
    --mode data-first --profile 00-base-empirical --project .
```

产物：

- `build/taskgraph.json`（引擎无关中间态）
- `tools/worklist-tasks.md`（工单）
- `tools/verify-manifest.json`（判据清单）

manifest 变（新增 step / 回填 outcome）后必须重跑；否则 `verify` 提示「工单已过期」。

## step 生命周期（Model A）

### 创建骨架

```bash
python skills/papertoolkit/adapters/new-step.py --id 01-clean --round feasibility --project . \
    --summary-key n_rows --summary-key wait_mean \
    --input raw/survey.csv:raw --params window_min=30 \
    --hypothesis "预计 n_rows ≈ 556"
```

生成：

```
analysis/steps/01-clean/
├─ notebook.ipynb   # 你改这里：分析逻辑
├─ step.py          # 无头执行器，不含分析逻辑
├─ step.md          # 说明书
└─ out/             # 中间产物落点
```

两条硬拒绝：

- 缺 `analysis/plan-<round>.md` → rc=1（`--allow-missing-plan` 显式跳过）；
- `params` 缺稳健性段 → rc=2（`--allow-single-params` 显式跳过，`step.md` 留痕）。

`--kernel-name` / `--timeout` 可选（默认 `python3` / 600 秒）；conda 环境的内核名不同时显式指定。

### 跑判据态

```bash
python analysis/steps/01-clean/step.py
```

它做三件事：检查输入 → 无头执行 `notebook.ipynb` → 校验 `summary.json`。**不是**局部运行；要局部探索用 Jupyter（在 step 目录打开 notebook，或 `jupyter lab analysis/steps/01-clean/notebook.ipynb`）。

### 回填结局 / 重算输入哈希

```bash
python skills/papertoolkit/adapters/new-step.py --id 01-clean --set-outcome confirmed --project .
python skills/papertoolkit/adapters/new-step.py --id 01-clean --set-outcome refuted \
    --superseded-by 05-v2 --project .
python skills/papertoolkit/adapters/new-step.py --rehash --project .
```

`--set-outcome` / `--rehash` 是 manifest 的唯一写入口；指纹永不由人手写。

## 文献验真

```bash
python skills/papertoolkit/tools/refs-gate.py --refs 20-lit/22-refs.json
python skills/papertoolkit/tools/refs-gate.py --refs 20-lit/22-refs.json --strict
python skills/papertoolkit/tools/refs-gate.py --refs 20-lit/22-refs.json --round scoping
```

四态：`verified / id_mismatch / suspected / unresolvable`。`--strict` 下任一非 `verified` → rc=1；`--round scoping` 超配额 → rc=1。

## 合稿与一致性

```bash
python skills/papertoolkit/tools/assemble-draft.py --order 30-manuscript/30-draft-order.json \
    --out 30-manuscript/full-manuscript.md
python skills/papertoolkit/tools/assemble-draft.py --order ... --out ... --check
python skills/papertoolkit/tools/assemble-draft.py --order ... --out ... --fail-on-todo

python skills/papertoolkit/tools/consistency-check.py 30-manuscript/ --refs 20-lit/22-refs.md
python skills/papertoolkit/tools/consistency-check.py 30-manuscript/ --refs 20-lit/22-refs.md \
    --citation-style author-year
```

三类判据：引用 ↔ 文献表、图表编号 ↔ 提及、术语归一。

## 追溯

```bash
python skills/papertoolkit/tools/trace-build.py --project .
python skills/papertoolkit/tools/trace-build.py --project . --check
```

生成 `20-lit/24-trace-matrix.md`；`--check` 做字节回归。

## 评审

```bash
python skills/papertoolkit/tools/review-pair.py --project . --allow-pending
python skills/papertoolkit/tools/review-pair.py --project . --require-converged
python skills/papertoolkit/tools/review-pair.py --project . --min-reviewers 2 --require-layers 6
```

判据 P-1…P-9；收敛 = 连续两轮无新增 CRITICAL/MAJOR。

## 排版

```bash
python skills/papertoolkit/adapters/typeset-latex.py --in 30-manuscript/full-manuscript.md \
    --out 50-typeset/latex/main.tex --refs-json 20-lit/22-refs.json
python skills/papertoolkit/adapters/typeset-latex.py --in ... --out ... --check --verify
```

`--check` 字节回归；`--verify` 结构回读。tex 是派生物，不手改。

## 机检

```bash
python tools/verify.py task-<id>
python tools/verify.py --list
python tools/verify.py --selftest
```

## rc 语义

| rc | 含义 | 典型场景 |
|---|---|---|
| `0` | PASS / 成功 | 全部断言通过，前置完成 |
| `1` | FAIL / BLOCKED / 输入缺失 / 漂移 | 断言不通过；或前置未完成（BLOCKED）；或 `--check` 发现漂移 |
| `2` | 形态错 | 用法错、schema 版本不符、空断言、路径越界、waiver 格式错、目录当文件 |

`BLOCKED` 与 `FAIL` 的区别：

- `FAIL`：本任务断言没通过；
- `BLOCKED`：本任务断言可能全过，但前置任务未完成，所以不算完成。

## 常见环境坑

| 现象 | 原因 | 处置 |
|---|---|---|
| `python` 找不到 pandas | 用了系统解释器，不是 conda/venv | 用 `--run "<解释器绝对路径> analysis/steps/.../step.py"`（示例：conda 环境的 python） |
| 中文路径乱码 | Windows 默认编码 | 用 `python -X utf8`；路径尽量 ASCII |
| 评审任务 `run` 断言失败 | 未按安装布局运行 | 在论文项目根跑 `python skills/papertoolkit/tools/review-pair.py ...` |
| notebook 执行失败 | 缺 `nbclient`/`ipykernel` | 安装 `nbclient`，或确保 notebook 只含普通 Python |
