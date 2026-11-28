# 00 · 它是什么

> 阅读顺序 #00 · 先弄清边界，再看流程。

## 一句话定位

PaperToolkit 是一个**领域编排技能**：把论文生产拆成阶段，给每阶段配**契约、判据、人工闸门**。它不实现状态机——状态机交给编排引擎或工单轨。

## 它做什么

| 支柱 | 具体内容 |
|---|---|
| **契约化** | `contracts/` 12 件：分析 manifest、verify manifest、工单、采纳表、追溯矩阵、评审环、waiver、阶段表、布局、任务模板、文献条目、索引端点。字段名冻结，schema 版本 `2`。 |
| **判据化** | `tools/verify.py` 8 类断言：`files` / `json_files` / `globs` / `absent_paths` / `run` / `recompute` / `trace` / `count_distinct`；另有独立工具做文献验真、一致性、追溯、评审配对。 |
| **人工闸门显式化** | G1–G28：选入口、定主口径、采纳结论、裁定审稿、签发 waiver 一律归人；agent 只填 `pending`。 |

## 它不是什么

- **不是无人值守写稿器**：选题、拆篇、结论采纳、选刊、投稿永远归人。
- **不替你做学术判断**：不替你选故事线、不替你认定作者/基金、不替你接受审稿意见。
- **不生成数据源以外的结果**：没有的数据不编，没有的图不画。
- **不下载盗版全文**：OA 优先，机构访问走批量工单。
- **不绑定编排引擎**：工单轨无引擎即可跑；引擎轨是设计态（M8 backlog）。

## 五层内构

```
L4 运行面   论文项目目录树 + 阶段产物 + 工单 + 闸门
L3 适配层   adapters/：gen-worklist-track、new-step、typeset-latex、intake-scan
L2 工具层   tools/ + scripts/guards/：verify、refs-gate、trace-build、review-pair…
L1 知识层   profiles/ modes/ references/ static/
L0 契约层   contracts/：12 件 schema / md / yaml
```

依赖方向：L0 不知道上层；L2 只依赖 L0；L3 依赖 L0+L1；L4 由 L3 生成。工具脚本里硬编码学科路径或引擎命令 = 分层违规（`25-layering.py` 机检）。

## 双轨

| 轨 | 状态 | 怎么跑 |
|---|---|---|
| **工单轨** | ✅ v1.1 唯一可用 | `gen-worklist-track.py` 生成 `tools/worklist-tasks.md` → 做任务 → `tools/verify.py task-<id>` |
| 引擎轨 | ⏳ M8 backlog | 由 orchd 消费同一批任务定义；v1.1 无 adapter |

两轨共用同一批契约与判据；换轨 = 换 adapter，不重做产物。

## 六条硬不变量

1. `verify` 断言语义集合**只增不减**；
2. `verify_command` 形态锁死：`python tools/verify.py task-<id>`；
3. md 是单一真源，`.tex` / `.docx` 是派生物；
4. 产物 / 临时物 / 原始件**三分**；
5. 人工闸门归人；决策必留出处（`CHANGELOG.md` 的 D-N 是唯一权威）；
6. **四类事实不得编造**：作者信息 / 参考文献内容 / 基金号与致谢 / 数据事实。

## 什么时候适用

适用：

- 你有一组真实数据，想从「能支撑什么问题」走到可投稿稿件；
- 你愿意按阶段留下产物与决策；
- 你接受机器判据（PASS/FAIL），并愿意在人工闸门停下。

不适用：

- 你只想让 AI 直接生成一篇成品；
- 你没有数据、也没有明确问题；
- 你要求完全无人值守，或不允许留下过程记录。

> 当前唯一实现的入口是 [data-first](20-starting-points.md)。其余 5 个 mode 是设计态，标 ⏳。
