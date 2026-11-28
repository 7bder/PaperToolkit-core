---
name: paper-toolkit
description: >-
  用于把任意起点的研究资产（数据、手稿、文献）按 P1→P6 阶段推进到可投稿稿件的论文编排技能。
  三件事构成它的全部价值：契约化（12 个 schema/md 契约锁定字段名与载体形态）、判据化（verify.py 8 类断言、
  文献验真四态、追溯矩阵孤儿机检、评审环意见↔裁定↔返修配对）、人工闸门显式化（G1 入口分流、
  G19 任务注册、G22 评审裁定一律归人，agent 不代填）。执行面为工单轨（无引擎即可跑）或 orchd 引擎轨，
  两轨共用同一批判据；领域差异由 profile 声明（10 档，extends 只写差异）而非改代码。
  触发短语：论文编排、从数据到投稿、paper pipeline、工单轨、分析 step 契约、claim 需求单、
  文献验真、引用审计、三向追溯、选刊、投稿包、合稿、定稿、审稿意见回填、reporting checklist。
  不适用于：从零设计实验或发明方法；替代用户做学术判断（选题、裁定审稿意见、采纳 claim、认定作者与基金）；
  代替编排引擎的 claim/done 状态机与 git 纪律；把学科判断写进判据。
---

# PaperToolkit — 论文全流程编排技能

> 机器读入口。定位：**领域编排技能**，自身不实现状态机，把状态机与 git 纪律交给编排引擎（默认 orchd）或工单轨（无引擎降级）。

## 一句话

把"任意起点的研究资产 → 可投稿稿件"做成**契约化 + 判据化 + 人工闸门显式化 + 引擎可换轨**的流水线。目标不是无人值守，而是**文章质量、过程透明、人的决定权**。

## 触发短语

`论文编排`、`paper pipeline`、`从数据到投稿`、`claim 需求单`、`文献验真`、`分析 step 契约`、`工单轨`、`选刊`、`投稿包`。

## 入口分流（第一道人工闸门 G1）

| mode | 触发场景 | 状态 |
|---|---|---|
| `data-first` | 有一组数据找故事 | ✅ v1.0 唯一实现 |
| `analysis-first` | 有分析结论 + 部分数据 | ⏳ 未实现 |
| `manuscript-first` | 有手稿 + 资料较全 | ⏳ 未实现 |
| `idea-first` | 有问题没数据 | ⏳ 未实现 |
| `multi-paper` | 多组数据拆多篇 | ⏳ 未实现 |
| `inherited` | 拆分已定单篇执行 | ⏳ 未实现 |

mode 由 agent 按分流问卷**建议**、由用户**拍板**（`00-admin/06-intake.md` 签字）。

## 主干阶段序（P2 之后不可颠倒）

```
[前导段] P1 数据盘点 → 可行性轮 → P0.5 scoping → P0 故事线收敛
[主干]   P2 claim 需求单 → P3 定向文献 → P4 逐节撰写 → P5 合稿审计 → P6a 评审 → P6b 排版 → P6c 投稿
```

## 双轨执行面

| 轨 | 驱动 | 状态载体 |
|---|---|---|
| 引擎轨（默认） | orchd claim→done→review | 引擎台账 + verify_command |
| **工单轨** ★（v1.0 默认） | `gen-worklist-track.py` 生成 `tools/worklist-tasks.md` | 工单回填 + `verify.py` 手动触发 |

两轨共用**同一批判据件与契约**；换轨 = 换 adapter，不重做产物。

## 能力注册表（能力可用性以磁盘路径为准）

| 能力 | 路径 |
|---|---|
| 机检判据 | `tools/verify.py`（`task-<id>` / `--selftest` / `--list`；8 类断言含 `count_distinct` 防复制凑数，`per_dir` 逐目录，前置 `BLOCKED`） |
| 文献验真 | `tools/refs-gate.py`（四索引 / 四态 / `--round scoping` / `--selftest`） |
| 合稿 | `tools/assemble-draft.py`（确定性 / `--check` / `--fail-on-todo` / 待确认项上收） |
| 一致性 | `tools/consistency-check.py`（引用↔文献表 / 图表编号↔提及 / 术语；`--citation-style`） |
| 排版（LaTeX） | `adapters/typeset-latex.py`（md→tex / 派生物标头 / `--check` / `--verify` 回读） |
| 工单轨生成 | `adapters/gen-worklist-track.py`（任务库 `assets/tasks/*.yaml`，profile 生效，`depends_on` 前置，recompute/trace 断言，manifest 指纹） |
| 分析 step | `adapters/new-step.py`（Model A：notebook 为源、`step.py` 无头执行器；四件套 + manifest 登记 + 指纹；`--set-outcome`/`--rehash` 回填，稳健性硬门） |
| 三向追溯 | `tools/trace-build.py`（claims↔step↔图表；孤儿/`stale` 判定） |
| 评审环 | `tools/review-pair.py`（意见↔裁定↔返修配对；收敛判据；`--require-converged`） |
| 资产清点 | `adapters/intake-scan.py` |
| 契约 | `contracts/`（12 件）：`analysis-manifest.schema.json`、`verify-manifest.schema.json`、`worklist.schema.md`、`adoption.schema.md`、`traceability.schema.md`、`review-loop.schema.md`、`waivers.schema.md`、`stage-map.yaml`、`layout.yaml`、`task-template.schema.json`、`refs.schema.json`、`literature-endpoints.yaml` |
| 入口模式 | `modes/data-first.yaml` |
| 领域基类 | `profiles/00-base-empirical.yaml` |
| 任务库 | `assets/tasks/*.yaml`（一个任务一个文件；加任务不改生成器） |
| 领域档 | `profiles/*.yaml`（10 档，`extends` 只写差异；`axes.reporting` → 按规范展开任务） |
| 碎片库 | `static/`（GB/T 7714 + STROBE/CONSORT/PRISMA/COREQ/SRQR，`manifest.yaml` 双向校验） |
| 运行手册 | `references/{00,20,30,31,40,50,60,70}-*.md` |
| 人读手册 | `docs/README.md`（流程/数据链/落盘/起点/闸门/命令/排障/术语） |
| 守卫 | `10-doc-refs.py`（文档↔磁盘·发布面后缀）、`25-layering.py`（分层边界）、`30-verify-selftest.py`（判据自测）、`40-profiles.py`（10 档可解析/有差异/换档必变）、`50-parity.py`（**口径一致性**：围栏/claim 正则/citekey/多表解析/发布面/断言白名单六对必须相等）、`60-docs-parity.py`（文档计数/版本/能力表路径） |
| 模板 | `assets/*.template.*` |

## 硬约束（继承的语义不变量）

1. verify 断言语义集合**只增不减**；
2. `verify_command` 形态锁死：`python tools/verify.py task-<id>`；
3. md 单一真源，`.tex`/`.docx` 为派生物；
4. 产物 / 临时物 / 原始件**三分**；
5. 人工闸门归人；决策必留出处（`CHANGELOG.md` D-N 唯一载体）；
6. **四类事实不得编造**：作者信息 / 参考文献内容 / 基金号与致谢 / 数据事实。

## 协同契约

- 任务注册（agent 永不代注册，G19）；
- agent 不得因用户选工单轨而降低判据严格度（判据件同源同参）；
- 既有资产一律过**采纳三态**（verified / external / gap），不享受默认信任。