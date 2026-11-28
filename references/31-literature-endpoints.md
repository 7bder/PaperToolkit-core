# 31 · 文献索引 endpoint 参考（验真门控面）

> 阅读顺序 #31 · 参数真源：`contracts/literature-endpoints.yaml`；实现：`tools/refs-gate.py`。
> 本文件只写本仓已实现/已实测的行为，不写通用教科书常识。

## 0. 公共约定

- **User-Agent**：`paper-toolkit-refs-gate/1.0 (+https://github.com/7bder/PaperToolkit)`。
- **Accept**：`application/json, application/atom+xml, text/xml, */*`——arXiv 只出 Atom XML，其余出 JSON。
- **限速**：默认 `MIN_INTERVAL_S = 1.0`；`export.arxiv.org` 取 **3.5s**（官方要求程序化请求 ≥3s，超速返回 **406** 且窗口累积）。
- **重试**：`RETRIES = 2`、`BACKOFF_S = 2.0`；重试状态码 `408/425/429/406/500/502/503/504`。
- **验真四态**：`verified / id_mismatch / suspected / unresolvable`。
- **反幻觉**：命中记录原样入 `21-candidates.json`，不得由 agent 重写题名/年份/指标；验真只做“相似度 ≥0.70 且期刊/年份一致且未撤稿”的比对。
- **scoping 配额**：`modes/data-first.yaml` 的 `scoping_quota: 30`；`--round scoping` 超限 rc=1。
- **strict 门**：`--strict` 下任一非 `verified` → rc=1；`advisory` 只报表不拦。

## 1. OpenAlex

- base URL：`https://api.openalex.org`
- DOI 直查：`GET /works/doi:<doi>`（DOI 先 `quote(..., safe="")`）
- 标题检索：`GET /works?search=<query>&per-page=1`
- 读取字段：`display_name` / `publication_year` / `primary_location.source.display_name` / `is_retracted`
- 限速：1 req/s

## 2. Crossref（DOI 权威面）

- base URL：`https://api.crossref.org`
- DOI 直查：`GET /works/<doi>`
- 标题检索：`GET /works?query.bibliographic=<query>&rows=1`
- 读取字段：`message.title[0]` / `message.issued.date-parts[0][0]` / `message.container-title[0]` / `message.update-to[].type`
- 限速：1 req/s

## 3. Semantic Scholar（CS/交叉面）

- base URL：`https://api.semanticscholar.org`
- DOI 直查：`GET /graph/v1/paper/DOI:<doi>?fields=title,year,venue,isRetracted`
- 标题检索：`GET /graph/v1/paper/search?query=<query>&limit=1&fields=title,year,venue,isRetracted`
- 读取字段：`title` / `year` / `venue` / `isRetracted` / `externalIds.DOI`
- 限速：免 key 连发易 429；默认 1s，有 `S2_API_KEY` 时可提速（不作 CI 硬门禁）

## 4. arXiv（预印本面）

- base URL：`https://export.arxiv.org`
- 编号直查：`GET /api/query?id_list=<id>`（`arXiv:` 前缀与 `10.48550/arXiv.` 先剥掉；旧式斜杠 id 做 URL 转义）
- 标题检索：`GET /api/query?search_query=ti:<phrase>&max_results=1`
- 响应：Atom XML（`http://www.w3.org/2005/Atom`）
- 读取字段：`entry.title` / `entry.published` / `arxiv:journal_ref` / `arxiv:doi`
- 限速：≥3.5s；非 arXiv DOI 无编号时 **not_applicable**，不发请求
- 口径：arXiv 编号与 `10.48550/arxiv.*` 形态 DOI 不做 `id_mismatch` 降档（三家 JSON 索引结构性缺席，标题回退为其而设）

## 5. PubMed（发现面专用，不参与验真门控）

- base URL：`https://eutils.ncbi.nlm.nih.gov/entrez/eutils/`
- 检索：`esearch.fcgi?db=pubmed&term=<query>&retmode=json&retmax=<n>`
- 题录：`esummary.fcgi?db=pubmed&id=<pmid,...>&retmode=json`
- 用途：只用于发现/收集候选，命中原样入 `21-candidates.json`；**不参与** `tools/refs-gate.py` 的四索引验真。

## 6. 判定口径（与 `tools/refs-gate.py::decide` 对齐）

- `answered` = 四索引中真正给出可读应答者；`unavailable`（429/5xx/解码失败）不计入。
- `hits` = `answered` 中 `matched` 的数量；`need = min(--min-hits, pool)`，默认 `min-hits=2`。
- `answered < min-answered` → `unresolvable`（应答面不足，判不了）。
- `hits == 0`：有 DOI/arXiv 编号 → `suspected`；纯标题 → `unresolvable`。
- 撤稿 → `suspected`。
- 缺 title 或（year 与 venue 全缺）→ `unresolvable`（缺的是比较输入，不是文献可疑）。
- 标题相似度不足 / 期刊年份都对不上：有标识符 → `suspected`，纯标题 → `unresolvable`。
- DOI 按标识符三面 404、标题轮救回 → `id_mismatch`（“真文献 + 编造 DOI”）。
