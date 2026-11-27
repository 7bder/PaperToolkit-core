# 评审环运行手册（P6a）

> 契约：`contracts/review-loop.schema.md`（载体、列、判据 P-1…P-9、收敛口径）
> 机检：`tools/review-pair.py`　闸门：G22（裁定权在人）/ G21（定稿放行）
> 设计出处：`design/DESIGN-new-project-v2.md` §7.4（P03 r1–r6 双评审人实证）

---

## 1. 一轮怎么走（五步，缺一即不成立）

```bash
# ① 评审人独立出报告 → 原文存档（不改写立场）
40-review/raw/<reviewer>-r<N>.txt          # 评审原话（docx 抽取或邮件正文）

# ② 合并成意见表（agent 可起草；verdict 一律 pending）
40-review/40-comments.md

# ③ 作者裁定（人工闸门 G22）+ 写同轮返修计划
40-review/42-round-plan-r<N>-<date>.md

# ④ 按计划改稿 → 逐条登记返修
40-review/41-response-to-review.md

# ⑤ 机检 + 收敛判定
python tools/review-pair.py --project .                      # 评审中：可加 --allow-pending
python tools/review-pair.py --project . --require-converged  # 投稿前硬门
```

**顺序铁律**：先裁定再动稿。没有 `verdict=accept` 就改稿 = 未授权改动，返修表会判 P-5 孤儿行。

---

## 2. 意见表怎么写（易错点）

| 易错 | 后果 | 正确做法 |
|---|---|---|
| `locate` 写「全文」「通篇」 | rc=2（无法核验是否修好） | 定位到 `§3.2 表 2`、`§5 第 2 段`、`Fig.3`、行号 |
| `comment` 改成自己顺手的说法 | 立场被篡改，作者按错误的意见改稿 | **摘录 + 最小归纳**，原文留 `40-review/raw/` |
| 一条意见拆成多条同义行 | 重复计新增，收敛永久失败 | 去重后编号；跨轮复现的老问题记 `43-round-summary.md` |
| 级别随手给 MINOR | 触发「刷 MINOR」告警，且掩盖真实风险 | 按契约 §4 的层与级别定义给；`--report` 会给出 `minor_ratio` |
| `verdict` 由 agent 填 accept | 越过 G22，作者被代言 | agent 只填 `pending`，裁定列留空给人 |

`defer` 的理由必须写清推到哪轮（`→R3`），否则 rc=2——「以后再说」等于意见失踪。

---

## 3. 六层检查面怎么分工（异构评审人）

| 评审人视角 | 主责层 | 不问的层 |
|---|---|---|
| 方法/统计评审 | L2 claim–证据、L6 表征与统计完整性 | L4 语言 |
| 领域/理论评审 | L1 论证链、L3 新颖性 | L5 图表细节 |
| 语言/编辑评审 | L4 语言、L5 图表规范 | L2 统计口径 |
| Editor | 全层抽检 + 期刊契合度 | —— |

异构 = **关注层不同**，不是同一 prompt 跑两遍。`review-pair --min-reviewers`（默认 2）按轮检查评审人数。

---

## 4. 收敛判据怎么读

```
新 增 CRIT/MAJOR：{'R1': 3, 'R2': 1, 'R3': 0, 'R4': 0} → 收敛：是（R4）
```

- 只有**连续两轮**新增 CRITICAL/MAJOR 都为 0 才算收敛（R3+R4 干净，R2 不算）；
- 轮次来自 `42-round-plan-r<N>-*.md` 的存在 + 意见表 `round` 列 —— **没有返修计划的轮次不算一轮**；
- `minor_ratio > 0.8` 且意见 ≥5 条 → 告警「疑似刷 MINOR 凑轮次」，因为这种轮次永远不会触发收敛中断；
- `--require-converged` 是投稿前硬门（G21）；日常轮次不加，否则第一轮就红。

---

## 5. 版本对账

分析 `fingerprint` 变化（新增 step / 回填 outcome）→ `20-lit/24-trace-matrix.md` 出现 `stale` 行
→ `review-pair` 在收敛时给出 warn：受影响 claim 的评审结论需复验。

处置：在 `43-round-summary.md` 对应行标「需复验」，并在下一轮意见表里以 `MAJOR` 复现——
不要因为「上轮已修」就跳过复验（复算结果变了，结论可能不再成立）。

---

## 6. 与其它环节的接口

| 上游 | 接口 |
|---|---|
| P5 合稿审计 | `task-assembly-audit` 未 done → 本任务 `blocked`（`depends_on`） |
| `consistency-check.py` | 引用/编号/术语三类问题直接进意见表（层 L5/L4） |
| `trace-build.py` | `stale` 行 → §5 版本对账 |
| `verify.py` | 评审任务的 `run` 断言执行本工具：`review-pair` 非零即任务红 |

**不做**：不做自动返修（改稿是作者的活）；不做「AI 评审 AI 稿」的单人闭环——评审人必须异构，
且裁定权在人。
