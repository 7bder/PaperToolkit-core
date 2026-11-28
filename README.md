> **发布版说明**：本目录由 V2-PaperToolkit 按 `MANIFEST.in` 组装（源 commit `5fcfc6a4ead31fd51388c142545a55f70e71b2f5`）。
> `design/`、`ROADMAP.md` 属开发层，不在此发布版；改工具请回源仓。

# PaperToolkit

论文全流程编排技能 —— 把「任意起点的研究资产 → 可投稿稿件」做成**契约化、判据化、人工闸门显式**的流水线。

- **版本**：`1.1.1`
- **当前可用**：`data-first`（有数据找故事）× 工单轨（无引擎）
- **人读手册**：[`docs/README.md`](docs/README.md)
- **路线图**：`ROADMAP.md`（开发层）

## 装法

```bash
python install.py --project <paper-project-dir>   # vendor 发布面到论文项目
python install.py --project <dir> --check         # 核对副本是否过期（rc=1=漂移）
python install.py --selftest                      # 技能自检
```

## 五条阅读路径

| 你想知道 | 看 |
|---|---|
| 我只有数据，想从零走一遍 | [`docs/10-workflow.md`](docs/10-workflow.md) |
| 我已经有半成品 | [`docs/20-starting-points.md`](docs/20-starting-points.md) |
| 哪里必须我拍板 | [`docs/30-human-gates.md`](docs/30-human-gates.md) |
| 从 raw 到图表怎么走 | [`docs/12-data-lineage.md`](docs/12-data-lineage.md) |
| 数据/代码/图表/文本放哪、能不能改 | [`docs/15-storage-rules.md`](docs/15-storage-rules.md) |

## 双轨

| 轨 | 何时用 | 怎么跑 |
|---|---|---|
| 工单轨（v1.1 默认） | 无引擎 / 单人快跑 | `gen-worklist-track.py` → 填 `tools/worklist-tasks.md` → `python tools/verify.py task-<id>` |
| 引擎轨 | 长周期 / 多 agent / 要 git 纪律 | 由 orchd 消费同一批任务定义（v1.1 未实现 adapter，见 ROADMAP M8） |

两轨共用同一批契约与判据；换轨 = 换 adapter，不重做产物。

## 边界（明确不做）

- **不无人值守**：选题、拆篇、结论采纳、选刊、投稿永远归人；
- **不自动下载全文**；**不生成数据源以外的结果**；**不绑定任何编排引擎**；
- **四类事实不得编造**：作者信息 / 参考文献内容 / 基金号与致谢 / 数据事实。

## v1.1 能力与缺口

**已交付**：

- `data-first` mode × 工单轨；
- 10 个领域档（`extends` 只写差异 + `for_each: reporting` 展开）+ static 碎片库（GB/T 7714 / STROBE / CONSORT / PRISMA / COREQ / SRQR）；
- 12 个契约；`verify.py` 8 类断言（含 `count_distinct` 防凑数）+ waiver；
- `refs-gate.py`（四索引四态 + scoping 配额）；
- `assemble-draft.py` + `consistency-check.py` + `typeset-latex.py`；
- `new-step.py`（Model A：notebook 为源，`step.py` 为无头执行器）+ `trace-build.py`；
- `review-pair.py`（评审环配对 + 收敛判据）；
- 任务库外置 `assets/tasks/*.yaml`；
- 6 个守卫（10/25/30/40/50/60）；
- 人读手册 `docs/`（10 页）。

**已知缺口**（不拦 v1.1，见 `ROADMAP.md` §10）：

- 其余 5 个 mode（analysis-first / manuscript-first / idea-first / multi-paper / inherited）；
- docx 后端；
- `paper_type: review` 任务链（现为 rc=1 显式拒绝）；
- 出版社制式碎片；
- orchd 薄适配（M8 backlog）。

## 开发层清单

`design/` `build/` `reports/` `.orchd/` 为开发层（不入发布面）。发布面 = `MANIFEST.in` 纯白名单唯一真源。

## 目录

```
contracts/ L0 契约   profiles/ modes/ references/ static/ L1 知识
tools/ L2 判据件     adapters/ L3 适配器      assets/ 模板
scripts/guards/ 守卫  docs/ 人读手册
SKILL.md README.md VERSION MANIFEST.in install.py CHANGELOG.md
```
