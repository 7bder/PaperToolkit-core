# 评审环契约（文档型，`.schema.md`）

> L0 契约 · 版本 `schema: 1` · 载体 Markdown（表格由 `tools/review-pair.py` 机检）
> 设计出处：`design/DESIGN-new-project-v2.md` §7.4（P03 六轮双评审人实证制度化）
> 一句话：**评审不是写意见，是「意见 → 裁定 → 返修 → 复验 → 收敛」的可机检闭环。**

---

## 1. 四个载体（都在 `40-review/`）

| 载体 | 角色 | 谁写 |
|---|---|---|
| `40-comments.md` | **意见表**：一轮或多轮的全部意见，一行一条 | 评审人（agent 可起草，裁定列留给作者） |
| `41-response-to-review.md` | **返修表**：每条被接受的意见对应 ≥1 行改动 | 作者 |
| `42-round-plan-r<N>-<date>.md` | **同轮返修计划**：本打算怎么改、为什么这么改 | 作者（人工闸门 G22） |
| `43-round-summary.md` | **跨轮盘点表**：问题跨轮累积，防「同一个问题被反复发现又反复遗忘」 | 作者（`review-pair` 可生成骨架） |

`plan-rN` 可复用 `REFERENCES/40` §5 的转向协议四件套；本契约只要求它**存在且轮号对齐**。

---

## 2. 意见表列规格（`40-comments.md`）

```markdown
| id | round | reviewer | layer | level | locate | comment | verdict | reason | state |
|---|---|---|---|---|---|---|---|---|---|
| R-1 | R1 | Reviewer 3 | L2 | MAJOR | §3.2 表 2 | AVE=0.35 低于常规门限，收敛效度不足 | pending | - | open |
```

| 列 | 取值 | 必填 | 说明 |
|---|---|---|---|
| `id` | `R-<n>`，全表唯一、只增不改 | 是 | 返修表与盘点表都靠它配对 |
| `round` | `R1`…`Rn` | 是 | 意见首次出现的轮次 |
| `reviewer` | 评审人标识（`Editor` / `Reviewer 3` / 自审视角名） | 是 | 异构评审人，见 §5 |
| `layer` | `L1`–`L6` 六层检查面之一 | 是 | 见 §4；覆盖面由 `review-pair --report` 统计 |
| `level` | `CRITICAL` / `MAJOR` / `MINOR` | 是 | 收敛判据只看 CRITICAL/MAJOR |
| `locate` | 定位到原文（节号/图表号/行号/页码） | 是 | 写「全文」「通篇」= 形态错：无法核验是否修好 |
| `comment` | 意见摘要（须能回溯到原文；原文存 `40-review/raw/`） | 是 | **不得改写评审人立场** |
| `verdict` | `accept` / `reject` / `defer` / `pending` | 是 | **人工闸门 G22**：agent 只能填 `pending` |
| `reason` | 裁定理由；`reject` 必填；`defer` 须写 `→R<n>` | 条件 | 空理由的 reject = 形态错 |
| `state` | `open` / `fixed` / `verified` / `rejected` / `deferred` | 是 | `verified` 必须有复验锚（见 §3） |

## 3. 返修表列规格（`41-response-to-review.md`）

```markdown
| id | round | locate | change | evidence |
|---|---|---|---|---|
| R-1 | R1 | §3.2 表 2 + §4.2 第 2 段 | 重算 AVE/CR，补 Fornell-Larcker 表；措辞降为 guarded | §4.2 表 4；verify task-traceability PASS |
```

| 列 | 取值 | 必填 | 说明 |
|---|---|---|---|
| `id` | 必须存在于意见表 | 是 | 孤儿返修行 = 硬 FAIL（改了没人要求改的东西，属未授权改动） |
| `round` | 实际返修的轮次（≥ 意见轮次） | 是 | 跨轮返修可写 `R3` |
| `locate` | 改动落在哪（节/表/图/文件） | 是 | 与意见 `locate` 不要求相同（可换位置解决） |
| `change` | 改了什么（一句话，可核验） | 是 | 写「已修改」= 形态错 |
| `evidence` | 复验锚：稿内位置 / 判据命令 / 复算产物 | 条件 | `state=verified` 时必填 |

---

## 4. 六层检查面（每条意见必须归层）

| 层 | 检查什么 | 典型意见 |
|---|---|---|
| `L1` 论证链 | RQ → 方法 → 结果 → 结论是否闭合，有无跳跃 | 「结论回答了 RQ2，但结果没有对应分析」 |
| `L2` claim–证据 | 每句主张是否有对应证据与门限，等级是否匹配 | 「AVE 0.35 低于门限」 |
| `L3` 新颖性 | 相对已有文献的增量是否说清、是否被高估 | 「与 X (2023) 的差别只是样本城市」 |
| `L4` 语言 | AI 腔、模板句、术语不一致、时态 | 「Significantly 用于描述统计」 |
| `L5` 图表规范 | 编号/标题/单位/显著性标注/可读性 | 「Table 3 缺样本量与单位」 |
| `L6` 表征与统计完整性 | 缺失值、样本量披露、稳健性、多重比较 | 「未报 N 与缺失处理」 |

**覆盖面**：`review-pair --report` 输出各层意见数；`--require-layers 6` 时缺层判 FAIL（用于「投稿前全层自审」场景，日常轮次不强制）。

---

## 5. 多评审人（异构，不是复制）

- 每轮 **≥2 个异构视角**；异构 = 关注层不同（如 A 偏 L1/L3、B 偏 L2/L6），不是同一 prompt 跑两遍；
- 每个评审人**独立出报告**（互不可见），再合并成一张意见表——合并时只做去重与编号，**不改立场**；
- 评审人标识进 `reviewer` 列，`--min-reviewers 2` 可强制（同一轮 ≥2 个不同 reviewer）。

---

## 6. 判据（`tools/review-pair.py`）

| # | 判据 | 违反 |
|---|---|---|
| P-1 | 意见表 `id` 唯一，`round`/`layer`/`level` 取值合法 | rc=2（形态错） |
| P-2 | 每条意见 `verdict` 已裁定（非 `pending`） | FAIL（`--allow-pending` 可放行并记 warn） |
| P-3 | `reject` 必须有 `reason`；`defer` 的 `reason` 须写 `→R<n>` | rc=2 |
| P-4 | `accept` 必须在返修表有 ≥1 行配对，且 `change` 非空 | FAIL |
| P-5 | 返修表 `id` 必须存在于意见表（孤儿返修行 = 未授权改动） | FAIL |
| P-6 | `state=verified` 的返修行 `evidence` 必填 | FAIL |
| P-7 | `state` 与 `verdict` 自洽（accept→fixed/verified；reject→rejected；defer→deferred） | rc=2 |
| P-8 | 同轮 `reviewer` 数 ≥ `--min-reviewers`（默认 2） | FAIL |
| P-9 | 意见覆盖的层数 ≥ `--require-layers`（默认 0 = 不查；设为 6 时按 L1–L6 查缺） | FAIL |

**形态侧的两条硬约束**（C1，2026-11-28 起）：

- 意见表**只认第一张表**；文件里出现第二张表即 `FormError`——按轮拆表会让后续轮次被静默忽略，
  而收敛判据只数读到的行，等于"不写进第一张表的轮次自动算零新增"；
- `42-round-plan-r<N>` 存在而意见表无该轮行时，打 `[warn]` 但不改退出码（可能确实零意见），
  提示把结论写进 `43-round-summary.md`。

## 7. 收敛判据（防「评审表演」）

**连续两轮无新增 CRITICAL/MAJOR** 才可进定稿：

```
converged ⟺ 存在轮次 N ≥ 2，使 round N 与 N-1 的新增 CRITICAL/MAJOR 均为 0
```

- 「新增」= 该意见行的 `round` 列等于该轮（跨轮复现的老问题记 `43-round-summary.md`，不重复计新增）；
- `--require-converged` 时未收敛 → FAIL（投稿前的硬门）；
- 只有 MINOR 的轮次不得触发收敛中断——每轮都刷 MINOR 属评审表演，`--report` 会给出
  `minor_ratio`，>0.8 且意见≥5 时提示「疑似刷 MINOR」。

**阈值常量**（`tools/review-pair.py`）：`MINOR_RATIO_WARN=0.8`、`MINOR_COMMENTS=5`、
`DEFAULT_MIN_REVIEWERS=2`、`DEFAULT_REQUIRE_LAYERS=0`。

---

## 8. 版本对账

分析 `fingerprint` 变化（新增 step / 回填 outcome）→ 点名受影响 claim → 对应意见行在
`43-round-summary.md` 标「需复验」。`review-pair --report` 读取 `20-lit/24-trace-matrix.md`
的 `stale` 行数并提示；矩阵缺失时只给 warn（不阻塞，因为评审可能早于追溯矩阵建立）。
