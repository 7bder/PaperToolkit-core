# 60 · 术语表

> 阅读顺序 #60 · 每条一句话，括号里是出处文件。

## 核心对象

| 术语 | 含义 | 出处 |
|---|---|---|
| **claim** | 正文里一句可被证据支撑的主张；不是摘要/过渡句/背景陈述 | `references/20-claim-framework.md` |
| **claim_id** | `C-<n>`，claim 的唯一标识 | `contracts/traceability.schema.md` |
| **needs** | 「为了支撑这条 claim，还缺什么证据」；P3 定向检索的唯一输入 | `references/20` |
| **evidence threshold（A/B 级）** | A 级 = 已验真且读过全文；B 级 = 题录+摘要即可 | `references/20` |
| **step** | 一个分析步骤，四件套同目录 | `references/40-analysis-pipeline.md` |
| **step 四件套** | `notebook.ipynb`（逻辑源）、`step.py`（无头执行器）、`step.md`（说明）、`out/` + `summary.json` | `references/40` |
| **manifest** | `analysis/manifest.json`，分析域唯一真源 | `contracts/analysis-manifest.schema.json` |
| **summary_keys** | 可被正文/图表引用的结论数值键；须 ⊆ `summary.json` 且非空 | `contracts/analysis-manifest.schema.json` |
| **summary.json** | step 根下的结论文件（不是 `out/` 里） | `references/00-project-layout.md` |
| **out/** | step 的中间产物目录；下游只读上游 `out/` | `references/40` |
| **source_hash** | 输入内容联合哈希；变化 → stale | `contracts/analysis-manifest.schema.json` |
| **fingerprint** | `(id, source_hash, outcome)` 规范哈希；manifest 整体指纹 | `contracts/analysis-manifest.schema.json` |
| **hypothesis** | 跑前登记的预期 | `references/40` §3 |
| **outcome** | 跑后回填：`confirmed / refuted / exploratory / pending` | `references/40` §3 |
| **superseded_by** | 转向协议：旧 step 指向接替它的新 step | `references/40` §5 |
| **recomputable** | 是否可复算；external 结果必须 `false` | `contracts/analysis-manifest.schema.json` |

## 判据与状态

| 术语 | 含义 | 出处 |
|---|---|---|
| **recompute** | 重跑 step，按 tolerance 比对 `summary.json` | `tools/verify.py` |
| **trace** | 三向追溯矩阵机检：孤儿 claim/引用/产物、external 披露、refuted 硬 FAIL | `tools/verify.py` |
| **orphan** | 孤儿：claim 未落正文 / 引用未被 claim 使用 / step 未被 claim 使用 | `contracts/traceability.schema.md` |
| **stale** | step 的 `source_hash` 或 `outcome` 变，引用其 summary 键的正文/图表须重新核对 | `contracts/traceability.schema.md` |
| **refuted** | 结论被推翻；无 `superseded_by` 且仍被正文引用 → 硬 FAIL | `references/40` §3 |
| **waiver** | 豁免台账；5 列，CRITICAL 三类不可豁免 | `contracts/waivers.schema.md` |
| **CRITICAL** | 不可豁免的断言类型：`run` / `recompute` / `trace` | `tools/verify.py` |
| **FAIL / BLOCKED** | FAIL = 断言不通过；BLOCKED = 前置未完成 | `contracts/worklist.schema.md` |
| **形态错（rc=2）** | 用法/契约/路径/schema/空断言/waiver 格式错 | `tools/verify.py` |
| **count_distinct** | 表格指定列去重数下限，防复制凑数 | `contracts/verify-manifest.schema.json` |
| **per_dir** | `globs` 的逐目录语义：每个命中目录都要含齐全部文件 | `references/40` §8.0 |
| **depends_on** | 任务前置；未完成则 BLOCKED | `references/40` §8.0b |

## 配置与扩展

| 术语 | 含义 | 出处 |
|---|---|---|
| **profile** | 领域档；`extends` 只写差异 | `profiles/*.yaml`、`references/70-profiles.md` |
| **extends** | 继承父档；dict 递归、`axes` 列表替换、back_matter/fragments/assertion_floor 追加 | `references/70` §2 |
| **axes** | 四轴：`paper_type` / `evidence_form` / `publisher` / `language` / `reporting` | `profiles/00-base-empirical.yaml` |
| **evidence_policy** | 学科差异的声明式政策（如 `causal_wording: guarded`） | `profiles/00-base-empirical.yaml` |
| **assertion_floor** | 领域无关的断言下限；`floor: true` 任务追加 | `references/70` §2 |
| **fragment** | static 碎片（引用制/报告规范等），`static/manifest.yaml` 登记 | `static/manifest.yaml` |
| **mode** | 入口模式：data-first / analysis-first / manuscript-first / idea-first / multi-paper / inherited | `modes/`、`references/00` |
| **prelude / main stage** | 前导段（P1→P0）与主干段（P2→P6c） | `contracts/stage-map.yaml` |
| **gate** | 人工闸门 G1–G28 | `design/DESIGN-new-project-v2.md` §8.1 |
| **adoption 三态** | `verified / external / gap`；`pending` 是待裁定 | `contracts/adoption.schema.md` |
| **external** | 已登记但不可复算；不得当 direct-data | `contracts/analysis-manifest.schema.json` |
| **derived view** | 派生视图（adoption / trace matrix / worklist / full-manuscript / tex），不手改 | `references/00` N7 |
| **release surface** | 发布面；`MANIFEST.in` 是唯一真源 | `MANIFEST.in` |
| **worklist** | 工单；派生视图，状态由落盘推导 | `contracts/worklist.schema.md` |
| **taskgraph** | `build/taskgraph.json`，生成器中间态 | `adapters/gen-worklist-track.py` |

## 缩写

| 缩写 | 含义 |
|---|---|
| P1 / P0.5 / P0 | 前导段：数据盘点 / 定位文献 / 故事线收敛 |
| P2–P6c | 主干段：claim / 定向文献 / 撰写 / 合稿 / 评审 / 排版 / 投稿 |
| A1–A5 | 分析里程碑：清洗 / 事件特征 / 指标 / 建模 / 图表集成 |
| G1–G28 | 人工闸门编号 |
| D-N | `CHANGELOG.md` 的决策记录编号 |
