# CHANGELOG — 决策记录（唯一出处）

> 本文件是 PaperToolkit 全部"为什么"的唯一权威载体。不改历史：废止的决策标 `[SUPERSEDED]` 并保留，不删除。
> 记录格式：`D-N | 日期 | 决策 | 理由 | 影响面`。

---

## v0.1.0-mvp（2026-10-17）

MVP 目标：以**工单轨（无 orchd 引擎）**跑通一篇 data-first 论文的最小闭环。为换取"能跑通"，本版**主动裁剪**下列设计件（见 D-2）。

### D-1 采用"工单轨最小闭环"作为首个可运行版本

- **决策**：v0.1.0-mvp 只实现无引擎的工单轨；`adapters/gen-worklist-track.py` 生成 `worklist-tasks.md`，`tools/verify.py` 手动/钩子触发。orchd 引擎轨延后。
- **理由**：设计 §2.2 承诺"没有 orchd 也能全程走完"；验证技能价值的最短路径是工单轨。用户裁定（2026-10-17）。
- **影响面**：`adapters/` 首批只 2 件；`contracts/` 首批只 3 件。

### D-2 MVP 裁剪范围（相对 DESIGN v2 全量）

- **决策**：首批**不建** —— 9 档 profile（只留 `00-base-empirical.yaml`）、docx 后端、refs-gate/style-check/consistency 判据、评审环、adoption/traceability/stage-map 三契约、5/6 个守卫。
- **理由**：MVP 验收锚是"能对一篇真实论文生成任务清单 → 逐任务产出 → `verify.py` PASS"；其余件不阻塞该锚。
- **影响面**：MVP 文件数由全量 ~82 收敛到 ~22；后续按 D3–D9 增量补齐。

### D-3 契约形态随载体（assets 对齐 contracts）

- **决策**：数据型契约用 `.schema.json`（analysis-manifest / verify-manifest），文档型契约用 `.schema.md`（worklist / adoption / traceability）。字段名在 MVP 即冻结（§13 风险表："contracts 六 schema 在 D1 就冻结字段名"）。
- **理由**：生成器按契约形态填充，跨形态转换是 bug 源；见 `design/20-assets-static-spec.md`。
- **影响面**：`contracts/` 三种扩展名并存；`assets/` 模板形态随之。

### D-4 verify 断言 schema 版本头硬校验

- **决策**：`verify-manifest.json` 必须带 `"schema": 2`；`tools/verify.py` 拒绝旧版本 manifest 静默通过（须显式迁移）。空断言数组 = 形态错（rc=2）。
- **理由**：防"契约演进后判据装瞎"（设计 §6.4）。
- **影响面**：`tools/verify.py` 入口校验；`assets/verify-manifest.template.json` 带头字段。
### D-5 安装形态：发布面 vendor 到论文仓 `skills/papertoolkit/`

- **决策**：`install.py --project` 把整个发布面复制到 `<paper>/skills/papertoolkit/`，并把 `verify.py` 放 `<paper>/tools/`。论文仓自足，命令全用相对路径，不再跨目录。
- **理由**：解决"技能仓与论文仓分离"的操作不便（用户 2026-10-17 提出）；先例：`paper_V2G` 的 `skills/` 子目录。技能仓仍是唯一真源，项目副本为派生物。
- **影响面**：`install.py` 重写（vendor 全发布面 + 反馈箱 + AGENTS.md）；论文仓新增 `skills/` 域。

### D-6 回流收件箱 `<paper>/00-admin/99-skill-feedback.md`

- **决策**：论文仓遇技能问题就地记一条（含**最小复现** + 临时绕过），阶段收口时由 agent 消化 → 技能仓改 + 本文件记 D-N。
- **理由**：跨会话防丢；"最小复现"保证反馈准确；"临时绕过"保证反馈不阻塞论文。
- **影响面**：`install.py` 生成模板；铁律——只描述问题，不改 `skills/papertoolkit/` 副本。
### D-7 分析 step 结构与模板推迟到 D3（用生成器而非静态模板）

- **决策**：MVP **不预置** `analysis/steps/` 结构，也不建静态 step 模板（`step.py`/`notebook.ipynb`/`step.md` 空壳）；改由 D3 提供 `adapters/new-step.py` 生成器，一键生成合规 step 骨架。
- **理由**：静态模板与 `analysis-manifest.schema.json` 耦合 → schema 演进即腐烂；散落各论文仓无法集中更新（且属派生物）；D3 未验证 step 形态前属过早固化；架构原则是"**生成**"而非"复制模板"。过渡期靠 `references/40-analysis-pipeline.md`（已含 step 四件套 + 硬规则）。
- **影响面**：`install.py` 骨架不含 `steps/` 与 step 模板；D3 新增 `new-step.py`；**不新建静态模板文件**。

### D-8 Wave 0：契约补齐与一本账对齐（2026-11-27）

- **决策**：新增 `contracts/stage-map.yaml`、`contracts/adoption.schema.md`、`contracts/traceability.schema.md`；`static/manifest.yaml` 建空库；`10-doc-refs.py` 对 `static/` 缺失、L0 契约缺失、开发层进入 `MANIFEST.in` 判红；README/SKILL 能力表同步为 6 契约、`verify.py` 7 类断言。
- **理由**：`references/00` 已把 `stage-map.yaml` 当阶段号唯一真源但文件缺失；MVP 文档仍写 3 契约/1 判据，与磁盘能力漂移；`10-doc-refs.py` 原先在 `static/` 缺失时静默跳过，PASS 不代表一致。
- **影响面**：契约 3→6；发布面 +3；`D-2` 的“3 契约 / 1 判据”由本条更新，不删除历史。

### D-9 M1：判据基座硬化（2026-11-27）

- **决策**：`verify.py` 的 `recompute` 改为“重跑前取基线 → 重跑 → 按 tolerance 比对数值”；`trace` 实现孤儿 claim/ref/product、external 披露、refuted 硬 FAIL；`globs` 只计文件；所有路径断言拒绝绝对路径与 `..`；`waiver` 对 `run/recompute/trace` 三类 CRITICAL 断言拒受理（rc=2）。新增 `scripts/guards/25-layering.py` 与 `30-verify-selftest.py`。
- **理由**：旧 `recompute` 只查键存在、`trace` 只数 `orphan` 字样、waiver 可豁免任意 FAIL —— 判据会“装瞎”。M1 的目标是让每条断言都有正反控制，且 CRITICAL 不可降级。
- **影响面**：`tools/verify.py` 语义收紧（既有 manifest 可能由 PASS 变 FAIL，属预期）；新增 2 个守卫；README/SKILL 守卫数 1→3；M2 文献验真可在硬判据上开跑。

### D-10 M2：文献验真闭环（2026-11-27）

- **决策**：新增 `tools/refs-gate.py`，移植 V1 `35-refs-gate.py` 的四索引（OpenAlex/Crossref/Semantic Scholar/arXiv）、四态（verified/id_mismatch/suspected/unresolvable）与反伪造偏置；新增 `references/31-literature-endpoints.md`；`modes/data-first.yaml` 增加 `scoping_quota: 30`，`--round scoping` 超限 rc=1。
- **理由**：`references/30` 的六段流水线此前只有文档没有机检件；scoping ≤30 只是文字配额，无法硬拦“库存病”。
- **影响面**：`tools/` 新增 1 件（L2）；`references/` 新增 31；`data-first` mode 新增配额键；M2 可在离线 selftest 下验证四态，不依赖网络。

### D-11 M3：合稿与 LaTeX 排版（2026-11-27）

- **决策**：新增 `tools/assemble-draft.py`（order.json 契约 → 单一 draft，含作者确认项上收、术语归一、首行 H1 去重、`--check`、`--fail-on-todo`）、`tools/consistency-check.py`（引用↔文献表 / 图表编号↔提及 / 术语三类硬判据 + `--citation-style numeric|author-year`）、`adapters/typeset-latex.py`（md→tex，`% GENERATED` 标头、`--check`、`--verify` 结构回读）、`references/50-draft-to-typeset.md`、`assets/draft-order.template.json`。
- **理由**：M0–M2 已有判据与文献验真，但「合稿 → 排版」是空的，`md 单一真源`只是一句口号；V1 的 `72-assemble-draft`/`45-consistency-check` 已实证，移植成本低于重写。
- **取舍**：① 引用键只在给 `--refs-json` 且条目自带 `key` 时转换，否则保留 `[n]` 字面——**不编造引用键**；② `\author{}` 留空 + TODO——**不编造作者信息**；③ 文献表/图源/表体只出 TODO——**不编造内容**；④ 标题默认去手写编号（LaTeX 自动编号），`--keep-heading-numbers` 保留；⑤ `## References` 与 `## 待确认项` 不进正文，转注释，内部清单不得印进 PDF。
- **影响面**：`tools/` +2、`adapters/` +1、`references/` +50、`assets/` +1；README/SKILL 能力表 +3 行；M3 收口后 M4 可让生成器为分析任务发射 `recompute/trace`。
### D-12 M4：分析 step 与生成器（2026-11-27）

- **决策**：
  1. 任务模板从生成器硬编码搬到 `assets/tasks/*.yaml`（一个任务一个文件，`id` 即主键＝文件名）；新增任务只加文件，生成器不动。
  2. `gen-worklist-track.py` 重写选任务逻辑：`stage ∈ mode(prelude+main)` 或 `id ∈ backfill_tasks`，排序 `(阶段序号, order, id)`；新增 `recompute{from_manifest}` 生成期展开、`floor: true` 追加 `profile.assertion_floor`（id 记 `F1..Fn`）；工单头落 `档位约束`（evidence_policy 真值键）与 `引用碎片`（fragments），`状态` 由「目标路径是否落盘」推导。
  3. 新增 `adapters/new-step.py`：生成 step 四件套骨架并登记 manifest（schema 2、`outcome: pending`、`source_hash`＝输入联合哈希、`fingerprint`＝(id, source_hash, outcome) 规范哈希）；两条硬拒绝——缺 `analysis/plan-<round>.md` 即 rc=1（`--allow-missing-plan` 可显式跳过）；`compute()` 抛 `NotImplementedError`，**骨架不产出占位数字**。
  4. 新增 `tools/trace-build.py`：从 claims-map + manifest + figures.md + sections 生成 `20-lit/24-trace-matrix.md`；机器列（正文位置/证据/step/summary 键/图表/判据级别）重算，人工列（边界/状态）按 claim_id 合并保留；`orphan`/`stale` 属机器判定，不被人工 `ok` 粘住；`--check` 字节回归，默认不写日期。
  5. `verify.py::_assert_trace` 语义**收紧**：`状态=orphan` 的行计入孤儿总数（此前只查「claims-map 的 claim 是否出现在矩阵」，claim 不落正文也能过）。
- **理由**：M1–M3 的判据都在「文件在不在」层面；分析域真正的判据是「这句结论能不能复算、有没有落位」。任务库外置是设计 §9「加一域＝加一文件」的兑现点，硬编码 `TASK_LIBRARY` 曾使该承诺失真。
- **实测断点（都已修）**：① `step.py` 参数注入用 JSON 字面量 `true/false` 直接进 Python 源码 → `NameError`，改 `pprint.pformat`；② `summary.json` 一度写在 `out/` 内，与布局契约（step 根）和 `verify._find_summary` 口径不一致，统一到 step 根；③ 任务 yaml 里 `trace:` 嵌套映射被模板写成带引号字符串 → `verify` 报 `'str' object has no attribute 'get'`。
- **影响面**：`assets/tasks/` 新增 12 个任务模板；`assets/` 结构变化；`adapters/` +1 重写 1；`tools/` +1、`verify.py` 语义收紧（含 `orphan` 行的旧矩阵会由 PASS 变 FAIL，属预期）；`references/40` 增 §8–§10；`contracts/traceability.schema.md` 与 `worklist.schema.md` 同步；M5 具备在真实项目跑工单轨的条件。

### D-13 M5：5-revision 真实项目回放（P1 → P2）（2026-11-27）

- **决策**：以 `5-revision-2026.07.13`（data-first × 工单轨）做首次真实回放，只跑 P1→P0.5→P0，**P2 不代做**；
  回放中暴露的问题一律先记该项目的 `00-admin/99-skill-feedback.md`（F-1…F-7），**本轮只修不改变行为的缺陷**。
- **回放结果**：安装→工单（12 任务 / 23 断言，recompute 1、trace 1）→ 4 个任务 PASS
  （`task-audit-data` 1/1、`task-feasibility-round` 4/4 含 recompute 7 键、`task-scoping-lit` 2/2、`task-storyline-converge` 2/2）。
  数据事实：2022 N=556 / 2026 N=174 / 合并 730、0 缺失、4 级方案份额 29.0/28.1/28.5/14.4%。
- **本轮修复**：`install.py` 模板把技能仓路径写成旧名 `skills\PaperToolkit`（4 处）→ 改为 `skills\V2-PaperToolkit`（F-1）。
- **本轮新增**（回放中确有阻塞才加）：`new-step.py --run` 覆盖复现命令——真实项目的解释器常是 conda 环境
  （`C:/anaconda3/envs/data/python.exe`），默认 `python` 无 pandas，不加此参数则 recompute 无法执行。
- **登记未修（M6 backlog，均已在论文仓 F-2…F-7 留最小复现）**：install 无版本/过期信号；缺 outcome 回填 + 指纹重算命令；
  改 manifest 后工单无「需重跑」提示；`new-step` 不校验 params 稳健性段；任务模板缺 `depends_on`；
  `globs` 按总命中数判定而非逐 step 校验四件套。
- **影响面**：`install.py` 模板文本（新装生效，存量项目需手改 AGENTS.md）；`new-step.py` 增 1 个可选参数；
  技能仓其余部分未动——回放不夹带重构。

### D-14 M6：回放缺口闭环（判据 + 反馈环）（2026-11-27）

- **决策**：M5 回放暴露的 F-2…F-7 一并闭环，顺序按「判据在前、反馈环在后」：
  F-7 逐目录校验 → F-5 参数稳健性硬门 → F-6 前置依赖 → F-3 结局回填 → F-2 副本过期检测 → F-4 工单新鲜度。
- **判据（F-7）**：`globs` 增 `per_dir`（可选开关，默认关）。开启后各 pattern 须共用同一段目录模式，
  `min` 改为**目录数**下限，每个命中目录**各自**含齐全部文件且非空；旧「总命中数」语义保留（对照用例
  `task-glob-total-blind` 证明它会被一个 step 蒙过）。分析任务模板 `task-feasibility-round` 的 A2 改用 `per_dir`。
- **判据（F-6）**：`verify-manifest` 任务项增 `depends_on`；`verify.py` 只按前置的**结构化断言**
  （files/json_files/globs/absent_paths）判完成度，未完成即 `RESULT: BLOCKED`（rc=1）——
  前置没做完时本任务即便断言全过也不算完成。工单新增「前置」列与 `blocked` 状态，与判据同口径。
- **生成（F-5）**：`new-step` 把 references/40 §4 的稳健性段变成硬门（缺已测替代值 → rc=2），
  识别 `*_tested` / `*_alternatives` / `*_alts` 与 `tested`/`alternatives`/`robustness`/`sensitivity`；
  `--allow-single-params` 可显式跳过，但 `step.md` 与 stdout 都会留痕「稳健性结论不得写入正文」。
  参数表由结构化配对生成（主口径行自动带出对应替代值），不再一律 `TODO`。
- **生成（F-3）**：`new-step --set-outcome <outcome> [--superseded-by <step>]` 与 `--rehash`
  成为 manifest 的唯一写入口（指纹永不由人手写）；非法 outcome rc=2、未知 step rc=1；
  refuted 无 superseded_by 时给 warn（正文仍引用会被 trace 硬 FAIL）。
- **反馈环（F-2）**：`install.py --project . --check` 写并读 `skills/papertoolkit/.install-meta.json`
  （版本 + 逐文件 sha256），三类漂移分开报：副本被改 / 技能仓已更新 / 文件增减；
  rc=0 一致、1 漂移、2 未装或旧版无元数据。`build/`（`gen-worklist-track` 的运行期产物）不计漂移。
- **反馈环（F-4）**：工单头与 `tools/verify-manifest.json` 记 `manifest_fingerprint` + `analysis_steps`；
  `verify.py` 每次比对当前 `analysis/manifest.json` 指纹，不一致打「工单已过期」提示（**不改退出码**，
  因为过期是流程问题不是判据失败）。
- **契约同步（schema 仍为 2，纯增量）**：`contracts/verify-manifest.schema.json` 增
  `manifest_fingerprint` / `analysis_steps` / `depends_on` / `per_dir`；`contracts/worklist.schema.md`
  增「前置」列、`blocked` 状态与新鲜度条款；`references/40` 增 §8.0 / §8.0b 与 §9、§10 的命令化写法。
- **不做**：不加新断言类型（`per_dir` 是 `globs` 的开关）；不把前置检查做成「自动跑前置」；
  不做 docx / 评审环 / orchd（M7）。
- **影响面**：`tools/verify.py`（per_dir / blocked / 过期提示）、`adapters/gen-worklist-track.py`
  （depends_on / 前置列 / manifest 指纹）、`adapters/new-step.py`（稳健性门 / 三参数 / 参数表）、
  `install.py`（`--check` + 元数据）；12 个任务模板中 9 个新增 `depends_on`，1 个改用 `per_dir`。
  既有项目升级后 `task-traceability` 等下游任务会由「FAIL」变「BLOCKED」，属预期。

### D-15 M7a：评审环（评审 → 裁定 → 返修 → 收敛）（2026-11-27）

- **决策**：评审环按 Design §7.4 落地为**四载体 + 一台机检**，不引入评审引擎、不做自动返修：
  `40-comments.md`（意见表）→ 作者裁定（G22）→ `42-round-plan-r<N>`（同轮计划）→
  `41-response-to-review.md`（返修配对）→ `43-round-summary.md`（跨轮盘点）；
  机检 `tools/review-pair.py` 负责 P-1…P-9 与收敛判定，**只读**产物（`--report` 除外）。
- **判据设计要点**：
  1. `locate` 写「全文/通篇」判 rc=2 —— 无法核验是否修好的意见等于没提；
  2. `reject` 必写理由、`defer` 理由须含 `→R<n>` —— 否则意见静默失踪；
  3. 返修表 `id` 必须在意见表 —— 孤儿返修行 = 未授权改动（改了没人要求改的东西）；
  4. `verified` 必须有复验锚（稿内位置/判据命令/复算产物），否则「修好了」不可核；
  5. 同轮评审人 < `--min-reviewers`（默认 2）判 FAIL：异构是硬要求，不是建议；
  6. 收敛 = **连续两轮**新增 CRITICAL/MAJOR 为 0；轮次由 `42-round-plan-r<N>-*.md` 的存在定义
     （没有返修计划的轮次不算一轮）；`--require-converged` 作投稿前硬门，日常轮次不加；
  7. `minor_ratio > 0.8` 且意见 ≥5 条 → 告警「疑似刷 MINOR 凑轮次」。
- **六层检查面**（L1 论证链 / L2 claim–证据 / L3 新颖性 / L4 语言 / L5 图表 / L6 表征与统计完整性）
  作为 `layer` 列强制归层，`--report` 统计覆盖；`--require-layers 6` 用于投稿前全层自审。
- **真实回放**：5-revision 的 Editor + Reviewer 3/4/5/6 五份 docx → 原文逐字存 `40-review/raw/`，
  合并 30 条意见（CRITICAL 1 / MAJOR 20 / MINOR 9；L1/L2/L3/L5/L6，L4 留待作者决定是否补）；
  `verdict` 一律 `pending`（agent 不代裁），`review-pair` 判 P-2 红——**正确红**；
  另在同构临时项目上跑绿灯路径（30 意见 + 30 返修 + 三轮计划）→ `PASS（已收敛）`，收敛点 R3。
- **顺带修复**：`verify.py` 的 `run` 断言失败时只回传 stderr，工具把结论打到 stdout 时失败原因为空
  （`review-pair` 的 `RESULT: FAIL (1 项)` 因此不可见）；改为 stderr 优先、否则取 stdout 末行，
  守卫新增 `task-run-fail-stdout` 反向用例。
- **契约**：新增 `contracts/review-loop.schema.md`（L0 第 7 件），`10-doc-refs.py` 的 L0 清单同步；
  `references/60-review-loop.md` 为运行手册；`references/00` 的 `40-review/` 布局同步。
- **不做**：不做自动改稿；不做「同一模型自审自稿」的伪多评审人；不做评审意见的自动分级（级别由 agent
  初判、作者复核，收敛只依赖作者确认后的级别）。
- **影响面**：`tools/` 新增 1 件；`contracts/` +1（7 件）；`assets/tasks/task-review-loop.yaml`
  断言升级（files + globs + run `--require-converged`）；`verify.py` run 断言输出口径；
  README/SKILL/ROADMAP 同步（M7 拆为 M7a ✅ / M7b NEXT / M7c PLANNED，orchd 归 M8 backlog）。

### D-16 M7b：领域档与碎片库（10 档 / extends 只写差异 / 规范展开）（2026-11-27）

- **决策**：
  1. 按设计 §3.1 落 9 档，另加 `91-zh-social` 作**叠加样例**（中文 + 问卷），证明 list-extends 不丢档；
  2. `extends` 由生成器解析（此前只读平坦 YAML，"只写差异"根本无从谈起）；
  3. 报告规范以 `for_each: reporting` 展开成任务，"加一个规范" = 加一行 profile + 一个碎片文件；
  4. 碎片库只做**条目主题级**摘录并明标"以官方清单为准"，不冒充标准原文。
- **合并语义**（写入 `references/70-profiles.md` §2）：dict 递归、`axes` 内列表替换（收窄轴）、
  `back_matter`/`fragments`/`assertion_floor` 追加去重、标量后写覆盖；`extends` 支持列表（按序合并）。
  成环/悬空父档/`id`≠文件名 → rc=1。
- **`for_each` 语义**：展开 id = `<task-id>-<std>`，`{std}` 占位替换 title/target/assertions；
  profile 未声明该轴 → 不发射 + `[warn]`（不造空任务）；规范 id 未在 `static/manifest.yaml`
  登记 → **rc=1**（悬空碎片比不发射更糟：任务会指向不存在的清单）。
- **碎片库**：`citation-gbt7714`（顺序编码制/条目形态/机检落点/不编造红线）、
  `reporting/{strobe(22),consort(25),prisma(27),coreq(32),srqr(21)}`，全部条目主题级；
  `static/manifest.yaml` 逐条登记 `role/items/applies_to/consumed_by`。
- **新守卫 `40-profiles.py`**：P-1 可解析 / P-2 floor 非空+类型合法 / P-3 相对基类有实质差异 /
  P-4 声明碎片已登记 / P-5 能生成 / P-6 **换档产物必变**；7 项反向用例（抹平差异、成环、悬空父档）。
- **顺带修复**：`MANIFEST.in` 的 `recursive-include assets` 只声明 `*.json *.md`，而任务库自 M4 起是
  `assets/tasks/*.yaml` —— 白名单漏后缀；补 `*.yaml`；新增 **G-5**（发布面目录内文件后缀必须被白名单声明），
  反向控制（去掉 `*.yaml`）命中 13 条 FAIL。`install.py --selftest` 纳入 40 号守卫。
- **不做**：`count_distinct` 断言、出版社制式碎片、`paper_type: review` 任务链（M7b 遗留，已入 ROADMAP）。
- **影响面**：`profiles/` 1→10；`static/` 0→6 碎片 + manifest 索引；`assets/tasks/` +1
  （`task-reporting-checklist`）；生成器新增 `load_profile/load_fragments/_deep_merge/expand_for_each`；
  守卫 4 个（10/25/30/40）；`references/` +1（70-profiles）。

### D-17 M7b.1：报告规范判据补齐（遗留 1 + 3a）

- **决策**：`verify.py` 新增第 8 类断言 `count_distinct`（Markdown 表：行数下限 + 指定列去重数下限 +
  `exclude` 合法空值白名单），挂到 `task-reporting-checklist-<std>`；`load_profile` 校验
  `axes.paper_type ∈ {empirical}`，其余取值 rc=1 直接拒绝；`verify.ASSERTION_TYPES` 写成字面量并在
  导入期与 `_CHECKERS` 键钉死，`30-verify-selftest.py` 用 ast 静态比对三份白名单。
- **理由**：M7b 的 checklist 任务 AC 要求「逐条填状态+定位+修法」，但断言只有 `files` ——
  22 条对照表整列填 `yes`/「全文」即 PASS，是全仓唯一「AC 很严、判据空虚」的链路。
  另一项 `paper_type` 声明了却从不校验：设 `review` 会静默走 empirical 链，产出一条完整但断言
  全不适用的工单——静默错配比缺功能更糟。三份白名单分散三处，加类型漏改一处，要么「生成了判不了」
  要么「判得了永不发射」，两种都不会自己暴露。
- **不升 schema 版本（与 D-4 的区别）**：D-4 升版本是因为字段**语义**变了（旧 manifest 会被误读）；
  本次是纯增量类型，旧 manifest 不含新类型时语义不变，契约 enum 与属性块同步即可。
- **条目数动态化**：`min_rows: "{items}"` + `distinct_ratio: 0.7` 在生成期由 `static/manifest.yaml`
  的 `items` 落实（strobe 22 → 22 行 / 去重 ≥15）；碎片未登记 `items` → rc=1，不许沉默退化成
  「只判文件存在」。
- **能力边界（诚实登记）**：只拦机械凑数（同一句复制 N 遍、整列「全文」）；定位是否真的指对地方、
  状态填得对不对，机检做不到，仍归评审环 L2 —— 一项判据不抵两层。
- **不做**：出版社制式碎片（无假绿，写不到可执行判据且随刊腐烂）、`paper_type: review` 专属链
  （无综述稿可验证）。两者转 backlog 并写明触发条件（ROADMAP §10）。
- **影响面**：`tools/verify.py`（+1 断言 + `ASSERTION_TYPES` 字面量）；`contracts/verify-manifest.schema.json`
  （enum + `count_distinct` 属性块）；`adapters/gen-worklist-track.py`（`load_fragments` 返回 items、
  `_bind_count_distinct`、`PAPER_TYPES`）；`scripts/guards/{30,40}`；`assets/tasks/task-reporting-checklist.yaml`；
  新增 `assets/reporting-checklist.template.md`；`references/70-profiles.md` §3/§6。

### D-18 v1.0 定版（2026-11-28）

- **决策**：版本 `0.1.0-mvp` → `1.0.0`；`SKILL.md` 补 YAML frontmatter（`name: paper-toolkit`）；
  可用面明确为「仅 `data-first` × 工单轨」；清洁发布面（删 `__pycache__` ×4 与 `build/`）。
- **理由**：M0–M7b.1 全部收口，4 个守卫 + 各工具 selftest 全绿，已到「可交付使用」的完整度。
  但此前 `SKILL.md` **没有 frontmatter**——缺 `name`/`description` 就无法作为独立技能被识别与触发；
  定版的首要动作是补它，不是加功能。
- **定版时修掉两处文档漂移**：契约 6→**7**（漏 `review-loop.schema.md`）、守卫 3→**4**（漏 `40-profiles.py`）。
  两者都是「能力已上线、入口文档没记」。暴露 `10-doc-refs.py` 的盲区：它只查 L0 契约存在性，
  不查能力表行与磁盘文件是否对得上——登记为 v1.1 候选。
- **同时纠正**：`README.md` 的「MVP 与全量差距」段声称待补「9 档 profile / 评审环 / 3 个守卫」，
  实际已在 M7a/M7b 完成，属过时陈述，按现状重写。
- **不做**：定版批次不加功能、不改判据语义、不动 schema 字段名；只做清洁与口径统一。
- **影响面**：`VERSION`、`SKILL.md`（frontmatter + 能力表 2 处 + 3 处 MVP→v1.0 表述）、
  `README.md`（版本行 + 重写差距段）、`ROADMAP.md`（标题区间 + §11 定版收口与 v1.1 候选）。

## v1.1.0（2026-11-28）

> 内容 = D-19（批 A）+ D-20（批 B–E），源自 `design/EVALUATION-v1.0-20261128.md` 的 26 条评估与逐条核验。
> **破坏性变更**：waiver 台账由「任意两列」改为 5 列（编号|断言|签发人|日期|理由）；
> 发布面 72 → 74 文件（新增 `install.py` 与 `contracts/waivers.schema.md`）；
> 工单 `done` 计数会下降（原先短路成 done 的 blocked 任务显形）。
> 新增守卫 `50-parity.py`；未完成项：C1-c（跨轮复发语义）、docx 后端、`release.py`。

### D-19 批 A：四条机械假绿修正（2026-11-28）

- **决策**：按 `design/REMEDIATION-PLAN-v1.1-20261128.md` 批 A 修四条：
  ① `consistency-check` 的 `FENCE_MARKS` 去掉 `***`（CommonMark 里它是 thematic break，不是围栏）；
  ② `_statuses` 把前置判定提到落盘判定之前；③ `trace-build.load_ref_ids` 缺文件/坏 JSON 返回
  `None`（不可判定）而非 `[]`；④ `verify._md_table` 只读第一张表，检测到多表打提示。
- **理由**：四条都会产出**假绿**——`***` 之间的引用整段免检；目标文件一落盘工单就短路成 done
  （同一行内状态 `done` 与前置「未完成」自相矛盾）；缺文献表时矩阵头照打「孤儿引用 0」；
  `_md_table` 把第二张表按首表表头解析（实测 4 行里 3 行是污染），使 `count_distinct` 的
  `min_rows` 可被同文件其他表格喂饱——**M7b.1 刚加的防凑数判据被另一个函数捅穿**。
- **反向用例**（各进各的 selftest，证明修复前会红）：`***` 夹 `[9]` → rc=1；目标在盘 + 前置未完成
  → `blocked`；缺 `22-refs.json` → `orphan_refs is None` 且矩阵头写「不可判定」；两表文件 →
  `count_distinct` 只算 1 行故 FAIL（修复前 4 行假绿）。
- **行为变化（须知）**：工单 `done` 数会减少——原本短路成 done 的 blocked 任务显形。这是假绿改
  正确红，**不是回归**。5-revision 的旧工单未重生成，故其 `task-traceability` 仍显示 done；
  重生成后会变 blocked。
- **A4 实现取舍**：未改 `_md_table` 签名（保持 `(header, rows)`），改为函数内部检测并打印提示，
  避免 4 处调用联动改动；代价是多表提示走 stdout 而非结构化返回。
- **影响面**：`tools/consistency-check.py`、`adapters/gen-worklist-track.py`、`tools/trace-build.py`、
  `tools/verify.py`、`scripts/guards/30-verify-selftest.py`。

### D-20 批 B–E：语义修复、评审环收口与口径治本（2026-11-28）

**批 B（3 条语义缺陷）**

- **B1** typeset `--verify` 的引用计数只认正文：先剥 `verbatim/lstlisting/Verbatim`、
  `table/figure/tabular` 环境与标题命令参数，再计 `\citep{` 与字面 `[n]`——与 md 侧 para/list 同口径。
  此前对全文计数，代码块 `arr[1]`、表注 `[1]` 都算引用 → **正常稿假红**，管线卡在 P6b。
- **B2** install 重装同步删除多余文件：`copytree(dirs_exist_ok=True)` 只增不删，使 extra 漂移恒非空，
  而 `--check` 提示的修复动作正是"重装" → **死循环**。现按 `release_files()` 差值清理并扫空目录。
- **B3** waiver 台账须 5 列（编号|断言|签发人|日期|理由），缺列/空值 → rc=2；新增
  `contracts/waivers.schema.md`。此前任意两列行即生效、无签发人字段 → agent 自己加一行就能把非 CRITICAL
  失败变通过，"waiver 签发"这道人闸门形同虚设。**顺带修**：`load_waivers` 抛的 FormError 未被捕获，
  会退成 traceback rc=1，把"台账不合规"伪装成"断言失败"。

**批 C（评审环形态面）**

- **C1-a** `read_table` 发现第二张表即 `FormError`：按轮拆表会让后续轮次被静默忽略，而收敛判据只数
  读到的行 → 等于"不写进第一张表的轮次自动算零新增"。
- **C1-b** 有计划文件而该轮零行 → `[warn]`，不改退出码（可能确实零意见），提示写进 `43-round-summary.md`。
- **未做 C1-c（显式登记）**：把 `43-round-summary` 纳入收敛计数需先定"跨轮复发算不算新增"的语义与表格式，
  属契约变更，留待裁定。**当前收敛语义仍是**「连续两轮未在意见表写入新 CRITICAL/MAJOR」——
  这比文档原先暗示的"连续两轮无新增问题"弱一档，已在此写明。

**批 D（治本 + 低风险）**

- **D1** 新增 `scripts/guards/50-parity.py`：机检六对口径（围栏集合 / claim 正则 / citekey 字符集 /
  多表解析 / 发布面真源 / 断言白名单三份）。反向控制实测：篡改 typeset 的 `FENCE_MARKS` → rc=1 且报出差异；
  为此把 `verify`/`trace-build` 的内联正则提成同源常量（`CLAIM_ID_RE` / `REFS_TOKEN_RE`）。
- **D2** `install.py` 改由 `MANIFEST.in` 驱动（新增 `manifest_specs()`），不再硬编码 `RELEASE_DIRS`。
  **顺带暴露真实漂移**：`MANIFEST.in` 有 `include install.py`，而原 `RELEASE_FILES` 不含它 ——
  白名单说发布、安装器不 vend，副本里从来没有安装器。修正后发布面 72 → 74 文件（含新增契约）。
- **D3** `AGENTS.md` 模板改用 `{SKILL_ROOT}` 占位、安装时注入；模板本身不再带本机绝对路径。
- **D4** `taskgraph.json` 落点从 `skill_root/build/` 改为 `<project>/build/`：多项目共用一个安装副本时
  不再互相覆盖（此前后跑的会冲掉前一个项目的 graph）。

**批 E（口径与诚实性）**

- 契约：`review-loop` 补 P-9 与两条形态硬约束；`traceability` "两列可改" → "三列可改"（与实现一致）；
  `modes/data-first.yaml` 补注册 G12 / G21 / G22。
- `refs-gate --round targeting` 此前只是 argparse 的合法取值、**没有任何行为分支**（用户会以为已实现）→
  改为显式 rc=2「未实现」。
- `refs-gate` selftest 的配额断言原为**算术恒真**（`len(31) > 30`，根本没碰 gate 分支）→ 改为真跑 CLI
  的 scoping 分支，断言发请求前拦截 rc=1，并验证参数错可与之区分（rc=2）。
- `gen-worklist` 的 `order` 非整数时抛 `ShapeError`（此前裸 traceback）；`install --selftest` 覆盖全部 5 个守卫。

- **影响面**：`tools/{verify,trace-build,review-pair,refs-gate,consistency-check}.py`、
  `adapters/{gen-worklist-track,typeset-latex}.py`、`install.py`、`scripts/guards/{30,50}.py`、
  `contracts/{review-loop,traceability,waivers}`、`modes/data-first.yaml`、`SKILL.md`、`README.md`、`ROADMAP.md`。
- **验收**：15 项（5 守卫 + 10 工具 selftest）全 rc=0；发布版需按新白名单重建。

### D-21 人读手册与 Model A（notebook 为源）（2026-11-28）

- **决策**：
  1. 新增 `docs/` 人读手册（10 页：索引/定位/流程/数据链/落盘/起点/闸门/命令/排障/术语），`MANIFEST.in` 发布 `docs`；`README.md` 精简为落地页。
  2. `adapters/new-step.py` 改为 **Model A**：`notebook.ipynb` 是唯一分析逻辑（人可读可改），`step.py` 只做「检查输入 → 无头执行 notebook → 校验 `summary.json`」，不含分析逻辑。
  3. **两态规则**：探索态可改任一 cell 后 Run All Below（允许，但结果不填 `outcome`、不当最终）；判据态必须 Restart & Run All 或 `python step.py`，`summary.json` 以干净全量运行为准。
  4. `references/00` 补全 8 个已实现产物（`plan-<round>.md`、`21-candidates.json`、`25-citation-audit.md`、`30-draft-order.json`、`reporting-<std>.md`、`build/taskgraph.json`、`06-storyline-options.md`、`05-todos.md`），并区分 `scratch/`（agent 临时，用完删）与 `archive/`（留档，保留）。
- **理由**：用户明确要求「从 raw 到图表的逻辑链，每一步都有可读可改的代码，最好 notebook」，且要保留任一环节手动修改的能力；同时 agent 临时文件集中存放、用完删除。Model A 把 notebook 变成唯一源，避免「notebook 与 output 分离」的内存态接力；两态规则把「局部探索」与「可复算判据」分开，`recompute` 仍能验证干净全量运行。
- **取舍**：`step.py` 不再是逻辑载体，而是执行器；执行优先 `nbclient`，缺失时退回纯 Python（不支持 IPython magic）。已有 Model B step（`step.py` 含逻辑）仍可运行；新生成走 Model A。`tools/verify.py` 不改（`recompute` 仍跑 `step.run`）。lineage 机检（输入必须来自 raw 或前序 `out/`）本次只文档化，后续加断言/守卫。
- **影响面**：`adapters/new-step.py`、`references/40-analysis-pipeline.md`、`references/00-project-layout.md`、`MANIFEST.in`、`install.py`、`README.md`、`SKILL.md`、新增 `docs/*.md`。
- **验收**：`new-step --selftest`、`verify --selftest`、5 个守卫全 rc=0。

### D-22 A 批：一致性与硬编码 P0 修复（2026-11-28）

- **决策**：执行 `papertoolkit-consistency-hardcoding-remediation` 计划的 A 批：
  1. `intake-scan.py`：重跑按 `(资产路径, 类型)` 合并保留三态/处置；`doc_globs` 输出 `text`；哈希改 `sha256:<hex>`；表头 `哈希或指纹`；排除 `skills/`、`scratch/`、`archive/`、`build/`、`tools/`；新增 `--selftest`。
  2. `new-step.py`：external 输入 → `recomputable:false`；`--claim` 校验 `^C-[0-9]+$`；默认 `run` 用 `sys.executable`；新增 `--kernel-name`/`--timeout`；生成代码向上找 `analysis/manifest.json` 定位项目根；无头执行前设 `MPLBACKEND=Agg`。
  3. `contracts/stage-map.yaml` 的 P6a 产物改为 `40-review/40-comments.md`（与任务模板一致）。
  4. `10-doc-refs.py` 补 `contracts/waivers.schema.md`，并加“契约自动发现 + 最低 8 件”检查。
  5. `task-typeset` 依赖 `task-review-loop`；`task-traceability` 依赖 `task-claim-demand, task-section-draft`。
- **理由**：两轮审计发现已实现路径存在契约/代码不一致与硬编码；A 批先修 P0，避免 adoption 决策丢失、external 被当可复算、顺序判据被绕过。
- **破坏性变更**：`06-adoption.md` 重跑后哈希列由 `bytes=<n>` 变 `sha256:<hex>`；`task-typeset`/`task-traceability` 在未满足前置时会由可跑变 BLOCKED；新生成 step 的默认 `run` 使用当前解释器绝对路径。旧 Model B step 不受影响。
- **影响面**：`adapters/{intake-scan,new-step}.py`、`contracts/{stage-map.yaml,analysis-manifest.schema.json}`、`scripts/guards/10-doc-refs.py`、`assets/tasks/{task-typeset,task-traceability}.yaml`、`docs/{10-workflow,15-storage-rules}.md`。
- **验收**：`intake-scan --selftest`、`new-step --selftest`、`gen-worklist --selftest`、`install --selftest` 全 PASS；真实任务库生成 12 任务 / 23 断言。
- **未做（B/C 批）**：layout.yaml + _layout.py 收口、50-parity 扩展、task/refs schema、端点契约、文档计数守卫、references/00 补齐。

### D-23 B/C 批：单一真源、parity 与文档守卫（2026-11-28）

- **决策**：
  1. 新增 `contracts/layout.yaml` + `tools/_layout.py`，收口论文项目布局；`verify` / `trace-build` / `review-pair` / `new-step` / `gen-worklist` / `intake-scan` 改为读取；`install` 把 `_layout.py` + `layout.yaml` 复制到论文项目 `tools/` 并纳入 `--check`。
  2. `50-parity` 扩 N-7…N-11：契约 assertion enum、schema 版本、waiver 5 列/CRITICAL、ROUNDS/OUTCOMES/PAPER_TYPES/FOR_EACH_AXES、任务模板键。
  3. 新增 `contracts/task-template.schema.json`、`contracts/refs.schema.json`、`contracts/literature-endpoints.yaml`；`refs-gate` 读端点/限流契约，校验 `access` / `verified_state`，User-Agent 版本读 `VERSION`。
  4. 新增 `scripts/guards/60-docs-parity.py`：契约/档位/守卫/断言/页数/版本 ↔ 磁盘，SKILL 能力表路径存在性。
  5. `install` 骨架补 `scratch/`、`archive/`、`analysis/env/` 与 `.gitignore`（`scratch/` / `build/` / `__pycache__/`）；期望清单改由 `MANIFEST.in` 派生。
  6. `review-pair` 阈值、`gen-worklist` 默认 profile、`refs-gate` 默认 scoping mode 提为常量；`refs-gate` UA 版本随 `VERSION`。
  7. `references/00` 补 `38-final.md` / `13-worklist-data-gaps.md` / `23-worklist-fulltext.md`，统一 `05-worklist-author-facts.md`；测试 fixture 去机器路径/写死 profile。
- **理由**：两轮审计的 P1/P2 项；把「同一概念多份实现」收口到契约/单一模块，并让守卫在漂移时判红。
- **契约数**：8 → 12（新增 layout / task-template / refs / literature-endpoints）；守卫 5 → 6；发布面 87 → 91 文件。
- **兼容性**：布局/端点默认值兜底，旧项目无需改；`install` 只新增 `scratch/` / `archive/` / `.gitignore` 行，不覆盖已有 `.gitignore`。
- **影响面**：`contracts/*`、`tools/{verify,trace-build,review-pair,refs-gate}.py`、`adapters/{new-step,gen-worklist-track,intake-scan}.py`、`install.py`、`scripts/guards/{10,40,50,60}.py`、`references/{00,31}`、`docs/*`、`README/SKILL`。
- **验收**：`install --selftest`、`verify/trace-build/refs-gate/review-pair/new-step/gen-worklist/intake-scan --selftest`、`10/25/30/40/50/60` 守卫全 PASS；发布面 91 文件。

## v1.1.1（2026-11-29）

> 发布版重建：`docs/` 人读手册 + Model A + A 批 P0 + B/C 批单一真源。决策见 D-21…D-23。

- 版本点：`1.1.1`；发布面 91 文件；契约 12 / 守卫 6。
- 与 v1.1.0 的差异：新增 `docs/`、`contracts/layout.yaml`、`task-template` / `refs` / `literature-endpoints` 契约、`tools/_layout.py`、`60-docs-parity.py`；`install` 同步 `scratch/`、`archive/`、`analysis/env/` 与 `.gitignore`。
