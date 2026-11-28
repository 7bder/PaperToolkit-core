# PaperToolkit 使用手册

> 版本：`1.1.1` · 读者：论文作者 / 操作者
> 当前可用范围：`data-first`（有数据找故事）× 工单轨（无引擎）

## 一句话

把「任意起点的研究资产 → 可投稿稿件」做成**契约化、判据化、人工闸门显式**的流水线。它不替你写论文，也不替你做学术判断；它负责让每一步**有产物、有判据、有留痕**。

## 五条阅读路径

1. 我只有数据，想从零走一遍 → [10-workflow.md](10-workflow.md)
2. 我已经有半成品 → [20-starting-points.md](20-starting-points.md)
3. 我只想知道哪里必须我拍板 → [30-human-gates.md](30-human-gates.md)
4. 我想知道从 raw 到图表怎么走 → [12-data-lineage.md](12-data-lineage.md)
5. 我想知道数据/代码/图表/文本该放哪、能不能改 → [15-storage-rules.md](15-storage-rules.md)

## 文档地图

| 页 | 回答什么 |
|---|---|
| [00-what-is-this.md](00-what-is-this.md) | 它是什么、不是什么、五层结构、双轨、三条支柱 |
| [10-workflow.md](10-workflow.md) | P1→P6c 完整流程、每步产物、任务链、最小闭环 |
| [12-data-lineage.md](12-data-lineage.md) | raw→step→out→summary→figure 的逻辑链、notebook 两态规则 |
| [15-storage-rules.md](15-storage-rules.md) | 数据/代码/图表/文本/参考文献/环境的落盘规则 |
| [20-starting-points.md](20-starting-points.md) | 6 个 mode + 空白态，今天能跑哪一个 |
| [30-human-gates.md](30-human-gates.md) | G1–G28 全表、必须停下的位置、waiver 与红线 |
| [40-commands.md](40-commands.md) | 安装、生成工单、step、文献、合稿、评审、verify |
| [50-troubleshooting.md](50-troubleshooting.md) | BLOCKED/DRIFT/过期/形态错/正确红 |
| [60-glossary.md](60-glossary.md) | claim、step、manifest、waiver 等术语 |

## 快速开始（5 行）

```bash
python install.py --project <论文目录>
python skills/papertoolkit/adapters/intake-scan.py --mode data-first --project .
python skills/papertoolkit/adapters/gen-worklist-track.py --mode data-first --project .
# 按 tools/worklist-tasks.md 做任务
python tools/verify.py task-<id>
```

## 状态标记

文档里用四种标记区分能力现状，不要把 ⏳ 当成可用：

| 标记 | 含义 |
|---|---|
| ✅ | 已实现、有判据或可执行 |
| ◐ | 半强制：有文件存在性检查，但内容正确性仍靠人 |
| ○ | 纯流程约定：靠留痕与人工纪律，机检不覆盖 |
| ⏳ | 设计有、v1.1 未实现 |

> 文档随 `VERSION` 更新。发现文档与磁盘不一致时，以 `contracts/`、`tools/`、`references/00` 的实际内容为准，并记入论文仓的 `00-admin/99-skill-feedback.md`。
