# assets/ — 契约模板（人读说明）

> JSON 模板内**不得放注释**（`json.loads` 会失败），故字段说明统一收敛到本文件（见 `design/20-assets-static-spec.md` §2.3）。

## analysis-manifest.template.json

对齐 `contracts/analysis-manifest.schema.json`。一个 step 的字段：

| 字段 | 取值 | 说明 |
|---|---|---|
| `id` | `NN-kebab` | 步骤顺序位，如 `02-transfer-detect` |
| `round` | `feasibility` \| `demand` | 可行性轮 / 需求轮 |
| `hypothesis` | string \| null | **跑前**登记预期；无假设写 `null` 并在 step.md 给理由 |
| `outcome` | `confirmed`\|`refuted`\|`exploratory`\|`pending` | **跑后**回填 |
| `superseded_by` | string \| null | 转向协议：旧 step 指向新 step |
| `inputs` / `outputs` | `[{path,kind,hash?}]` | 中间产物必须落盘 `out/` |
| `params` | object | 必含稳健性段（主口径 + 已测替代值） |
| `summary_keys` | string[] | 可被正文/图表引用的数值键，须 ⊆ summary.json |
| `claims` | `C-N`[] | 支撑的 claim |
| `recomputable` | bool | 接 external 结果必须 `false` |
| `source_hash` | `sha256:…` | 变化 → fingerprint 变 → stale FAIL |
| `run` | string | 复现命令 |

## verify-manifest.template.json

对齐 `contracts/verify-manifest.schema.json`。顶层 `{"schema":2,"tasks":[…]}`；每个 task = `{task, description?, assertions}`。
- **空 `assertions` = 形态错（rc=2）**，禁止静默 PASS；
- `schema` 必须为 `2`，`verify.py` 拒绝旧版本；
- 断言类型（8 类）：`files` / `json_files` / `globs` / `absent_paths` / `run` / `recompute` / `trace` / `count_distinct`。

## worklist.template.md

对齐 `contracts/worklist.schema.md`。**派生视图**：由 `adapters/gen-worklist-track.py` 生成，人不得手改本体；回填 = 人做完 → 重跑生成命令 → 视图自刷新。列序固定：`id | 做什么 | 目标路径 | 分档 | 判据 | 回填方式 | 状态 | 备注`。
## tasks/*.yaml（M4 新增）

任务模板库：一个任务一个文件，`id` 必须等于文件名。字段与动态展开见
`references/40-analysis-pipeline.md` §8。**新增任务 = 加一个 yaml，不改生成器**。

## draft-order.template.json（M3）

合稿器 `tools/assemble-draft.py` 的输入契约，字段见 `references/50-draft-to-typeset.md` §1.1。
JSON 不能放注释，故模板里不放 `_comment`（未知键会被判 rc=2）。
