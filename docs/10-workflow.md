# 10 · 完整流程（P1 → P6c）

> 阅读顺序 #10 · 这是手册的主干页。先看一页纸，再看阶段表，最后按需看逐阶段细节。

## 一页纸

```mermaid
flowchart LR
  P1[P1 数据盘点] --> F[可行性轮]
  F --> S[P0.5 scoping ≤30]
  S --> P0[P0 故事线收敛 G8]
  P0 --> P2[P2 claim 需求单]
  P2 --> P3[P3 定向文献]
  P2 --> P4[P4 逐节撰写]
  P4 --> P5[P5 合稿审计]
  P2 --> T[P5 三向追溯]
  T --> R[P5 报告规范对照]
  P5 --> P6a[P6a 评审环 G22]
  P5 --> P6b[P6b 排版]
  P6a --> P6b
  P6b --> P6c[P6c 投稿包 G25]
```

> 前导段执行序刻意与编号倒置：P1 → P0.5 → P0。手里有数据时，先回答「能支撑什么」，再决定「讲哪个故事」。

## 阶段总表

| 阶段 | 做什么 | 关键产物 | 工具 | 判据 | 闸门 |
|---|---|---|---|---|---|
| **P1** 数据盘点 | 原始件收编、字段/规模/质量/缺口/口径 | `10-data/10-audit.md`、`00-admin/06-adoption.md` | `intake-scan.py` | `files` | G2/G3/G17/G18 |
| **P1** 可行性轮 | 回答「这数据能支撑什么形状的问题」 | `analysis/manifest.json`、`analysis/plan-feasibility.md`、`analysis/steps/*/` | `new-step.py` | `files` + `globs(per_dir)` + `recompute` | G2/G5 |
| **P0.5** 定位文献 | 候选故事线的新颖性/证据覆盖，≤30 条、B 级即入 | `00-admin/06-storyline-options.md`、`20-lit/23-scoping-*.md` | `refs-gate.py` | `files` + `globs` | G10 |
| **P0** 故事线收敛 | **人拍板**故事线 + 目标刊层级 | `00-admin/00-plan.md`、`02-skeleton.md`、`04-decisions.md` | 人 | `files` | G8/G20 |
| **P2** claim 需求单 | 每条主张配证据门限，`needs` 驱动后续检索 | `20-lit/20-claims-map.md` | 人 + agent | `files` | — |
| **P3** 定向文献 | 发现→验真→全文→归一→审计→落位 | `20-lit/22-refs.json`、`25-citation-audit.md`、`fulltext/` | `refs-gate.py` | `json_files` | G12/G13 |
| **P4** 逐节撰写 | 只写 claim 支撑的句子，待确认项打标记 | `30-manuscript/sections/*.md` | 人 + agent | `globs` | G21 |
| **P5** 合稿审计 | 确定性合稿 + 三类一致性 | `30-manuscript/full-manuscript.md`、`30-draft-order.json` | `assemble-draft.py`、`consistency-check.py` | `files` + `globs` | — |
| **P5** 三向追溯 | claim ↔ step ↔ 图表，孤儿归零 | `20-lit/24-trace-matrix.md` | `trace-build.py` | `trace` | — |
| **P5** 报告规范 | 按 profile 声明逐条对照 | `40-review/reporting-<std>.md` | — | `files` + `count_distinct` | — |
| **P6a** 评审环 | 多评审人独立意见 → 作者裁定 → 配对返修 → 收敛 | `40-review/40-comments.md`、`41-response`、`42-round-plan-rN`、`43-summary` | `review-pair.py` | `files` + `globs` + `run` | G22 |
| **P6b** 排版 | md→tex，派生物 + 回读 | `50-typeset/latex/main.tex` | `typeset-latex.py` | `files` + `globs` | G24 |
| **P6c** 投稿包 | 清单/声明/终校 | `60-submission/README.md`、`cover-letter.md` | 人 | `files` + profile `assertion_floor` | G23/G25 |

## 逐阶段细节

### P1 数据盘点

- **输入**：`raw/**` 原始数据、数据说明（如有）。
- **谁做**：人整理原始件；agent 写盘点文本。
- **产物**：`10-data/10-audit.md`（字段/规模/时间跨度/缺失/异常/候选口径/G 缺口）、`00-admin/06-adoption.md`（资产三态）。
- **命令**：`python skills/papertoolkit/adapters/intake-scan.py --mode data-first --project .`
- **判据**：`task-audit-data` 的 `files`。
- **常见失败**：没有字段字典却凭猜写字段含义；把专有二进制当可读数据。

### P1 可行性轮

- **输入**：`raw/**`、`analysis/plan-feasibility.md`。
- **谁做**：人定主口径；agent/人写 notebook 与 step。
- **产物**：`analysis/manifest.json`、`analysis/steps/<NN>-<kebab>/` 四件套、`summary.json`。
- **命令**：`python skills/papertoolkit/adapters/new-step.py --id 01-clean --round feasibility ...` → 实现 notebook → `python analysis/steps/01-clean/step.py`。
- **判据**：`task-feasibility-round` 的 `files` + `globs(per_dir)` + `recompute`。
- **常见失败**：没写 `plan-feasibility.md` 就开跑（`new-step` 会 rc=1）；notebook 有隐藏状态；只跑局部却把结果当最终。

### P0.5 定位文献

- **输入**：数据盘点结果（「我有什么」），不是「尽可能多检」。
- **产物**：`00-admin/06-storyline-options.md`、`20-lit/23-scoping-*.md`、`21-candidates.json`。
- **命令**：`python skills/papertoolkit/tools/refs-gate.py --refs 20-lit/22-refs.json --round scoping`
- **判据**：`task-scoping-lit` 的 `files` + `globs`；配额 `scoping_quota: 30` 超限 rc=1。
- **常见失败**：把 scoping 做成建库；追全文；超过 30 条。

### P0 故事线收敛

- **输入**：P1 盘点 + P0.5 候选故事线。
- **谁做**：**人拍板**（G8）。
- **产物**：`00-admin/00-plan.md`（候选标题、目标刊初排、证据路线、不做清单）、`02-skeleton.md`、`04-decisions.md`。
- **判据**：`task-storyline-converge` 的 `files`。
- **常见失败**：agent 替人选故事线；plan 里没有 RQ↔指标↔方法↔数据列↔预期发现(H)。

### P2 claim 需求单

- **输入**：`00-plan.md`、`02-skeleton.md`。
- **产物**：`20-lit/20-claims-map.md`（claim_id / 陈述句 / 证据类型 / 门限 / needs / 边界 / 状态）。
- **判据**：`task-claim-demand` 的 `files`。
- **常见失败**：把摘要/背景句写成 claim；`needs` 不是 P3 的唯一输入。

### P3 定向文献

- **输入**：claims-map 的 `needs` 行。
- **产物**：`20-lit/22-refs.json`、`25-citation-audit.md`、`fulltext/*.pdf`。
- **命令**：`python skills/papertoolkit/tools/refs-gate.py --refs 20-lit/22-refs.json --strict`
- **判据**：`task-targeted-lit` 的 `json_files`；四态判定；假 DOI 必红。
- **常见失败**：编造题录；把 `abstract-only` 当 A 级证据；未引用条目未处置。

### P4 逐节撰写

- **输入**：claims-map、refs、figures、`02-skeleton.md`。
- **产物**：`30-manuscript/sections/*.md`（唯一写作面）。
- **判据**：`task-section-draft` 的 `globs`。
- **常见失败**：写没有 claim 支撑的句子；待确认标记未用 `[待确认]`；直接改合稿/tex。

### P5 合稿审计 / 追溯 / 报告规范

- **产物**：`30-manuscript/full-manuscript.md`、`30-manuscript/30-draft-order.json`、`20-lit/24-trace-matrix.md`、`40-review/reporting-<std>.md`。
- **命令**：
  ```bash
  python skills/papertoolkit/tools/assemble-draft.py --order 30-manuscript/30-draft-order.json \
      --out 30-manuscript/full-manuscript.md
  python skills/papertoolkit/tools/consistency-check.py 30-manuscript/ --refs 20-lit/22-refs.md
  python skills/papertoolkit/tools/trace-build.py --project .
  python tools/verify.py task-assembly-audit
  python tools/verify.py task-traceability
  ```
- **判据**：`files` / `globs` / `trace` / `count_distinct`。
- **常见失败**：手改 `full-manuscript.md`；trace 矩阵有 `orphan`/`stale`；报告规范整列写「全文」。

### P6a 评审环

- **产物**：`40-review/40-comments.md`、`41-response-to-review.md`、`42-round-plan-rN-*.md`、`43-round-summary.md`、`raw/`。
- **命令**：
  ```bash
  python skills/papertoolkit/tools/review-pair.py --project . --allow-pending      # 评审中
  python skills/papertoolkit/tools/review-pair.py --project . --require-converged  # 投稿前硬门
  ```
- **判据**：`files` + `globs` + `run`；P-1…P-9；收敛 = 连续两轮无新增 CRITICAL/MAJOR。
- **常见失败**：`verdict` 由 agent 填 `accept`；`locate` 写「全文」；没有 `42-round-plan-rN`。

### P6b 排版

- **产物**：`50-typeset/latex/main.tex`（派生物，`% GENERATED` 标头）。
- **命令**：
  ```bash
  python skills/papertoolkit/adapters/typeset-latex.py --in 30-manuscript/full-manuscript.md \
      --out 50-typeset/latex/main.tex --refs-json 20-lit/22-refs.json
  python skills/papertoolkit/adapters/typeset-latex.py --in ... --out ... --check --verify
  ```
- **判据**：`files` + `globs`；`--check` 字节一致、`--verify` 结构回读。
- **常见失败**：手改 tex；`\author{}` 被 agent 填了；文献表/图源被编造。

### P6c 投稿包

- **产物**：`60-submission/README.md`、`cover-letter.md`、后页声明。
- **判据**：`task-submission` 的 `files` + profile `assertion_floor`。
- **闸门**：G23 后页声明、G25 投稿前终校。**投稿操作由人执行。**

## 分析纵线

分析不是「一个任务」，而是一条链：

```
raw → A1 清洗 → A2 事件/特征 → A3 指标 → A4 建模 → A5 图表集成 → figures/
```

每个 step 是四件套：`notebook.ipynb`（唯一可改逻辑）+ `step.py`（无头执行器）+ `step.md`（说明）+ `out/` + `summary.json`。详见 [12-data-lineage.md](12-data-lineage.md)。

- **两轮制**：可行性轮（P1）→ 需求轮（P2 后，只补 claims-map 驱动的分析）。
- **假设预登记**：`hypothesis` 跑前写，`outcome` 跑后回填。
- **转向协议**：`plan-rN` 四件套，旧 step 标 `superseded_by`，不改历史。
- **追溯**：`24-trace-matrix.md` 把 claim ↔ step ↔ 图连起来；`stale` 是数据变过的信号。

## 任务链与依赖

```
task-audit-data (P1)
  └→ task-feasibility-round (P1)
task-scoping-lit (P0.5)
  └→ task-storyline-converge (P0)
       └→ task-claim-demand (P2)
            ├→ task-targeted-lit (P3)
            └→ task-section-draft (P4)
                 ├→ task-assembly-audit (P5)
                 └→ task-traceability (P5) ─→ task-reporting-checklist-<std> (P5)

task-assembly-audit (P5) ─→ task-review-loop (P6a) ─→ task-typeset (P6b)
                                                                 └→ task-submission (P6c)
```

依赖图与契约顺序一致：`task-typeset` 依赖 `task-review-loop`（先评审后排版）；`task-traceability` 依赖 `task-section-draft`（有 sections 才判孤儿）。

## 最小闭环

```bash
# 1. 安装
python install.py --project <论文目录>

# 2. 清点资产
python skills/papertoolkit/adapters/intake-scan.py --mode data-first --project .

# 3. 生成工单
python skills/papertoolkit/adapters/gen-worklist-track.py --mode data-first --project .

# 4. 做第一个任务（数据盘点）
#    产出 10-data/10-audit.md

# 5. 机检
python tools/verify.py task-audit-data
# 期望：RESULT: PASS (1/1)
```

## 状态语义

| 输出 | 含义 | 怎么办 |
|---|---|---|
| `RESULT: PASS` | 全部断言通过，前置也完成 | 继续 |
| `RESULT: FAIL` | 有断言不通过 | 看失败项，补产物/改数据 |
| `RESULT: BLOCKED` | 断言可能全过，但前置未完成 | 先做前置任务，不是本任务失败 |
| `WAIVED` | 非 CRITICAL 失败被 waiver 豁免 | 检查 `00-admin/08-waivers.md` 是否 5 列齐全 |
| `[形态错]` rc=2 | 用法/契约/路径/schema/空断言/waiver 格式错 | 按提示修形态，不是补内容 |
| `[提示] 工单已过期` | manifest 指纹变了 | 重跑 `gen-worklist-track.py` |

## 附：按阶段的产物清单

| 阶段 | 主要产物 | 落点 |
|---|---|---|
| P1 | 数据盘点 | `10-data/10-audit.md` |
| P1 | 采纳表 | `00-admin/06-adoption.md` |
| P1 | 可行性 step | `analysis/steps/*/` |
| P0.5 | 候选故事线 | `00-admin/06-storyline-options.md` |
| P0 | 计划/骨架/决策 | `00-admin/00-plan.md`、`02-skeleton.md`、`04-decisions.md` |
| P2 | claim 需求单 | `20-lit/20-claims-map.md` |
| P3 | 题录/审计/全文 | `20-lit/22-refs.json`、`25-citation-audit.md`、`fulltext/` |
| P4 | 各节正文 | `30-manuscript/sections/*.md` |
| P5 | 合稿/装配单 | `30-manuscript/full-manuscript.md`、`30-draft-order.json` |
| P5 | 追溯矩阵 | `20-lit/24-trace-matrix.md` |
| P5 | 报告规范 | `40-review/reporting-<std>.md` |
| P6a | 评审环 | `40-review/40-comments.md` 等 |
| P6b | 排版 | `50-typeset/latex/main.tex` |
| P6c | 投稿包 | `60-submission/README.md`、`cover-letter.md` |

详细落盘规则见 [15-storage-rules.md](15-storage-rules.md)。
