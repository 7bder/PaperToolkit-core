#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""adapters/typeset-latex.py — 排版后端（md 单一真源 → LaTeX 派生物 + 回读校验）

契约面：`references/50-draft-to-typeset.md` §3。装配链第 4 步：`draft.md` → `main.tex`。
本件是**后端适配器**：只做格式转换与结构回读，不创作内容、不补文献、不编造作者信息。

用法：
    python adapters/typeset-latex.py --in 30-manuscript/full-manuscript.md \\
        --out 50-typeset/latex/main.tex
    python adapters/typeset-latex.py --in ... --out ... --refs-json 20-lit/22-refs.json
    python adapters/typeset-latex.py --in ... --out ... --check     # 字节回归门禁
    python adapters/typeset-latex.py --in ... --out ... --verify    # 结构回读校验
    python adapters/typeset-latex.py --selftest

映射（逐条可回读）：
    `# 标题`            → `\\title{}` + `\\maketitle`（若出现多个 H1，首个为标题，其余作 `\\section`）
    `##` / `###` / `####` → `\\section` / `\\subsection` / `\\subsubsection`（H5、H6 → `\\paragraph`）
    `**粗**` `*斜*` `` `码` `` → `\\textbf` / `\\emph` / `\\texttt`（内容先转义再包裹）
    `$…$`              → 原样透传（行内公式不转义；`$` 落单时按文字转义）
    `- a` / `1. a`      → `itemize` / `enumerate`
    `| a | b |` + 分隔行 → `table` + `tabular`（列数取自表头）
    ``` 围栏            → `verbatim`（不转义）
    `Fig. N. 注` / `Table N. 注` → `figure`/`table` 环境 + `\\caption` + `\\label{fig:N}`/`tab:N`
    `[n]` / `[n,m]` / `[n-m]` → 给了 `--refs-json` 时转 `\\citep{key,…}`；未给时**保留原字面**（不编造引用键）
    `## References` + 指针  → 只出 `% TODO(bibliography)` 注释；不生成文献表

派生物标头（N7）：首行 `% GENERATED — do not edit`；不含时间戳——同输入必得同字节，
故 `--check` 可作回归门禁（时间戳会让每次重跑都判"不一致"）。

退出码：0 通过 / 1 转换或回读失败（含 refs-json 缺键、结构不一致）/ 2 用法错。

不做（M3 边界，见 references/50 §5）：不生成 `.bib`、不做期刊模板、不编译 PDF、
不补图片源、不做 docx（M6）。
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import tempfile

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.dont_write_bytecode = True                            # .pyc 内嵌本机绝对路径，属发布物污染

EXIT_OK, EXIT_FAIL, EXIT_USAGE = 0, 1, 2

GENERATED_HEADER = "% GENERATED — do not edit"
FENCE_MARKS = ("```", "~~~")
HEADING_RE = re.compile(r"^(#{1,6})[ \t]+(.*)$")
CAPTION_RE = re.compile(r"^(?:\*\*|__)?[ \t]*(Fig\.|Figure|Table)[ \t]*([0-9]{1,3})[ \t]*[.:：]"
                        r"[ \t]*(.*)$")
TABLE_SEP_RE = re.compile(r"^[ \t]*\|[ \t:|-]+\|[ \t]*$")
UL_RE = re.compile(r"^[ \t]*[-*+][ \t]+(.*)$")
OL_RE = re.compile(r"^[ \t]*[0-9]+[.)][ \t]+(.*)$")
REFS_POINTER_RE = re.compile(r"`([^`]+)`")
CITE_NUM_RE = re.compile(r"\[([0-9]+(?:[ \t]*[,，\-–][ \t]*[0-9]+)*)\]")
# --verify 的引用计数只认正文，与 read_md 的 para/list 口径对齐。
# 此前对全文计数：代码块里的 arr[1]、表注/图注里的 [1]、标题里的编号全被算成引用，
# 装配稿只要出现这些形态就必报「引用标记数不一致」——正常输入被卡在 P6b。
TEX_BLOCK_ENVS = ("verbatim", "verbatim*", "lstlisting", "Verbatim",
                  "table", "table*", "figure", "figure*", "tabular", "tabular*")
TEX_BLOCK_RE = re.compile(
    r"\\begin\{(?P<env>" + "|".join(re.escape(e) for e in TEX_BLOCK_ENVS) + r")\}"
    r".*?\\end\{(?P=env)\}", re.S)
TEX_HEADING_ARG_RE = re.compile(
    r"(?m)^\\(?:section|subsection|subsubsection|paragraph|subparagraph)\*?\{[^}]*\}")
HEADING_NUM_RE = re.compile(r"^[ \t]*[0-9]+(?:\.[0-9]+)*[.)]?[ \t]+")
RANGE_SEP_RE = re.compile(r"[-–]")
CJK_RE = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff]")
INLINE_TOKEN_RE = re.compile(r"(`[^`\n]+`)|(\*\*[^*\n]+\*\*)|(\*[^*\n]+\*)|(\$[^$\n]+\$)")
HTML_COMMENT_RE = re.compile(r"^[ \t]*<!--.*-->[ \t]*$")

_ESC = {
    "\\": r"\textbackslash{}", "&": r"\&", "%": r"\%", "$": r"\$", "#": r"\#",
    "_": r"\_", "{": r"\{", "}": r"\}", "~": r"\textasciitilde{}",
    "^": r"\textasciicircum{}",
}


def strip_heading_number(text: str) -> str:
    """去掉标题里的手写编号（LaTeX 自动编号）；整条都是编号则原样保留。"""
    stripped = HEADING_NUM_RE.sub("", text, count=1).strip()
    return stripped or text


def tex_escape(s: str) -> str:
    """转义 LaTeX 特殊字符（逐字符映射；不做同义改写）。"""
    return "".join(_ESC.get(ch, ch) for ch in s)


def render_inline(s: str) -> str:
    """行内渲染：先切出 `码`/粗/斜/公式 段，非标记段转义，标记段内容转义后包裹。"""
    out, pos = [], 0
    for m in INLINE_TOKEN_RE.finditer(s):
        out.append(tex_escape(s[pos:m.start()]))
        tok = m.group(0)
        if tok.startswith("`"):
            out.append(r"\texttt{%s}" % tex_escape(tok[1:-1]))
        elif tok.startswith("**"):
            out.append(r"\textbf{%s}" % tex_escape(tok[2:-2]))
        elif tok.startswith("*"):
            out.append(r"\emph{%s}" % tex_escape(tok[1:-1]))
        else:
            out.append(tok)          # 行内公式原样透传
        pos = m.end()
    out.append(tex_escape(s[pos:]))
    return "".join(out)


def convert_citations(text: str, refs_map, lineno_hint=None):
    """`[n]`/`[n,m]`/`[n-m]` → `\\citep{key,…}`（仅当给了 refs_map）。返回 (text, errors)。"""
    if refs_map is None:
        return text, []
    errors = []
    if not CITE_NUM_RE.search(text):
        return text, errors

    def repl(m):
        nums = []
        for part in re.split(r"[,，]", m.group(1)):
            part = part.strip()
            if not part:
                continue
            if RANGE_SEP_RE.search(part):
                ends = [e.strip() for e in RANGE_SEP_RE.split(part)]
                if len(ends) == 2 and all(e.isdigit() for e in ends):
                    lo, hi = int(ends[0]), int(ends[1])
                    if lo <= hi:
                        nums.extend(range(lo, hi + 1))
                        continue
                errors.append("引用区间无法解析：%s" % m.group(0))
                continue
            if part.isdigit():
                nums.append(int(part))
            else:
                errors.append("引用标记无法解析：%s" % m.group(0))
        keys = []
        for n in nums:
            key = refs_map.get(n)
            if key is None:
                errors.append("refs-json 缺第 %d 条（正文引用 %s）：不编造引用键" % (n, m.group(0)))
                continue
            if key not in keys:
                keys.append(key)
        if not keys:
            return m.group(0)
        return r"\citep{%s}" % ",".join(keys)

    return CITE_NUM_RE.sub(repl, text), errors


# ---------------------------------------------------------------- md 解析

def parse_md(text: str) -> dict:
    """把 draft md 解析成块列表。HTML 注释行（含生成标头）丢弃。"""
    doc = {"title": None, "blocks": [], "warns": []}
    lines = text.splitlines()
    i, n = 0, len(lines)
    while i < n:
        raw = lines[i]
        s = raw.strip()
        if not s or HTML_COMMENT_RE.match(raw):
            i += 1
            continue
        # 围栏
        if len(raw) - len(raw.lstrip()) <= 3 and s.startswith(FENCE_MARKS):
            mark = s[0]
            i += 1
            body = []
            while i < n and not (lines[i].strip().startswith(mark)
                                 and len(lines[i]) - len(lines[i].lstrip()) <= 3):
                body.append(lines[i])
                i += 1
            i += 1                                   # 跳过闭合行（缺闭合即读到文末）
            if i > n:
                doc["warns"].append("draft 存在未闭合围栏：按文末收口")
            doc["blocks"].append({"kind": "code", "lines": body})
            continue
        # 标题
        m = HEADING_RE.match(s)
        if m:
            level = len(m.group(1))
            doc["blocks"].append({"kind": "heading", "level": level,
                                  "text": m.group(2).strip()})
            i += 1
            continue
        # 表格
        if s.startswith("|") and i + 1 < n and TABLE_SEP_RE.match(lines[i + 1]):
            header = [c.strip() for c in s.strip("|").split("|")]
            i += 2
            rows = []
            while i < n and lines[i].strip().startswith("|"):
                rows.append([c.strip() for c in lines[i].strip().strip("|").split("|")])
                i += 1
            doc["blocks"].append({"kind": "table", "header": header, "rows": rows})
            continue
        # 列表
        mu, mo = UL_RE.match(raw), OL_RE.match(raw)
        if mu or mo:
            ordered = bool(mo)
            items = []
            while i < n:
                mu2, mo2 = UL_RE.match(lines[i]), OL_RE.match(lines[i])
                if ordered and mo2:
                    items.append(mo2.group(1).strip())
                elif not ordered and mu2:
                    items.append(mu2.group(1).strip())
                else:
                    break
                i += 1
            doc["blocks"].append({"kind": "list", "ordered": ordered, "items": items})
            continue
        # 图注/表注（单行）
        mc = CAPTION_RE.match(s)
        if mc:
            token = mc.group(1)
            doc["blocks"].append({
                "kind": "caption",
                "target": "fig" if token.startswith(("Fig", "Figure")) else "table",
                "number": int(mc.group(2)),
                "text": mc.group(3).strip(),
            })
            i += 1
            continue
        # 段落
        para = [s]
        i += 1
        while i < n:
            nxt = lines[i]
            ns = nxt.strip()
            if (not ns or HEADING_RE.match(ns) or ns.startswith("|")
                    or ns.startswith(FENCE_MARKS) or UL_RE.match(nxt)
                    or OL_RE.match(nxt)):
                break
            para.append(ns)
            i += 1
        doc["blocks"].append({"kind": "para", "text": "\n".join(para)})
    return doc


def _capture_title(doc: dict) -> dict:
    """首个 H1 作标题（正文不再重复出 section）；无 H1 记告警。"""
    for idx, b in enumerate(doc["blocks"]):
        if b["kind"] == "heading" and b["level"] == 1:
            doc["title"] = b["text"]
            rest = doc["blocks"][:idx] + doc["blocks"][idx + 1:]
            doc["blocks"] = rest
            return doc
    doc["warns"].append("draft 无 H1 标题：\\title 记为 Untitled（请补标题，不代拟）")
    doc["title"] = None
    return doc


# ---------------------------------------------------------------- tex 渲染

HEADING_CMDS = {1: "section", 2: "section", 3: "subsection", 4: "subsubsection",
                5: "paragraph", 6: "paragraph"}
# 回读比对的键空间 = tex 命令名（md 层级先映射到命令，两侧才可比）
LEVEL_TO_CMD = dict(HEADING_CMDS)


def _preamble(doc: dict, has_cites: bool, has_tex_cjk: bool) -> list:
    out = [
        GENERATED_HEADER,
        "% generated by adapters/typeset-latex.py from the assembled draft (md is the single source)",
        "% 派生物：改动会在下次生成时被覆盖；源见 order.json 与 30-manuscript/sections/",
        "% 不含时间戳：同输入必得同字节（--check 依赖此性质）",
        "% !TEX program = xelatex",
        r"\documentclass[11pt,a4paper]{article}",
        r"\usepackage[margin=2.5cm]{geometry}",
        r"\usepackage{graphicx}",
        r"\usepackage{booktabs}",
        r"\usepackage{amsmath,amssymb}",
        r"\usepackage{hyperref}",
    ]
    if has_cites:
        out.append(r"\usepackage[round]{natbib}")
    if has_tex_cjk:
        out.append(r"\usepackage{xeCJK}       % 含中日韩字符：须用 xelatex/lualatex 编译")
    title = doc.get("title") or "Untitled"
    out.append(r"\title{%s}" % render_inline(title))
    out.append("% TODO(author): 作者/单位/通讯信息须由作者提供——生成器不编造")
    out.append(r"\author{}")
    out.append(r"\date{}")
    return out


def _norm_heading_key(text: str) -> str:
    return re.sub(r"[*_`#]", "", text or "").strip().strip(":：").lower()


def merge_table_captions(blocks: list) -> list:
    """表注与相邻表格块合并成一张表（表注在前或在后都认）。

    不合并会让同一张表在 tex 里出现两个 table 环境（一个带注、一个带数据）。
    """
    out, i = [], 0
    while i < len(blocks):
        b = blocks[i]
        nxt = blocks[i + 1] if i + 1 < len(blocks) else None
        if (b["kind"] == "caption" and b["target"] == "table"
                and nxt and nxt["kind"] == "table"):
            merged = dict(nxt)
            merged["caption"] = b["text"]
            merged["number"] = b["number"]
            out.append(merged)
            i += 2
            continue
        if (b["kind"] == "table" and nxt and nxt["kind"] == "caption"
                and nxt["target"] == "table"):
            merged = dict(b)
            merged["caption"] = nxt["text"]
            merged["number"] = nxt["number"]
            out.append(merged)
            i += 2
            continue
        out.append(b)
        i += 1
    return out


def effective_blocks(doc: dict) -> tuple:
    """归一为「进正文的块」。返回 (blocks, refs_pointer, todo_items)。

    - 表注与表格块合并；
    - `References` 节不进正文（只留指针 → TODO 注释）；
    - `待确认项` 节不进正文（→ `% TODO-ITEM` 注释，内部清单不得印进 PDF）。
    """
    blocks, refs_pointer, todo_items = [], None, []
    mode = None
    for b in merge_table_captions(doc["blocks"]):
        if b["kind"] == "heading":
            key = _norm_heading_key(b["text"])
            if key.startswith(("references", "reference", "参考文献")):
                mode = "refs"
                continue
            if key.startswith(("待确认项", "outstanding", "todo")):
                mode = "todo"
                continue
            mode = None
            blocks.append(b)
            continue
        if mode == "refs":
            if b["kind"] == "para" and refs_pointer is None:
                m = REFS_POINTER_RE.search(b["text"])
                refs_pointer = m.group(1) if m else b["text"]
            continue
        if mode == "todo":
            if b["kind"] == "list":
                todo_items.extend(b["items"])
            elif b["kind"] == "para":
                todo_items.append(b["text"].replace("\n", " "))
            continue
        blocks.append(b)
    return blocks, refs_pointer, todo_items


def render_tex(doc: dict, refs_map, keep_numbers: bool = False) -> tuple:
    """返回 (tex, errors, warns)。确定性：无时间戳、无随机。"""
    errors: list = []
    warns = list(doc.get("warns") or [])
    blocks, refs_pointer, todo_items = effective_blocks(doc)
    has_cites = bool(CITE_NUM_RE.search(json.dumps(blocks, ensure_ascii=False)))
    has_cjk = bool(CJK_RE.search(json.dumps(blocks, ensure_ascii=False))) \
        or bool(CJK_RE.search(doc.get("title") or ""))

    out = _preamble(doc, has_cites and refs_map is not None, has_cjk)
    out.append("")
    out.append(r"\begin{document}")
    out.append(r"\maketitle")
    out.append("")

    for b in blocks:
        kind = b["kind"]
        if kind == "heading":
            cmd = HEADING_CMDS[b["level"]]
            htext = b["text"] if keep_numbers else strip_heading_number(b["text"])
            out.append(r"\%s{%s}" % (cmd, render_inline(htext)))
            out.append("")
        elif kind == "para":
            txt = render_inline(b["text"])
            txt, errs = convert_citations(txt, refs_map)
            errors += errs
            if not txt.strip():
                continue
            out.append(txt)
            out.append("")
        elif kind == "list":
            env = "enumerate" if b["ordered"] else "itemize"
            out.append(r"\begin{%s}" % env)
            for item in b["items"]:
                txt = render_inline(item)
                txt, errs = convert_citations(txt, refs_map)
                errors += errs
                out.append(r"  \item %s" % txt)
            out.append(r"\end{%s}" % env)
            out.append("")
        elif kind == "table":
            ncol = max(1, len(b["header"]))
            out.append(r"\begin{table}[htbp]")
            out.append(r"  \centering")
            if b.get("number") is not None:
                out.append(r"  \caption{%s}" % render_inline(b.get("caption") or ""))
                out.append(r"  \label{tab:%d}" % int(b["number"]))
            else:
                out.append("  % TODO(caption): 表注须由作者在 order.tables 给出——生成器不代拟")
            out.append(r"  \begin{tabular}{%s}" % ("l" * ncol))
            out.append(r"    \toprule")
            out.append("    " + " & ".join(render_inline(c) for c in b["header"]) + r" \\")
            out.append(r"    \midrule")
            for row in b["rows"]:
                cells = list(row) + [""] * (ncol - len(row))
                out.append("    " + " & ".join(render_inline(c) for c in cells[:ncol])
                           + r" \\")
            out.append(r"    \bottomrule")
            out.append(r"  \end{tabular}")
            out.append(r"\end{table}")
            out.append("")
        elif kind == "code":
            out.append(r"\begin{verbatim}")
            out.extend(b["lines"])
            out.append(r"\end{verbatim}")
            out.append("")
        elif kind == "caption":
            if b["target"] == "fig":
                out.append(r"\begin{figure}[htbp]")
                out.append(r"  \centering")
                out.append("  % TODO(graphics): draft 只带图注；图源须人工确认（生成器不猜文件名）")
                out.append(r"  \caption{%s}" % render_inline(b["text"]))
                out.append(r"  \label{fig:%d}" % b["number"])
                out.append(r"\end{figure}")
            else:
                out.append(r"\begin{table}[htbp]")
                out.append(r"  \centering")
                out.append(r"  \caption{%s}" % render_inline(b["text"]))
                out.append(r"  \label{tab:%d}" % b["number"])
                out.append("  % TODO(tabular): 仅表注在稿、表体缺失，须人工补 data")
                out.append(r"\end{table}")
            out.append("")
        else:
            errors.append("未知块类型：%s" % kind)

    # 参考文献：只出 TODO，不生成文献表（不编造文献）
    if refs_pointer is not None:
        out.append("%% TODO(bibliography): 参考文献真源为 %s；转 .bib 与文献表排版属交付闸门，"
                   "生成器不编造文献表" % refs_pointer)
        out.append("% 补齐后在此处放 \\bibliographystyle{...} + \\bibliography{...}")
    if todo_items:
        out.append("% 以下为内部待确认项：不属于正文，编译后不可见")
        for item in sorted(set(todo_items)):
            out.append("%% TODO-ITEM: %s" % item)

    out.append("")
    out.append(r"\end{document}")
    return "\n".join(out).rstrip("\n") + "\n", errors, warns


# ---------------------------------------------------------------- 回读校验

def expectations(doc: dict, refs_map) -> dict:
    """从 md 侧算出应然结构（回读比对的基准）。键空间 = tex 命令名。"""
    blocks, _, _ = effective_blocks(doc)
    heads: dict = {}
    figs, tabs, labels = set(), set(), set()
    cites = 0
    tables = lists = code = table_caps = 0
    for b in blocks:
        if b["kind"] == "heading":
            cmd = LEVEL_TO_CMD[b["level"]]
            heads[cmd] = heads.get(cmd, 0) + 1
        elif b["kind"] == "caption":
            if b["target"] == "fig":
                figs.add(b["number"])
                labels.add(("fig", b["number"]))
            else:
                tabs.add(b["number"])
                labels.add(("tab", b["number"]))
                tables += 1
                table_caps += 1
        elif b["kind"] == "table":
            tables += 1
            if b.get("number") is not None:
                tabs.add(b["number"])
                labels.add(("tab", b["number"]))
                table_caps += 1
        elif b["kind"] == "list":
            lists += 1
            cites += sum(len(CITE_NUM_RE.findall(it)) for it in b["items"])
        elif b["kind"] == "code":
            code += 1
        elif b["kind"] == "para":
            cites += len(CITE_NUM_RE.findall(b["text"]))
    return {"headings": heads, "figs": figs, "tabs": tabs, "cites": cites,
            "labels": labels, "tables": tables, "lists": lists, "code": code,
            "caps": len(figs) + table_caps}


def read_tex(tex: str) -> dict:
    """从 tex 侧读出实测结构（只认本适配器会生成的形态）。"""
    heads: dict = {}
    for cmd in ("section", "subsection", "subsubsection", "paragraph"):
        n = len(re.findall(r"(?m)^\\%s\{" % cmd, tex))
        if n:
            heads[cmd] = n
    labels = set()
    for n in re.findall(r"\\label\{fig:([0-9]+)\}", tex):
        labels.add(("fig", int(n)))
    for n in re.findall(r"\\label\{tab:([0-9]+)\}", tex):
        labels.add(("tab", int(n)))
    # 只数正文（与 read_md 的 para/list 同口径）：先剥代码块/表格/图环境与标题命令
    prose = TEX_HEADING_ARG_RE.sub("", TEX_BLOCK_RE.sub("", tex))
    cites = len(re.findall(r"\\citep?\{", prose)) + sum(
        1 for _ in re.finditer(CITE_NUM_RE, prose))
    return {
        "headings": heads,
        "labels": labels,
        "cites": cites,
        "tables": len(re.findall(r"(?m)^\\begin\{table\}", tex)),
        "figures": len(re.findall(r"(?m)^\\begin\{figure\}", tex)),
        "tabulars": len(re.findall(r"(?m)^\s*\\begin\{tabular\}", tex)),
        "lists": len(re.findall(r"(?m)^\\begin\{(?:itemize|enumerate)\}", tex)),
        "code": len(re.findall(r"(?m)^\\begin\{verbatim\}", tex)),
        "captions": len(re.findall(r"\\caption\{", tex)),
    }


def verify_tex(doc: dict, tex: str, refs_map) -> list:
    """结构回读：md 应然 vs tex 实测。返回问题列表（空 = 通过）。"""
    exp, got = expectations(doc, refs_map), read_tex(tex)
    problems = []
    for cmd in ("section", "subsection", "subsubsection", "paragraph"):
        want = exp["headings"].get(cmd, 0)
        have = got["headings"].get(cmd, 0)
        if want != have:
            problems.append("\\%s 数不一致：md 应 %d，tex 有 %d" % (cmd, want, have))
    if got["labels"] != exp["labels"]:
        miss = sorted(exp["labels"] - got["labels"])
        extra = sorted(got["labels"] - exp["labels"])
        problems.append("图表标签不一致：缺 %s / 多 %s" % (miss, extra))
    if got["tables"] != exp["tables"]:
        problems.append("表环境数不一致：应 %d（表格块 %d + 孤立表注 %d），tex %d"
                        % (exp["tables"], exp["tables"] - len(exp["tabs"]),
                           len(exp["tabs"]), got["tables"]))
    if got["figures"] != len(exp["figs"]):
        problems.append("图环境数不一致：应 %d，tex %d" % (len(exp["figs"]), got["figures"]))
    if got["lists"] != exp["lists"]:
        problems.append("列表环境数不一致：应 %d，tex %d" % (exp["lists"], got["lists"]))
    if got["code"] != exp["code"]:
        problems.append("verbatim 数不一致：应 %d，tex %d" % (exp["code"], got["code"]))
    if got["captions"] != exp["caps"]:
        problems.append("caption 数不一致：应 %d，tex %d" % (exp["caps"], got["captions"]))
    if got["cites"] != exp["cites"]:
        problems.append("引用标记数不一致：md %d / tex %d" % (exp["cites"], got["cites"]))
    if GENERATED_HEADER not in tex.splitlines()[0]:
        problems.append("tex 首行缺少派生物标头（%s）" % GENERATED_HEADER)
    return problems


# ---------------------------------------------------------------- refs-json

def load_refs_map(path: str) -> tuple:
    """读 22-refs.json，返回 ({序号: 引用键}, errors)。条目须自带 key/id，缺则报错（不编造）。"""
    if not os.path.isfile(path):
        return None, ["refs-json 不存在：%s" % path]
    try:
        with open(path, "r", encoding="utf-8-sig") as fh:
            data = json.load(fh)
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        return None, ["refs-json 读不了（%s：%s）" % (type(exc).__name__, str(exc)[:80])]
    if isinstance(data, dict):
        data = data.get("refs") or data.get("records") or []
    if not isinstance(data, list):
        return None, ["refs-json 顶层须是数组（或含 refs 数组的对象）"]
    mapping, errors = {}, []
    for i, entry in enumerate(data, 1):
        if not isinstance(entry, dict):
            errors.append("refs-json 第 %d 条不是对象" % i)
            continue
        key = entry.get("key") or entry.get("id") or entry.get("label")
        if not key or not isinstance(key, str):
            errors.append("refs-json 第 %d 条无 key/id（不编造引用键，请先补题录键）" % i)
            continue
        mapping[i] = key
    return mapping, errors


# ---------------------------------------------------------------- 自测

def _st_capture(argv) -> int:
    import io
    out = io.StringIO()
    old_o, old_e = sys.stdout, sys.stderr
    sys.stdout = sys.stderr = out
    try:
        return main(argv)
    except SystemExit as exc:
        return exc.code if isinstance(exc.code, int) else EXIT_USAGE
    finally:
        sys.stdout, sys.stderr = old_o, old_e


SAMPLE_MD = """<!-- generated by tools/assemble-draft.py; do not edit -->

# A Demo Draft

## 1. Introduction

We measured 50% of the samples & found x_1 stable [1,2]. See Fig. 1 and Table 1.
Math stays untouched: $E = mc^2$ and **bold** plus *italic* plus `code`.

- first item
- second item

1. step one
2. step two

| Sample | Yield |
|---|---|
| A | 0.92 |
| B | 0.88 |

```python
print("hi")
```

Fig. 1. Strength of batch A.

Table 1. Composition.

## References

见 `20-lit/22-refs.json`（编号制文献表为唯一真源；排版侧走引用键，不手写文献表）。
"""


def selftest() -> int:
    fails = []

    def check(name, got, want):
        if got != want:
            fails.append("%s: got %r want %r" % (name, got, want))
            print("  FAIL %s: got %r want %r" % (name, got, want))
        else:
            print("  OK   %s" % name)

    tmp = tempfile.mkdtemp(prefix="ptk-typeset-")
    old_cwd = os.getcwd()

    def w(path, text):
        with open(path, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
        return path

    try:
        os.chdir(tmp)
        w("draft.md", SAMPLE_MD)
        w("refs.json", json.dumps([{"key": "alpha2020"}, {"key": "beta2021"}]))
        doc = _capture_title(parse_md(SAMPLE_MD))

        # 1) 解析
        check("标题取自首个 H1", doc["title"], "A Demo Draft")
        kinds = [b["kind"] for b in doc["blocks"]]
        check("块类型齐全（标题/段/列表/表/代码/图注）",
              {"heading", "para", "list", "table", "code", "caption"} <= set(kinds), True)
        check("表格列数取表头", len([b for b in doc["blocks"] if b["kind"] == "table"][0]
                                    ["header"]), 2)
        check("图注/表注分流",
              [(b["target"], b["number"]) for b in doc["blocks"]
               if b["kind"] == "caption"], [("fig", 1), ("table", 1)])

        # 2) 转义与行内
        check("百分号转义", tex_escape("50%"), r"50\%")
        check("和号转义", tex_escape("A & B"), r"A \& B")
        check("下划线转义", tex_escape("x_1"), r"x\_1")
        check("反斜杠转义", tex_escape("a\\b"), r"a\textbackslash{}b")
        check("公式原样透传", render_inline("$E = mc^2$"), "$E = mc^2$")
        check("粗体包裹", render_inline("**b**"), r"\textbf{b}")
        check("斜体包裹", render_inline("*i*"), r"\emph{i}")
        check("等宽包裹", render_inline("`c`"), r"\texttt{c}")
        check("标记内也转义", render_inline("**a_b**"), r"\textbf{a\_b}")

        # 2b) 表注与表格块相邻 → 合并成单个表环境（否则同一张表出两个环境）
        merge_md = ("# T\n\n## S\n\nTable 1. Composition.\n\n"
                    "| A | B |\n|---|---|\n| 1 | 2 |\n")
        mdoc = _capture_title(parse_md(merge_md))
        mtex = render_tex(mdoc, None)[0]
        check("表注+表体相邻 → 单个 table 环境", mtex.count(r"\begin{table}"), 1)
        check("合并后 caption 与 label 都在",
              (r"\caption{Composition.}" in mtex and r"\label{tab:1}" in mtex), True)
        check("合并后 tabular 落在表内", r"\begin{tabular}{ll}" in mtex, True)

        # 2c) 内部「待确认项」不进正文
        todo_md = "# T\n\n## S\n\nBody.\n\n## 待确认项（单一清单）\n\n1. a.md:3  补图\n"
        tdoc = _capture_title(parse_md(todo_md))
        ttex = render_tex(tdoc, None)[0]
        check("待确认项不出 section", r"\section{待确认项" in ttex, False)
        check("待确认项转 TODO 注释", "% TODO-ITEM: a.md:3  补图" in ttex, True)
        check("正文章节仍只有一个 section",
              len([ln for ln in ttex.splitlines() if ln.startswith(r"\section{")]), 1)

        # 3) 无 refs-json：引用保留字面
        tex, errs, warns = render_tex(doc, None)
        check("无 refs-json 时无错", errs, [])
        check("首行为派生物标头", tex.splitlines()[0], GENERATED_HEADER)
        check("无 refs-json 保留 [1,2] 字面", "[1,2]" in tex, True)
        check("标题入 \\title", r"\title{A Demo Draft}" in tex, True)
        check("节命令（去掉手写编号）", r"\section{Introduction}" in tex, True)
        check("默认去编号、不留 1. 前缀", r"\section{1. Introduction}" in tex, False)
        check("--keep-heading-numbers 保留手写编号",
              r"\section{1. Introduction}" in render_tex(doc, None, True)[0], True)
        check("表格列格式 l l", r"\begin{tabular}{ll}" in tex, True)
        check("booktabs 三条线", all(x in tex for x in (r"\toprule", r"\midrule", r"\bottomrule")),
              True)
        check("图环境 + label", (r"\begin{figure}" in tex and r"\label{fig:1}" in tex), True)
        check("表注环境 + label", (r"\label{tab:1}" in tex), True)
        check("verbatim 块", (r"\begin{verbatim}" in tex and "print(\"hi\")" in tex), True)
        check("文献表不生成、只出 TODO",
              ("TODO(bibliography)" in tex
               and not any(ln.strip().startswith(r"\bibliography")
                           for ln in tex.splitlines())), True)
        check("作者信息不编造（空 author + TODO）",
              (r"\author{}" in tex and "TODO(author)" in tex), True)
        check("纯英文稿不加 xeCJK", (r"\usepackage{xeCJK}" not in tex), True)
        cjk_doc = _capture_title(parse_md("# 中文标题\n\n## 引言\n\n这是正文。\n"))
        check("含 CJK 时加 xeCJK", r"\usepackage{xeCJK}" in render_tex(cjk_doc, None)[0], True)
        check("无时间戳（无年份数字混入标头）", "20" not in tex.splitlines()[4], True)

        # 4) 有 refs-json：转 \citep
        tex2, errs2, _ = render_tex(doc, {1: "alpha2020", 2: "beta2021"})
        check("refs-json 转换无错", errs2, [])
        check("转为 \\citep", r"\citep{alpha2020,beta2021}" in tex2, True)
        check("有引用时加载 natbib", r"\usepackage[round]{natbib}" in tex2, True)
        check("确定性：同输入同字节", render_tex(doc, None)[0].encode(),
              tex.encode())

        # 5) refs-json 缺键 → 报错（不编造）
        _, errs3, _ = render_tex(doc, {1: "alpha2020"})
        check("缺第 2 条键即报错", bool(errs3) and "第 2 条" in errs3[0], True)

        # 6) 回读校验
        check("好 tex 回读通过", verify_tex(doc, tex, None), [])
        broken = tex.replace(r"\caption{Strength of batch A.}", "")
        probs = verify_tex(doc, broken, None)
        check("删掉 caption 即判红", bool(probs), True)
        broken2 = tex.replace(r"\section{Introduction}", "")
        check("删掉节即判红", bool(verify_tex(doc, broken2, None)), True)
        broken3 = tex.replace(GENERATED_HEADER, "% edited by hand")
        check("去掉派生物标头即判红", bool(verify_tex(doc, broken3, None)), True)
        check("refs-json 侧回读也通过", verify_tex(doc, tex2, {1: "a", 2: "b"}), [])

        # 批 B1 回归：--verify 的引用计数只认正文（与 read_md 的 para/list 同口径）。
        # 修复前对全文正数：代码块里的 arr[1]、表注里的 [2] 都被算成引用（计 3 而非 1），
        # 装配稿只要出现这些形态就必报「引用标记数不一致」——正常输入假红，卡在 P6b。
        tex_code = (GENERATED_HEADER + "\n"
                    "\\section{Intro}\n"
                    "Text cite \\citep{a}.\n\n"
                    "\\begin{verbatim}\narr[1] = 0\n\\end{verbatim}\n\n"
                    "\\begin{table}\n\\caption{Cap [2]}\n\\end{table}\n")
        check("代码块/表注里的 [n] 不计引用", read_tex(tex_code)["cites"], 1)

        # 7) CLI：生成 / --check / --verify
        check("生成 rc=0", _st_capture(["--in", "draft.md", "--out", "main.tex"]), EXIT_OK)
        check("--check 一致 rc=0",
              _st_capture(["--in", "draft.md", "--out", "main.tex", "--check"]), EXIT_OK)
        w("main.tex", tex.replace("Introduction", "Intro"))
        check("--check 不一致 rc=1",
              _st_capture(["--in", "draft.md", "--out", "main.tex", "--check"]), EXIT_FAIL)
        w("main.tex", tex)
        check("--verify 盘上一致 rc=0",
              _st_capture(["--in", "draft.md", "--out", "main.tex", "--verify"]), EXIT_OK)
        w("main.tex", tex.replace(r"\caption{Strength of batch A.}", ""))
        check("--verify 盘上被裁剪 rc=1",
              _st_capture(["--in", "draft.md", "--out", "main.tex", "--verify"]), EXIT_FAIL)

        # 8) 用法面
        check("缺 --out → rc=2", _st_capture(["--in", "draft.md"]), EXIT_USAGE)
        check("缺 --in → rc=2", _st_capture(["--out", "x.tex"]), EXIT_USAGE)
        check("--in 不存在 → rc=2",
              _st_capture(["--in", "nope.md", "--out", "x.tex"]), EXIT_USAGE)
        os.mkdir("outdir")
        check("--out 指目录 → rc=2",
              _st_capture(["--in", "draft.md", "--out", "outdir"]), EXIT_USAGE)
        check("refs-json 不存在 → rc=2",
              _st_capture(["--in", "draft.md", "--out", "x.tex",
                           "--refs-json", "nope.json"]), EXIT_USAGE)
        w("badrefs.json", json.dumps([{"doi": "10.1/x"}]))
        check("refs-json 条目缺 key → rc=1",
              _st_capture(["--in", "draft.md", "--out", "x.tex",
                           "--refs-json", "badrefs.json"]), EXIT_FAIL)
        w("bad.json", "{not json")
        check("refs-json 非 JSON → rc=1",
              _st_capture(["--in", "draft.md", "--out", "x.tex",
                           "--refs-json", "bad.json"]), EXIT_FAIL)

        # 9) 无标题稿：不代拟，记告警
        w("notitle.md", "## Only Section\n\nBody text.\n")
        d2 = _capture_title(parse_md(open("notitle.md", encoding="utf-8").read()))
        check("无 H1 不代拟标题", d2["title"], None)
        check("无 H1 记告警", bool(d2["warns"]), True)
        tex3, _, _ = render_tex(d2, None)
        check("无标题时 \\title{Untitled}", r"\title{Untitled}" in tex3, True)
    finally:
        os.chdir(old_cwd)
        import shutil
        shutil.rmtree(tmp, ignore_errors=True)
        check("临时目录用毕即删", os.path.isdir(tmp), False)
    if fails:
        print("TYPESET-LATEX SELFTEST FAIL（%d 项）" % len(fails))
        for f in fails:
            print("  - " + f)
        return EXIT_FAIL
    print("TYPESET-LATEX SELFTEST PASS")
    return EXIT_OK


# ---------------------------------------------------------------- CLI

def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        prog="typeset-latex.py",
        description="排版后端：md 单一真源 → LaTeX 派生物（带派生物标头与回读校验）")
    ap.add_argument("--in", dest="src", help="合稿 md（30-manuscript/full-manuscript.md）")
    ap.add_argument("--out", dest="dst", help="tex 输出路径（写入仅限此文件）")
    ap.add_argument("--refs-json", help="22-refs.json：提供引用键时把 [n] 转成 \\citep{key}")
    ap.add_argument("--keep-heading-numbers", action="store_true",
                    help="标题保留 md 里的手写编号（默认去掉，交给 LaTeX 自动编号）")
    ap.add_argument("--check", action="store_true",
                    help="只校验不改写：盘上 tex 与将生成的内容不一致即 rc=1")
    ap.add_argument("--verify", action="store_true",
                    help="结构回读：盘上 tex 与 md 应然结构不一致即 rc=1")
    ap.add_argument("--selftest", action="store_true", help="离线自测：合成样本 + 临时目录")
    args = ap.parse_args(argv)

    if args.selftest:
        return selftest()
    if not args.src:
        print("用法错误：给出 --in（或用 --selftest）", file=sys.stderr)
        return EXIT_USAGE
    if not args.dst:
        print("用法错误：给出 --out", file=sys.stderr)
        return EXIT_USAGE
    if os.path.isdir(args.dst):
        print(f"用法错误：--out 指向目录而非文件：{args.dst}", file=sys.stderr)
        return EXIT_USAGE
    if not os.path.isfile(args.src):
        print(f"用法错误：--in 不存在：{args.src}", file=sys.stderr)
        return EXIT_USAGE

    refs_map = None
    if args.refs_json:
        if not os.path.isfile(args.refs_json):
            print(f"用法错误：--refs-json 不存在：{args.refs_json}", file=sys.stderr)
            return EXIT_USAGE
        refs_map, errs = load_refs_map(args.refs_json)
        if errs:
            for e in errs:
                print(f"错误：{e}", file=sys.stderr)
            return EXIT_FAIL

    try:
        with open(args.src, "r", encoding="utf-8-sig") as fh:
            md_text = fh.read()
    except (OSError, UnicodeDecodeError) as exc:
        print(f"错误：读不了 {args.src}（{type(exc).__name__}：{str(exc)[:80]}）",
              file=sys.stderr)
        return EXIT_FAIL

    doc = _capture_title(parse_md(md_text))
    tex, errors, warns = render_tex(doc, refs_map, args.keep_heading_numbers)
    for wmsg in warns:
        print(f"警告：{wmsg}", file=sys.stderr)
    if errors:
        for e in errors:
            print(f"错误：{e}", file=sys.stderr)
        return EXIT_FAIL

    if args.check or args.verify:
        if not os.path.isfile(args.dst):
            print(f"不一致：{args.dst} 不存在（先不带 --check 生成一次）")
            return EXIT_FAIL
        with open(args.dst, "r", encoding="utf-8-sig") as fh:
            cur = fh.read()
        if args.check and cur != tex:
            a, b = cur.splitlines(), tex.splitlines()
            for i in range(max(len(a), len(b))):
                x = a[i] if i < len(a) else "<缺行>"
                y = b[i] if i < len(b) else "<缺行>"
                if x != y:
                    print("不一致：第 %d 行\n  盘上：%s\n  将生成：%s"
                          % (i + 1, x[:100], y[:100]))
                    break
            return EXIT_FAIL
        problems = verify_tex(doc, cur, refs_map)
        if problems:
            for p in problems:
                print(f"[回读失败] {p}")
            return EXIT_FAIL
        print("通过：%s 与 md 结构一致（%d 字节 / %d 行）"
              % (args.dst, len(cur.encode("utf-8")), len(cur.splitlines())))
        return EXIT_OK

    parent = os.path.dirname(os.path.abspath(args.dst))
    try:
        if parent:
            os.makedirs(parent, exist_ok=True)
        with open(args.dst, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(tex)
    except (OSError, TypeError, ValueError) as exc:
        print(f"用法错误：--out 写不了 {args.dst}（{type(exc).__name__}：{str(exc)[:60]}）",
              file=sys.stderr)
        return EXIT_USAGE
    print("已写出 %s（%d 字节 / %d 行）；派生物，勿手改。" 
          % (args.dst, len(tex.encode("utf-8")), len(tex.splitlines())))
    return EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
