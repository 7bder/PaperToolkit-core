# 20 · 起点：从「你手上有什么」开始

> 阅读顺序 #20 · 论文不是从「成熟 idea」开始，而是从「你手上有什么」开始。

## 先给结论

- 官方设计有 **6 个 mode**。
- 当前**只有 1 个能跑**：`data-first`。
- 加上「啥都没有」的**前置空白态**，实际会遇到 **7 种起点情况**；第 7 种不是 mode，不能生成工单。

## 起点判定（G1 之前）

```text
你手上有数据吗？
├─ 有 ──→ 有明确问题/成熟 idea 吗？
│         ├─ 有 ──→ data-first（idea 作为 hypothesis 预登记）
│         └─ 没有 → data-first（先看数据能支撑什么）
├─ 没有，但有分析结论 + 部分数据 ──→ analysis-first ⏳
├─ 没有，但有手稿 + 资料 ──────────→ manuscript-first ⏳
├─ 没有，但有一个明确问题 ──────────→ idea-first ⏳
├─ 有多组数据要拆多篇 ─────────────→ multi-paper ⏳
├─ 拆分已定，只执行单篇 ───────────→ inherited ⏳
└─ 什么都没有 ─────────────────────→ 无 mode：先做人工 discovery
```

## 7 种起点情况

| # | 情况 | mode | 前导段 | 当前状态 | 今天能不能跑 |
|---|---|---|---|---|---|
| 1 | 有数据（含成熟 idea） | `data-first` | P1 盘点 → 可行性轮 → P0.5 scoping → P0 收敛 | ✅ | 能 |
| 2 | 有结论 + 部分数据 | `analysis-first` | 结论登记 → step 回填复算 → claim 采纳 | ⏳ | 不能 |
| 3 | 有手稿 + 资料 | `manuscript-first` | 逆向重建五步 | ⏳ | 不能 |
| 4 | 有问题、没数据 | `idea-first` | P0 研究问题 + 数据收集计划 | ⏳ | 不能 |
| 5 | 多组数据拆多篇 | `multi-paper` | P-1 资产盘点 + 拆篇 | ⏳ | 不能 |
| 6 | 拆分已定，单篇执行 | `inherited` | 跳过发现，逐值核对 | ⏳ | 不能 |
| 0 | 啥都没有 | 无 mode | 人工 discovery | ❌ | 不生成工单 |

> 6 个 mode + 1 个空白态 = 7 种起点情况。`data-first` 同时覆盖「只有数据」和「数据 + 成熟 idea」两种子情况，见下一节。

## 步骤矩阵：哪些复用、哪些单独造

### 示意图

```mermaid
flowchart TB
  subgraph E[7 种起点]
    D["data-first<br/>有数据（含成熟 idea）"]
    A["analysis-first<br/>结论 + 部分数据"]
    M["manuscript-first<br/>手稿 + 资料"]
    I["idea-first<br/>有问题、没数据"]
    MP["multi-paper<br/>多组数据拆多篇"]
    IN["inherited<br/>拆分已定"]
    B["空白态<br/>啥都没有"]
  end

  D --> DP["P1 盘点 → 可行性轮 → P0.5 scoping → P0 收敛"]
  A --> AP["P1' 结论登记 → step 回填复算 → claim 采纳"]
  M --> MPRE["P0' 逆向重建<br/>收编 → 逆向 claims → 文献验真 → 图源审计 → 数值抽检"]
  I --> IP["P0 研究问题 + 数据收集计划"]
  MP --> MPP["P-1 资产盘点 → 故事线发现 → 拆篇"]
  IN --> INP["跳过发现，逐值核对"]
  B --> BP["人工 discovery"]

  DP --> T
  AP --> T
  MPRE --> T
  INP --> T
  IP -. 数据到位后接 data-first .-> D
  MPP -. 每篇接 inherited/data-first .-> IN
  BP -. 形成问题/拿到数据 .-> D
  BP -. 形成问题 .-> I

  subgraph T[共享主干（所有 mode 复用）]
    P2["P2 claim 需求单"] --> P3["P3 定向文献"] --> P4["P4 逐节撰写"] --> P5["P5 合稿/追溯/报告规范"] --> P6a["P6a 评审"] --> P6b["P6b 排版"] --> P6c["P6c 投稿包"]
  end
```

### 复用清单（已有）

| 部分 | 任务/工具 | 说明 |
|---|---|---|
| 共享主干 P2–P6c | `task-claim-demand`、`task-targeted-lit`、`task-section-draft`、`task-assembly-audit`、`task-traceability`、`task-reporting-checklist`、`task-review-loop`、`task-typeset`、`task-submission` | 9 个任务已在 `assets/tasks/`；所有 mode 汇入 P2 后共用 |
| data-first 前导 | `task-audit-data`、`task-feasibility-round`、`task-scoping-lit`、`task-storyline-converge` | 4 个任务已实现 |
| 工具 | `verify`、`refs-gate`、`new-step`、`trace-build`、`assemble-draft`、`consistency-check`、`typeset-latex`、`review-pair`、`intake-scan`、`gen-worklist-track` | 工具与契约共用；mode 只改 yaml 与任务 |
| 契约 | `contracts/` 12 件 | 所有 mode 共用 |

### 需单独造清单（设计态）

| 起点 | 需新增 mode | 需新增任务（建议 id） | 备注 |
|---|---|---|---|
| analysis-first | `modes/analysis-first.yaml` | `task-conclusions-inventory`、`task-step-backfill`、`task-claim-adoption` | 复算核对必须排在 P3 定向文献之前 |
| manuscript-first | `modes/manuscript-first.yaml` | `task-manuscript-intake`、`task-reverse-claims-map`、`task-verify-existing-refs`、`task-figure-source-audit`、`task-numeric-sample-audit`、`task-ms-gap-worklist` | 逆向抽取、图源审计、数值抽检目前无专用工具，先人工/agent |
| idea-first | `modes/idea-first.yaml` | `task-research-question`、`task-data-collection-plan` | 数据到位后转 data-first，复用其前导 |
| multi-paper | `modes/multi-paper.yaml` | `task-asset-inventory`、`task-storyline-discovery`、`task-paper-split` | 每篇拆出后走 inherited 或 data-first |
| inherited | `modes/inherited.yaml` | `task-value-check` | 跳过发现，复用 P2–P6c |
| 空白态 | 无 | 无 | 人工 discovery；不生成工单 |

### 复用但需改造

| 项 | 现状 | 改造 |
|---|---|---|
| `task-claim-demand` | `depends_on: [task-storyline-converge]`（data-first 专用） | 非 data-first mode 需要把前置改为该 mode 的 claims-map 产出任务，或支持 mode 级 `depends_on` 覆盖 |
| `task-feasibility-round` | 依赖 `task-audit-data`，名字带 feasibility | analysis-first 的 step 回填可复用其断言形态（files + globs(per_dir) + recompute），但需独立任务或参数化 |
| `task-scoping-lit` | data-first 的 P0.5 专用 | analysis-first / manuscript-first 通常跳过 P0.5，直接走 P3；不要强行复用 |
| `task-audit-data` | data-first 的 P1 专用 | manuscript-first / analysis-first 有自己的收编/登记任务，不复用 |

## 多个条件同时满足怎么办

不是 agent 自动分类，而是 **G1 由人拍板**。例如：

- 有数据 + 也有手稿：可以走 `data-first`，也可以走 `manuscript-first`；
- 有数据 + 也有结论：可以走 `data-first` 重新检验，也可以走 `analysis-first` 补文献/补分析；
- 有数据 + 也有明确问题：可以走 `data-first`（从数据出发），也可以走 `idea-first`（先定问题再找数据）。

## data-first 内部细分

| 子情况 | 走法 |
|---|---|
| 数据 only（探索型） | `data-first`；先做 P1 盘点，再看可行性轮能支撑什么 |
| 数据 + 成熟 idea（验证型） | `data-first`；idea 作为 `hypothesis` 预登记，先检验再成 claim |
| 多组数据 | `multi-paper`（未实现）；当前先人工拆篇，再按单篇 `data-first` |

## data-first 完整前导段

```text
P1 数据盘点 → 可行性轮 → P0.5 定位文献（≤30 条）→ P0 故事线收敛（G8）→ 汇入 P2
```

- **为什么先看数据再看故事**：手里有数据时，「能支撑什么形状的问题」先于「讲哪个故事」；否则容易把「补文献」做成「找支持」（确认偏误）。
- **故事线是逐步确定的**：P1 盘点 → 可行性轮给出可支撑的问题形状 → P0.5 看候选故事线的新颖性/证据覆盖 → P0 由人拍板。
- **成熟 idea 不是免检前提**：它作为 `hypothesis` 进可行性轮；跑完回填 `outcome`（confirmed / refuted / exploratory）。

## 其他起点今天怎么办

| 起点 | 现状 | 临时绕过 |
|---|---|---|
| 有结论 + 部分数据 | 无 `analysis-first` | 手工把结论登记进 `00-admin/05-conclusions-inventory.md`，复用 P2 之后；无专用工单 |
| 有手稿 + 资料 | 无 `manuscript-first` | 手工拆 `30-manuscript/sections/` 后从 P4/P5 接入 |
| 有问题、没数据 | 无 `idea-first` | 先按设计自行收集数据；数据到位后回到 `data-first` |
| 多组数据 | 无 `multi-paper` | 先人工拆篇，再按单篇 `data-first` |
| 拆分已定 | 无 `inherited` | 手工逐值核对，从 P2 接入 |
| 啥都没有 | 无 mode | 先做人工 discovery；技能不替代选题 |

## 空项目形态

`install.py --project <dir>` 会生成：

```text
<paper-project>/
├─ AGENTS.md
├─ 00-admin/10-data/20-lit/analysis/figures/30-manuscript/40-review/50-typeset/60-submission/raw/
├─ skills/papertoolkit/     # 技能副本（派生物，勿手改）
└─ tools/verify.py          # 判据件
```

第一次该跑：

```bash
python skills/papertoolkit/adapters/intake-scan.py --mode data-first --project .
python skills/papertoolkit/adapters/gen-worklist-track.py --mode data-first --project .
```

## 资产采纳三态

所有既有资产不享受默认信任，必须落三态之一：

| 态 | 含义 | 义务 |
|---|---|---|
| `verified` | 已登记且可机检/可复算 | 进 `10-data/` + provenance；分析回填 step 契约；文献过验真门 |
| `external` | 已登记但不可复算 | 写 provenance；正文按 external 口径措辞；Limitations 显式声明；不得当 direct-data |
| `gap` | 声称存在但拿不到/对不上 | 编号 G-n 入缺口清单 → 工单派生 → 人回填或裁定放弃 |

`pending` 是生成时的默认值（待人工裁定），不是最终态。`06-adoption.md` 是派生视图，人只改三态/处置两列。

## 诚实标注

- 6 个 mode 里只有 `data-first` 有 yaml（`modes/data-first.yaml`）；另外 5 个没有文件，出现时 rc=1 / 无 mode 可加载。
- 「啥都没有」不在 6 个 mode 内；技能不替你想选题，也不生成工单。
