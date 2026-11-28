> **这是发布版（PaperToolkit-core v1.1.0）**，按 `MANIFEST.in` 白名单从开发仓
> `../V2-PaperToolkit/` 组装，源提交 `3f050bd`。本目录自足可跑（`install.py` 自带），
> 但不是开发场所——改工具请回开发仓改，否则下次组装会被覆盖。
>
> 开发层不在本目录：`design/`（设计规格、评估与修订记录）、`ROADMAP.md`（里程碑与 backlog）、
> 各契约与 `assets/README.md` 里「设计出处见 `design/...`」的引用，均指向开发仓。
> `CHANGELOG.md` 保留原文不改（决策历史不改写），其中提到的 `design/`、`ROADMAP.md` 同理。

# PaperToolkit

论文全流程编排技能 —— 把"任意起点的研究资产 → 可投稿稿件"做成契约化、判据化、人工闸门显式的流水线。

- **版本**：1.0.0
- **定位**：领域编排技能（不实现状态机，交给编排引擎或工单轨）
- **唯一实现场景**：`data-first`（有数据找故事）× 工单轨（无引擎即可跑）
- **路线图**：`ROADMAP.md`（M0–M7b.1 已收口，一次只做一个里程碑）

## 装法

```bash
python install.py --project <paper-project-dir>   # vendor 判据件到论文项目 tools/
python install.py --project <dir> --check          # 核对副本是否过期（rc=1=漂移）
python install.py --selftest                      # 技能自检
```

## 双轨说明

| 轨 | 何时用 | 怎么跑 |
|---|---|---|
| 工单轨（v1.0 默认） | 无 orchd 引擎 / 单人快跑 | `python adapters/gen-worklist-track.py --mode data-first --project <dir>` → 填 `tools/worklist-tasks.md` → `python tools/verify.py task-<id>` |
| 引擎轨 | 长周期 / 多 agent / 要 git 纪律 | 由 orchd 消费同一批任务定义（v1.0 未实现 adapter，见 ROADMAP M8） |

## 边界（明确不做）

- **不无人值守**：选题、拆篇、结论采纳、选刊、投稿永远归人；
- **不自动下载全文**；**不生成数据源以外的结果**；**不绑定任何编排引擎**。

## 人工闸门（agent 永不拍板）

入口模式选择 · 数据处理方案 · 主口径 · 建模方案 · 模型去留 · 转向裁定 · 选刊终裁 · 标题摘要终确 · 后页声明 · 投稿前终校 · waiver 签发。

## v1.0 已交付与已知缺口

**已交付**：`data-first` mode × 工单轨；10 个领域档（`extends` 只写差异 + `for_each: reporting` 展开）+ static 碎片库（GB/T 7714 / STROBE / CONSORT / PRISMA / COREQ / SRQR）；8 个契约；`verify.py` 8 类断言（含 `count_distinct` 防复制凑数）+ waiver；`refs-gate.py`（四索引四态 + scoping 配额）；`assemble-draft.py`＋`consistency-check.py`＋`typeset-latex.py`（合稿与 LaTeX 排版链）；`new-step.py`＋`trace-build.py`（step 骨架与三向追溯）；`review-pair.py`（评审环配对 + 收敛判据）；任务库外置 `assets/tasks/*.yaml`；5 个守卫（10/25/30/40/50）。判据带 `per_dir` 逐目录校验与前置 `BLOCKED`，工单带 manifest 新鲜度。

**已知缺口**（不拦 v1.0，见 `ROADMAP.md` §10）：其余 5 个 mode；docx 后端（pandoc 3.10 可行性已验证，规范化后可字节级复现）；`paper_type: review` 任务链（现为 rc=1 显式拒绝）；出版社制式碎片；orchd 薄适配（M8 backlog）。

## 开发层清单

`design/` `build/` `reports/` `.orchd/` 为开发层（不入发布面）。发布面 = `MANIFEST.in` 纯白名单唯一真源。

## 目录

```
contracts/ L0 契约   profiles/ modes/ references/ static/ L1 知识
tools/ L2 判据件     adapters/ L3 适配器      assets/ 模板
scripts/guards/ 守卫  SKILL.md README.md VERSION MANIFEST.in install.py CHANGELOG.md
```