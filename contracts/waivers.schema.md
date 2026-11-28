# waivers 契约（contracts/waivers.schema.md）

> L0 契约 · 版本 `schema: 1` · 载体 Markdown（`00-admin/08-waivers.md`）
> 机检：`tools/verify.py` 的 `load_waivers`（列数 / 空值）；反向用例在 `scripts/guards/30-verify-selftest.py`。

## 1. 作用

把某条**非 CRITICAL** 断言的一次失败，经**人签发**改成 `WAIVED`（不计入 FAIL）。

CRITICAL 断言（`run` / `recompute` / `trace`）**不可豁免**：即便台账里有对应行，命中即 rc=2，
不得只降级为 WAIVED（`CRITICAL_TYPES`，见 CHANGELOG D-9）。

## 2. 形态（硬约束）

| 编号 | 断言 | 签发人 | 日期 | 理由 |
|---|---|---|---|---|
| W-1 | A2 | 陈琦 | 2026-11-28 | 原始数据缺失导致该表无法补齐，已在正文 Limitations 披露 |

- **5 列必填**。缺列或缺值 → **rc=2（形态错）**：既不降级为 FAIL，也不当作"没有 waiver"；
- `编号` 须以 `W-` 开头，同一份台账内唯一，写后不改（作废请追加新行并在理由中引用旧号）；
- `断言` 填 `verify-manifest.json` 里的断言 `id`（如 `A2`、`F1`、`CD3`），不是类型名；
- `签发人` 填真实姓名，**agent 不得代签**——"waiver 签发"是人闸门；
- `日期` 为 `YYYY-MM-DD`；
- `理由` 说明**为什么可接受**，不得写「暂时跳过」「待补」这类无判据的措辞。

## 3. 判定顺序

1. 断言 FAIL 且其 `id` 在台账内：类型属 CRITICAL → rc=2；否则记 `WAIVED`（不算 FAIL）；
2. 台账形态不符 → 整份 verify 直接 rc=2，**不执行任何断言**——避免用半张表换绿灯；
3. 台账不存在 → 视为无 waiver（正常路径，不报错）。

## 4. 与人工闸门的关系

| 项 | 归属 |
|---|---|
| 是否允许豁免 | 人（签发人列即凭证） |
| 豁免哪条断言 | 人（断言列） |
| 豁免是否生效 | 机器（列数与 CRITICAL 双重校验） |

缺了签发人与理由，这台账退化成"agent 自己加一行就能把失败变通过"，G4 的最后一块板就是软的。

## 5. 变更

加列或改语义须升 `schema`，并同步 `load_waivers` 与 30 号守卫的反向用例（缺列 / 空签发人各一条）。
