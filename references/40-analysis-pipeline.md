# 40 · 分析流水线（step 契约 · 双形态 · 假设预登记 · 转向协议）

> 阅读顺序 #40 · 唯一真源是 `analysis/manifest.json`（契约见 `contracts/analysis-manifest.schema.json`）。

## 1. step 单元：同源双形态（Model A：notebook 为源）

| 文件 | 角色 | 硬规则 |
|---|---|---|
| `notebook.ipynb` | **唯一分析逻辑**（人可读可改） | 干净全量运行可复现；无 `input()`、无隐藏状态、无绝对路径；末 cell 写 `summary.json` |
| `step.py` | **无头执行器** | 检查输入 → 无头执行 notebook（优先 `nbclient`，缺失时纯 Python 兜底）→ 校验 `summary.json`；**不含分析逻辑** |
| `step.md` | 说明书 | 目的/输入/输出/参数(含稳健性)/边界/**假设与结局**/claim 映射/复现命令 |
| `out/` + `summary.json` | 产物与结论 | 中间产物落 `out/`；**结论键落 step 根 `summary.json`**（布局契约 `references/00` §1）；键 ⊆ `summary_keys` 且非空 |

**探索态 vs 判据态**：探索态可改任一 cell 后 Run All Below（允许，但结果不填 `outcome`、不当最终）；判据态必须 Restart & Run All 或 `python step.py`，`summary.json` 以这次干净全量运行为准。局部运行依赖内存态，`recompute` 用的是干净全量运行，二者可能不一致。

> **过程与判据必须同目录**（`analysis/steps/<NN>-<kebab>/`），物理上杜绝"notebook 与 output 分离"的接力反模式。

## 2. 里程碑链（从原始数据到成稿）

`A1 清洗与重建 → A2 事件/特征识别 → A3 指标与结构分析 → A4 类型学/建模 → A5 图表集成`

每个里程碑 = 一个或多个 step。**里程碑完成判据**：step 契约齐（inputs hash / params 含稳健性段 / summary_keys 非空 / hypothesis+outcome 回填）+ 图表已登记 `figures/figures.md` + 清洗/敏感性报告可复算。**下游只允许读上游 `out/` 落盘产物，禁止内存态接力。**

## 3. 假设预登记与结局回填

- `hypothesis`：**跑前**登记预期（"我预计 X 是 Y"）；无假设写 `null` 并在 step.md 给理由；
- `outcome`：**跑后**回填 `confirmed / refuted / exploratory / pending`；
- **refuted 与 exploratory 结果不得写成确证结论**；改向必须走转向协议（§5）。
- `outcome: refuted` 且无 `superseded_by` 但 claims 仍被正文引用 → **硬 FAIL**（结论被推翻但正文还在用 = 最危险的静默烂账）。

## 4. 稳健性与主口径

- `params` 必含**稳健性段**：主口径 + 已测替代值（如 `window_min:30, window_tested:[15,30,45,60]`）；
- 这是**硬门**（`new-step` 判 rc=2，F-5）：识别口径为键名以 `_tested` / `_alternatives` / `_alts` 结尾，
  或键名是 `tested` / `alternatives` / `robustness` / `sensitivity`，且值非空。
  确实没有可测替代值时用 `--allow-single-params` 显式跳过——`step.md` 会标注，
  且**稳健性结论不得写入正文**（跳过的是留痕，不是免责）；
- **主口径决策是人工闸门（G2/G5）**：主参数、数据日期/样本日取舍、聚类 k 与类别命名、模型去留 —— agent 只出选项对比与影响面，用户裁定并留痕 `04-decisions.md`；**取舍理由必须写进产物**。

## 5. 转向协议四件套（缺一即受理拒绝）

推翻既定路线时**不改写历史**：新写 `plan-rN-<date>.md`，旧 plan 移 `archive/`。四件套：

1. **评估摘要（用户确认版）**：改了什么 / 内容量与图表量变化 / 对目标刊层级影响 / 主要风险与审稿人可能攻击点；
2. **选项式补强建议**：A/B/C 枚举（各自增量词数、数据可行性、推荐标记），标明"仅供用户决策，**不在本计划执行范围**"；
3. **涉及文件总表 + 逐处改法**：删除/重写/同步范围逐文件列出；
4. **验证步骤清单**：关键词残留全库扫描（列明须消失的词 + 允许例外）、编号连续与悬空引用检查、最终 PDF 人工终校。

受影响资产处置：step 标 `superseded_by`（旧条目保留、`outcome: refuted`）；被砍 notebook 改名 `*_ARCHIVED` 并头部注明；claim 行降级或删除；图件走 `figures.md` supersede 指针。

## 6. 分析方案先行（人工闸门）

动手写代码前先出 `analysis/plan-<round>.md`——RQ ↔ 指标 ↔ 方法 ↔ 数据列 ↔ **预期发现(H)** 的映射表，用户确认后才进 A1。**无方案不开跑**，防"HARKing（边跑边编故事）"。

## 7. 两轮制

可行性轮（P1，回答"能支撑什么形状的问题"）→ 需求轮（P2 之后，`round:"demand"`，只补 claims-map needs 驱动的分析）。需求轮新增 step 同样走完整构建纪律，**不许"顺手补个分析"绕过方案闸门**。
## 8. 任务库与生成器（M4 起，生成器不再硬编码任务）

任务模板是**数据文件**：`assets/tasks/<task-id>.yaml`（一个任务一个文件）。新增/改任务 = 加/改 yaml，
`adapters/gen-worklist-track.py` 不动（扩展点 §9 的兑现）。

```yaml
id: task-audit-data          # 必填，且必须等于文件名（id 即主键）
stage: P1                    # 必填，对应 mode 的 prelude_stages / main_stages
order: 10                    # 同阶段内排序（小的先）
title: 数据盘点：字段/规模/质量/G 缺口/口径
target: 10-data/10-audit.md  # 工单「目标路径」与状态推导依据；缺省取首个断言路径
floor: false                 # true = 追加 profile.assertion_floor（收口任务用）
assertions:                  # 与 tools/verify.py 一一对应；非空（空断言 = 形态错）
  - {type: files, id: A1, paths: ["10-data/10-audit.md"]}
ac: >                        # 验收标准（人话），进工单明细
  字段字典、规模、时间跨度……
```

选任务：`stage ∈ mode.(prelude_stages + main_stages)` **或** `id ∈ mode.backfill_tasks`；
排序 `(阶段序号, order, id)` —— 同输入同序。

### 8.1 两条动态展开（M4 新增）

| 写法 | 生成期展开 | 为什么 |
|---|---|---|
| `{type: recompute, id: A4, from_manifest: true, tolerance: 1e-6}` | 逐 step 一条 `{"type":"recompute","id":"A4-<step>","recompute":{"step_id":…,"keys":[…],"tolerance":…}}` | 分析任务不能只查「文件在不在」；step id 只有 manifest 知道，写死在 yaml 里必腐烂 |
| `floor: true` | 追加 `profile.assertion_floor`，断言 id 记 `F1..Fn` | 断言下限属**领域档**，不属某个任务；放在收口任务上才不误伤早期阶段 |

`from_manifest` 在 manifest 缺失或无 summary_keys 时不发射该断言并告警（`[warn]`），
不静默造一条假绿断言。

### 8.0 逐目录校验（`per_dir: true`，F-7）

```yaml
- {type: globs, id: A2, per_dir: true, min: 1,
   patterns: ["analysis/steps/*/step.py", "analysis/steps/*/step.md",
              "analysis/steps/*/notebook.ipynb", "analysis/steps/*/summary.json"]}
```

语义：各 pattern 须共用同一段目录模式（最后一段是纯文件名，不含通配），`min` = **目录数**下限，
每个命中目录**各自**含齐全部文件且非空。默认（不带 `per_dir`）按总命中数判定 ——
三个 pattern × `min: 3` 会被**一个** step 的三件文件蒙过，故分析域一律用 `per_dir`。

### 8.0b 前置依赖（`depends_on`，F-6）

```yaml
id: task-traceability
depends_on: [task-claim-demand]
```

- 依赖必须是任务库内真实 id（打错 → 生成器 rc=1，不留「永远不阻塞的前置」）；不得自依赖。
- 工单 `状态` 变 `blocked`、明细行标「未完成：…」；`verify.py` 打 `[blocked]` 并以
  `RESULT: BLOCKED`（rc=1）收尾 —— **前置未完成时本任务即便断言全过也不算完成**。
- 只按**结构化断言**（`files` / `json_files` / `globs` / `absent_paths`）判前置完成度，
  不触发前置的 `run` / `recompute` / `trace`（避免判一个任务就把全链重跑一遍）。

### 8.2 profile 生效的三处（改 profile → 产物必变）

| profile 键 | 落点 |
|---|---|
| `assertion_floor` | `floor: true` 任务的断言（进 `verify-manifest.json`） |
| `evidence_policy`（为真/`guarded` 的键） | 工单头「档位约束」行 + `build/taskgraph.json` 的 `policies` |
| `fragments` | 工单头「引用碎片」行（P4/P6 按此注入写法约定） |

## 9. step 生成器（`adapters/new-step.py`）

```bash
python adapters/new-step.py --id 01-clean --round feasibility --project . \
    --summary-key n_rows --summary-key wait_mean \
    --input raw/survey.csv:raw --params window_min=30 --claim C-1 \
    --hypothesis "预计 n_rows ≈ 556" --kernel-name python3 --timeout 600
```

一次生成四件套 + 登记 `analysis/manifest.json`（`schema: 2`，`outcome: pending`，
`source_hash` = 各输入内容哈希的联合哈希，`fingerprint` = (id, source_hash, outcome) 规范序列哈希）。

两条**硬拒绝**（不是提醒）：

1. **无方案不开跑**：`analysis/plan-<round>.md` 不在盘即 rc=1。确需先搭骨架用
   `--allow-missing-plan`（显式留痕）。
2. **骨架默认红**：生成的 `notebook.ipynb` 里 `compute()` 抛 `NotImplementedError` ——
   **不产出占位数字**，`recompute` 断言因此先红后绿。任何「先填个 0 让它绿」的做法都会在
   复算比对里暴露（改一个数即 FAIL）。

`outcome` 由**作者**跑完回填，**用命令回填**（F-3，不再手写 sha256）：

```bash
python adapters/new-step.py --id 01-clean --set-outcome confirmed --project .
python adapters/new-step.py --id 01-clean --set-outcome refuted --superseded-by 05-v2 --project .
python adapters/new-step.py --rehash --project .     # 输入换了文件才需要
```

`--set-outcome` 与本命令共用同一指纹算法（`(id, source_hash, outcome)` 规范序列），
回填后 `fingerprint` 随之变化 →
追溯矩阵会把引用该 step 的行标 `stale`，迫使正文重新核对（§3）。

## 10. 追溯矩阵（`tools/trace-build.py`）

```bash
python tools/trace-build.py --project .            # 生成/刷新 20-lit/24-trace-matrix.md
python tools/trace-build.py --project . --check    # 字节回归（机器列漂移即 rc=1）
```

生成源四件：`20-lit/20-claims-map.md` + `analysis/manifest.json` + `figures/figures.md` +
`30-manuscript/sections/*.md`。列序与判据见 `contracts/traceability.schema.md`。

四条口径（M4/M6 实测踩过的坑）：

1. **正文落位**靠 `sections/*.md` 里的 `C-<n>` 标记；没标记 = 该 claim 未落位 → 矩阵
   `状态=orphan`，`trace` 断言直接判孤儿（`verify.py` 已把 orphan 行计入孤儿总数）；
2. **证据列**须写 `refs:<id>` / `direct-data:<path>` / `external:<provenance>`；不带前缀时，
   只有当每个 token 都是 `22-refs.json` 里的已知 id 才自动补 `refs:`，否则保持原文并告警
   （猜成引用会让孤儿引用判定失真）；
3. **过期信号**（F-4）：工单头与 `tools/verify-manifest.json` 都记 `manifest` 指纹；`verify.py`
   每次比对，不一致即打「工单已过期」。新增 step 或回填 outcome 后**必须**重跑 `gen-worklist-track`，
   否则 `recompute` 断言查的是旧 step 集合（表现为「断言数莫名比 step 少」）；
4. **`figures/figures.md` 格式**：任意 Markdown 表，行内同时出现 `Fig.<n>`/`Table.<n>` 与
   `C-<n>` 即建立映射，例如

```markdown
| id | 类型 | claims | 文件 |
|---|---|---|---|
| Fig.1 | figure | C-1, C-2 | figures/data/fig1.pdf |
```

合并与状态（对应契约 §5）：人只改 `边界` / `状态`（`ok` / `downgraded`）；`判据级别` 由
claims-map 的证据门限派生（要改就改 claims-map，单一真源）；`orphan` / `stale` 是机器判定，
问题修好后必须能自动回落（不被人工 `ok` 粘住）。
