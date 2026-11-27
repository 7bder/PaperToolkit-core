# 领域档与碎片库（L1 知识层）

> 契约：`profiles/*.yaml` 字段见本文 §2；碎片索引 `static/manifest.yaml`（`10-doc-refs.py` 双向校验）
> 守卫：`scripts/guards/40-profiles.py`（差异/碎片/生成/换档必变，四条都查）
> 设计出处：`design/DESIGN-new-project-v2.md` §3.1（四轴 profile 体系）

---

## 1. 现有档（10 个）

| 档 | 轴（evidence_form → reporting） | 相对基类的关键是"多要求什么" |
|---|---|---|
| `00-base-empirical` | 全形态 | 通用下限：plan/skeleton、claims-map、refs.json |
| `10-materials-chemistry` | experiment | 单次测量须标 `single determination`；专有二进制走人工闸门；`figures/extracted/manifest.md` |
| `10-clinical` | experiment, survey → consort+strobe | 伦理批件 + 试验注册；效应量 + CI；缺失机制 |
| `10-earth-transport` | survey, secondary, simulation → strobe | 空间单元与坐标系披露；时间窗敏感性；分区体系稳定性；`10-data/12-spatial-audit.md` |
| `20-social-science-survey` | survey → strobe | 抽样框/应答率；信效度（α/CR/AVE）；同源偏差；因果措辞 strict；`10-data/13-instrument.md` |
| `21-social-science-qual` | qualitative → coreq+srqr | 编码本 + 饱和 + 反身性 + 成员核验；双编码；`14-codebook.md`/`15-saturation.md` |
| `22-social-science-secondary` | secondary → strobe | 数据来源登记（版本/获取日期）；复算边界；口径跨年一致性；`16-source-registry.md` |
| `30-cs-ml` | experiment, simulation | baseline 原文核对；算力与环境披露；消融必做；数据泄漏排查；`analysis/reproduce.md` |
| `90-zh-journal` | 叠加档（zh） | GB/T 7714 碎片；中文字数口径；术语中英首现规则；`60-submission/zh-abstract.md` |
| `91-zh-social` | 叠加档 = 20 + zh | 中文社科投搞常见组合；继承 20 的 strobe 与全部加严 |

> 设计列表是 9 档；第 10 个 `91-zh-social` 是**叠加样例**（中文 + 问卷），
> 用于证明 `extends` 列表合并不丢档（CHANGELOG D-16）。

---

## 2. 只写差异：`extends` 合并规则

```yaml
schema: 1
id: 20-social-science-survey
extends: 00-base-empirical      # 或 extends: [00-base-empirical, 90-zh-journal]
axes: {...}                     # 收窄轴：子档声明即最终值（不并集）
evidence_policy: {...}          # 只写新增/改值的键，其余继承
back_matter: [...]              # 追加（基类 6 件不重复写）
fragments: [...]                # 追加
assertion_floor: [...]          # 追加（基类下限仍在）
notes: >                        # 人读说明，不进产物
```

| 键类型 | 合并语义 | 为什么 |
|---|---|---|
| 顶层 dict（`axes` / `evidence_policy`） | 递归合并，子档覆盖同名键 | 只写差异 |
| `axes.evidence_form` / `axes.reporting` / `axes.language` | **替换**（子档声明即最终值） | 这是"收窄轴"：材料档只要 experiment，不能被基类的五形态并集稀释 |
| `back_matter` / `fragments` / `assertion_floor` | **追加去重** | 基类下限与后页永远在，领域只加不减 |
| 标量（`id` / `paper_type`） | 后写覆盖 | 叠加时后者说了算 |

`extends` 支持列表：按序合并（后者覆盖标量），所以 `91-zh-social extends [20-social-science-survey]`
+ 自己声明 zh 增量即可，既保留社科加严又拿到中文引用制。

**成环与悬空父档都是 rc=1**（守卫 P-1），不会静默降级成平坦档。

---

## 3. 报告规范 → 任务（`for_each`）

`assets/tasks/task-reporting-checklist.yaml` 带 `for_each: reporting`：
profile 声明几个规范，就展开几条任务（id 加 `-<std>` 后缀，`{std}` 占位替换）：

```text
20-social-science-survey   → task-reporting-checklist-strobe
21-social-science-qual     → task-reporting-checklist-coreq + -srqr
00-base-empirical          → （不发射，告警：for_each 未被 profile 声明）
```

- 规范的 id 必须在 `static/manifest.yaml` 登记，否则 **rc=1**（悬空碎片 = 任务指向不存在的清单）；
- 对照表由两条断言把关：`files`（表在不在）＋ `count_distinct`（行数须等于该规范的 `items`，
  且「稿件定位」列去重数 ≥ `round(items × 0.7)`）。条目数取自 `static/manifest.yaml` 并在
  **生成期**落实，改条目数不必回头改模板；碎片没登记 `items` → rc=1，不许退化成只判文件存在。
- 表头模板：`assets/reporting-checklist.template.md`（列名即判据定位键，改名即形态错）。
- 能力边界：只拦机械凑数（同一句复制 N 遍、整列「全文」）；定位指得对不对，归评审环 L2。

---

## 4. 加一档 / 加一碎片（两步，不动生成器）

```bash
# ① 加档（只写差异）
$EDITOR profiles/40-xxx.yaml

# ② 若声明了 reporting/fragments，加碎片并登记
$EDITOR static/reporting/xxx.md
$EDITOR static/manifest.yaml        # fragments: [{id: xxx, path: static/reporting/xxx.md, ...}]

# ③ 守卫（缺一即红）
python scripts/guards/40-profiles.py          # 差异/碎片/生成/换档必变
python scripts/guards/40-profiles.py --selftest
python scripts/guards/10-doc-refs.py          # manifest ↔ 磁盘双向
```

守卫 P-3 会拦住"加了档但和基类一模一样"，P-6 会拦住"换档产物不变"——这两条是
"加一域 = 加一文件"这个承诺的机器证据，不靠自觉。

---

## 5. 断言与政策的边界（别把学科判断写进断言）

- **断言只做领域无关的结构下限**：文件在不在、是否四件齐、能否复算、追溯是否孤儿；
- **学科差异全在 `evidence_policy` 与 AC 文本**：如 `causal_wording: strict`、
  `instrument_validity`、`spatial_unit_disclosure`；
- 断言块在社科/自科档间逐字同源的必须同源；确因证据形态不成立的另起任务 id
  （`task-analyze-survey` vs `task-analyze-experiment`），**禁止在断言里做学科分支**。

## 6. 已知边界

| 边界 | 现状 |
|---|---|
| 对照表的内容质量 | `count_distinct` 只保证「条数齐、定位不重复」；定位对不对归评审环 L2 与人 |
| `count_distinct` 的列名耦合 | 表头列名改名即形态错（rc=2）；须照 `assets/reporting-checklist.template.md` |
| 出版社制式（Elsevier/Springer 模板） | 未建碎片（与 docx 后端一并考虑；无假绿，只是缺能力） |
| `paper_type` 只接受 `empirical` | 其他取值 **rc=1 直接拒绝**（静默降级比缺功能更糟）；review 专属链见 M7b 遗留 3 |
