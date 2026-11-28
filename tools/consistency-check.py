#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tools/consistency-check.py — 合稿一致性机检（三类硬判据 + 一类用法面），只读

契约面：`references/50-draft-to-typeset.md` §2。移植自 V1 `45-consistency-check.py`
的引用/编号/术语三类判据；V1 的字数预算与统计报告软约束不属 M3 范围。

用法：
    python tools/consistency-check.py 30-manuscript/full-manuscript.md
    python tools/consistency-check.py 30-manuscript/ --refs 20-lit/22-refs.md
    python tools/consistency-check.py 30-manuscript/ --citation-style author-year \\
        --refs 20-lit/22-refs.md
    python tools/consistency-check.py --selftest

输入口径：位置参数给 md 文件或目录（目录递归收 *.md，跳过点目录）。报告里的路径一律
相对化（目录输入→相对该目录；相对单文件→原样；绝对单文件→只回显文件名），绝不回显
本机绝对路径。`--refs FILE` 声明编号制文献表所在**单个文件**：

  ① 该文件不参与引用抽取（条目里他人题名中的 [12] 不是本文的引用）；
  ② 其余文件里的行首 `[n]` 改按**引用**处理——条目源唯一化后，不允许第二处声明编号。

三类判据（每条都写清「什么算命中」与「为什么不静默」）：

  1 引用 ↔ 文献表（`ref-missing` / `ref-uncited`）：正文 `[n]`/`[n,m]`/`[n-m]` 展开为
    引用号集合；行首 `[n]` 为条目行（剥掉标记后其余内容仍参与引用抽取）。两个方向都报。
    **一个条目都找不到时返 rc=2**——文献表换格式（`- [1]`、`\\bibitem`）时静默 rc=0
    等于宣布检查①绿了。条目号重复、区间反序、区间宽于 500 计入 rc=2（疑似笔误，不猜作者要哪个）。
    **形似引用而正则不吃的标记也计入 rc=2**（`[ 2 ]`、`[1,]`、`[1-]`、`［２］`、`[1、2]`）：
    放过它们就是「那条引用根本没参与检查①」而报告照样打绿。判据是「逗号分出的每段都像
    编号或区间」，故 md 链接、脚注、数学区间（`[-1, 2]`、`[0.5, 1.0]`）不算引用笔误。
  `--citation-style author-year`：引用形为 `(Surname, 2020)` / `(Surname et al., 2020)` /
    `（张三，2020）`；条目取自 `--refs` 文件的非空非标题行（含 19xx/20xx 年者）。两个方向都报
    （`cite-missing` / `ref-uncited`）。作者年制下仍出现编号制 `[n]` 标记 → rc=2（引用制是参数，
    不是另制；混用即未转换）。**不给 `--refs` 时 rc=2**：作者年制没有条目源，检查①无从进行。
  2 图表编号 ↔ 正文提及（`fig-uncited` / `fig-dangling`）：图注/表注 = 行首
    `Fig. 1.` / `Table 2:` / `图 1 —`（数字后紧跟分隔符）；正文提及 = 全文任何
    `Fig./Figure/Figs/Table/Tab/图/表 + 数字`。图注自身不算对自己的提及。两个方向都报。
    边界：`表 1 不同温度……`（数字后是空格）只算**提及**不算图注——反向处理会把真图注判成
    漏检，方向危险；该形态若确是图注，会以「悬空提及」上屏，作者补分隔符即消。
    编号按 1–999 建模；四位以上（`Fig. 1000`、`表 2020`）两侧正则都收不到，静默 rc=0 等于
    宣布检查②绿了 → 计入 rc=2 并给三条出路（换制式 / 改笔误 / 指年份就写「2020 年」）。
    编号连续性（缺 Fig. 2）属 PDF 回读面，不在本脚本。
  3 术语归一（`terms-unnormalized`）：只判**同一术语两种写法共存**，不判哪种对——所以不需要
    外置词表，也不会因词表缺项而静默。两类结构式：① 百分号前空格（`wt%` 与 `wt %` 共存）；
    ② 下标写法（`CO2` 与 `CO_2`/`CO_{2}` 共存）。共存要求闭合形真的出现过，故 `in 2020`
    这类正常散文不会单独触发。下标面**不含空格形**（`CO 2` 不进候选）：收了它，「词 + 数字」
    的普通散文对（`reached 45`、`Figure 1`）全变候选，候选数就失去意义；`Fig. 1` 另由②判。
    扫描面排除围栏、表格行与文献表条目行（条目里是他人题名，改它属篡改引文）。

退出码：0 = 三类无不一致；1 = 有不一致；2 = 用法或输入坏（路径不存在 / 读不了 / 解码失败 /
      条目源为空 / 无输入 / 引用制混用）。**FAIL 优先于 usage-error**：同一次运行里既有不一致
      又有坏输入时返 1，不一致不得被路径错误糊成 0。
只读承诺：无 `--out`，输出只到 stdout / stderr，输入文件字节零改动（自测有断言）。
自测口径：`--selftest` 全离线、进程内直调 `main()`（不起子进程）；样本写在临时目录、用毕即删；
      三类判据各配「正反一对」，另覆盖条目源唯一化、未闭合围栏、非 UTF-8、rc=2 面。
"""
from __future__ import annotations

import argparse
import difflib
import io
import os
import re
import sys
import tempfile

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.dont_write_bytecode = True                            # .pyc 内嵌本机绝对路径，属发布物污染

EXIT_OK, EXIT_FAIL, EXIT_USAGE = 0, 1, 2
FENCE_MARKS = ("```", "~~~")
SCANNED_KINDS = ("heading", "table", "text")
MAX_RANGE_SPAN = 500
REGEX_LINE_BUDGET = 32 * 1024                             # 单行超预算截断，只用标准库 re
DUP_NEAR_THRESHOLD = 0.90
CITATION_STYLES = ("numeric", "author-year")

HEADING_RE = re.compile(r"^(#{1,6})[ \t]+(.*)$")
ENTRY_RE = re.compile(r"^[ \t]*\[(\d+)\]")
CITE_RE = re.compile(r"\[([0-9]+(?:[ \t]*[,，\-–][ \t]*[0-9]+)*)\]")
RANGE_SEP_RE = re.compile(r"[-–]")
FIG_TOKENS = r"Figures|Figure|Figs|Fig|Tables|Table|Tab|图|表"
KIND_OF_TOKEN = {"Figures": "fig", "Figure": "fig", "Figs": "fig", "Fig": "fig", "图": "fig",
                 "Tables": "table", "Table": "table", "Tab": "table", "表": "table"}
MENTION_RE = re.compile(r"(?<![A-Za-z])(" + FIG_TOKENS + r")[ \t]*\.?[ \t]*([0-9]{1,3})(?![0-9])")
CAPTION_RE = re.compile(r"^[ \t]*(?:\*\*|__)?[ \t]*(" + FIG_TOKENS + r")[ \t]*\.?[ \t]*"
                        r"([0-9]{1,3})[ \t]*[.:：)—]")
OVERLONG_RE = re.compile(r"(?<![A-Za-z])(" + FIG_TOKENS + r")[ \t]*\.?[ \t]*([0-9]{4,})")
PCT_RE = re.compile(r"(?<![A-Za-z0-9])([A-Za-z][A-Za-z0-9]{1,})[ \t]?%")
SUB_RE = re.compile(r"(?<![A-Za-z0-9])([A-Za-z]{1,})_?\{?([0-9]{1,3})\}?(?![0-9A-Za-z])")
LOOKALIKE_RE = re.compile(r"[\[［]([^\[\]［］\n]{0,24})[\]］]")
DIGIT_ANY_RE = re.compile(r"[0-9０-９]")
NUM_PIECE_RE = re.compile(r"[0-9０-９]+(?:[ \t]*[-–][ \t]*[0-9０-９]+)?")
OPEN_NUM_RE = re.compile(r"[0-9０-９]+[ \t]*[-–]")
# 作者年制：条目行须含 19xx/20xx；正文引用须是括号内含年份的形态。
YEAR_RE = re.compile(r"(?<![0-9])(19|20)[0-9]{2}(?![0-9])")
AY_PAREN_RE = re.compile(r"[\(（]([^\(\)（）]{1,120})[\)）]")
AY_ITEM_SPLIT_RE = re.compile(r"[;；]")
AY_NAME_RE = re.compile(r"^[ \t]*(.+?)[ \t]*(?:,|，|、)?[ \t]*[\(（]?[ \t]*((?:19|20)[0-9]{2})")
AY_NOISE_RE = re.compile(r"\b(?:et[ \t]+al|等|and|&)\b\.?", re.IGNORECASE)


def _budget_line(s):
    """单行超预算即截断（短行原样返回）。行号不受影响（只截内容不断行）。"""
    return s if len(s) <= REGEX_LINE_BUDGET else s[:REGEX_LINE_BUDGET]


# ---------------------------------------------------------------- 分段与输入

def _line_kinds(lines):
    """逐行定性，返回 (kinds, 未闭合围栏的起始行号|None)。

    两条硬约束：① 标记行缩进 <=3（缩进 4 格的 ``` 是代码内容）② 闭合符须与开启符同种。
    少一条都会让状态整体错位一格，把真散文判成围栏内，且标记行总数仍是偶数、连「未闭合」
    都报不出来。
    """
    kinds, open_mark, open_line = [], None, None
    for i, ln in enumerate(lines, 1):
        s = ln.strip()
        mark = None
        if len(ln) - len(ln.lstrip()) <= 3 and s.startswith(FENCE_MARKS):
            mark = s[0]
        if open_mark is not None:
            if mark == open_mark:
                kinds.append("fence")
                open_mark = open_line = None
            else:
                kinds.append("infence")
        elif mark is not None:
            kinds.append("fence")
            open_mark, open_line = mark, i
        elif not s:
            kinds.append("blank")
        elif s.startswith("#"):
            kinds.append("heading")
        elif s.startswith("|"):
            kinds.append("table")
        else:
            kinds.append("text")
    return kinds, open_line


def _iter_md(root):
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if not d.startswith("."))
        for name in sorted(filenames):
            if name.lower().endswith(".md"):
                yield os.path.join(dirpath, name)


def collect_inputs(paths):
    """返回 (files, errors)。files = [(display, abspath)] 按 display 升序。"""
    files, errors, seen = [], [], set()
    for arg in paths:
        clean = arg.rstrip("/\\") or arg
        if not os.path.exists(clean):
            errors.append("输入路径不存在：%s" % arg)
            continue
        if os.path.isdir(clean):
            found = list(_iter_md(clean))
            if not found:
                errors.append("目录内没有 *.md：%s" % arg)
            for path in found:
                key = os.path.realpath(path)
                if key in seen:
                    continue
                seen.add(key)
                files.append((os.path.relpath(path, clean).replace(os.sep, "/"), path))
        else:
            key = os.path.realpath(clean)
            if key in seen:
                continue
            seen.add(key)
            files.append((os.path.basename(clean) if os.path.isabs(clean)
                          else clean.replace(os.sep, "/"), os.path.abspath(clean)))
    files.sort(key=lambda p: p[0])
    return files, errors


def load_docs(files):
    """返回 (docs, errors)。docs = [(display, lines, kinds)]。"""
    docs, errors = [], []
    for display, path in files:
        try:
            with open(path, "r", encoding="utf-8-sig") as fh:
                text = fh.read()
        except (OSError, UnicodeDecodeError) as exc:
            # 解码失败计入 rc=2 面，绝不「跳过这一篇」——跳过等于替作者判成干净。
            errors.append("读不了 %s（%s：%s）" % (display, type(exc).__name__, str(exc)[:80]))
            continue
        if "\ufffd" in text or "\x00" in text:
            errors.append("读不了 %s（文本含 U+FFFD 替换字符或 NUL：疑似非 UTF-8/二进制混入）"
                          % display)
            continue
        lines = [_budget_line(ln) for ln in text.splitlines()]
        kinds, fence = _line_kinds(lines)
        if fence is not None:
            errors.append("未闭合围栏：%s 第 %d 行的围栏标记直到文末都没配对，"
                          "其后至文末未参与一致性检查" % (display, fence))
        docs.append((display, lines, kinds))
    return docs, errors


# ---------------------------------------------------------------- 判据 1：引用 ↔ 文献表

def expand_cite(inner, display, lineno, errors):
    """把 `[3]` / `[3,4]` / `[2-5]` 展开成引用号；坏区间计入 errors。"""
    nums = []
    for part in re.split(r"[,，]", inner):
        part = part.strip()
        if not part:
            continue
        if RANGE_SEP_RE.search(part):
            ends = [e.strip() for e in RANGE_SEP_RE.split(part)]
            if len(ends) != 2 or not all(e.isdigit() for e in ends):
                errors.append("引用区间无法解析：%s:%d 的 [%s]" % (display, lineno, inner))
                continue
            lo, hi = int(ends[0]), int(ends[1])
            if hi < lo:
                errors.append("引用区间反序：%s:%d 的 [%s]（不猜作者要哪个）"
                              % (display, lineno, inner))
                continue
            if hi - lo > MAX_RANGE_SPAN:
                errors.append("引用区间过宽：%s:%d 的 [%s]，跨度 > %d 视为笔误"
                              % (display, lineno, inner, MAX_RANGE_SPAN))
                continue
            nums.extend(range(lo, hi + 1))
        elif part.isdigit():
            nums.append(int(part))
        else:
            # 解析面在正则之外：一旦正则放宽，缺了它就变成「不认识的标记静默不算引用」。
            errors.append("引用标记无法解析：%s:%d 的 [%s]" % (display, lineno, inner))
    return nums


def _looks_like_num_list(inner):
    """括号内容是否「像编号列表」：含数字，且逗号分出的每段都是编号/区间（或悬空逗号、缺右端区间）。

    判不成编号列表的（含字母、小数点、负号）不报：那是 md 链接、脚注或数学区间
    （`[-1, 2]`、`[0.5, 1.0]`），判成引用笔误是假阳性。
    """
    if not DIGIT_ANY_RE.search(inner):
        return False
    for piece in re.split(r"[,，、]", inner):
        p = piece.strip()
        if not p or OPEN_NUM_RE.fullmatch(p):
            return True
        if NUM_PIECE_RE.fullmatch(p):
            continue
        return False
    return True


def cite_lookalikes(txt, display, lineno, errors):
    """CITE_RE 没吃掉、但形态像引用的括号标记一律上屏（不静默免扫）。"""
    valid = set(txt[m.start():m.end()] for m in CITE_RE.finditer(txt))
    for m in LOOKALIKE_RE.finditer(txt):
        token = txt[m.start():m.end()]
        if token in valid or not _looks_like_num_list(m.group(1)):
            continue
        errors.append("引用标记不合口径：%s:%d 的 %s（只认半角 [n] / [n,m] / [n-m]；"
                      "全角括号、括号内空格、悬空逗号、缺右端的区间都不参与检查①）"
                      % (display, lineno, token))


def check_refs_numeric(docs, refs_display):
    entries, entry_loc, cites, errors = [], {}, [], []
    for display, lines, kinds in docs:
        ref_only = refs_display is not None and display == refs_display
        for idx, (txt, k) in enumerate(zip(lines, kinds), 1):
            if k not in SCANNED_KINDS:
                continue
            m = None if (refs_display is not None and not ref_only) else ENTRY_RE.match(txt)
            if m:
                num = int(m.group(1))
                if num in entry_loc:
                    errors.append("文献表条目号重复：[%d]，%s:%d 与 %s:%d"
                                  % (num, entry_loc[num][0], entry_loc[num][1], display, idx))
                else:
                    entries.append(num)
                    entry_loc[num] = (display, idx)
                if ref_only:
                    continue
                txt = txt[m.end():]
            elif ref_only:
                continue
            for c in CITE_RE.finditer(txt):
                for n in expand_cite(c.group(1), display, idx, errors):
                    cites.append((n, display, idx))
            cite_lookalikes(txt, display, idx, errors)
    stats = {"entries": len(entries), "cites": len(cites), "missing": 0, "uncited": 0}
    if not entries:
        errors.append("未找到编号制文献表条目（行首 [n]）：检查①无法进行。"
                      "文献表独立成文件时用 --refs 指明；换制式不在本脚本口径内")
        return [], stats, errors
    cited = set(n for n, _d, _i in cites)
    hits = []
    for n, display, idx in cites:
        if n not in entry_loc:
            hits.append((display, idx, "ref-missing", "正文引用 [%d]，文献表无该条目号" % n))
    for n in sorted(set(entries) - cited):
        display, idx = entry_loc[n]
        hits.append((display, idx, "ref-uncited", "条目 [%d] 正文从未引用" % n))
    stats["missing"] = sum(1 for h in hits if h[2] == "ref-missing")
    stats["uncited"] = sum(1 for h in hits if h[2] == "ref-uncited")
    return hits, stats, errors


# ---------------------------------------------------------------- 判据 1'：作者年制

def _ay_entries(docs, refs_display):
    """作者年制条目：refs 文件里含年份的非空非标题非表格行。"""
    out = []
    for display, lines, kinds in docs:
        if display != refs_display:
            continue
        for idx, (txt, k) in enumerate(zip(lines, kinds), 1):
            if k not in ("text", "blank"):
                continue
            body = txt.strip()
            if not body or body.startswith("<!--"):
                continue
            if not YEAR_RE.search(body):
                continue
            out.append((display, idx, body))
    return out


def _ay_anchor(name):
    """引用里的著者片段归一：去 et al./等、去标点、小写。"""
    s = AY_NOISE_RE.sub(" ", name)
    s = re.sub(r"[^\w\u4e00-\u9fff ]+", " ", s)
    s = re.sub(r"[ \t]+", " ", s).strip().lower()
    return s.split(" ")[0] if s else ""


def check_refs_author_year(docs, refs_display):
    """作者年制：正文 `(Surname, 2020)` ↔ 条目行含该著者与年份。两个方向都报。"""
    stats = {"entries": 0, "cites": 0, "missing": 0, "uncited": 0}
    errors: list = []
    if refs_display is None:
        errors.append("--citation-style author-year 必须配 --refs（条目源）：没有条目源，"
                      "检查①无从进行")
        return [], stats, errors
    entries = _ay_entries(docs, refs_display)
    stats["entries"] = len(entries)
    if not entries:
        errors.append("未在 --refs 指定文件里找到含年份的条目行：检查①无法进行")
        return [], stats, errors
    lower_entries = [(d, i, body.lower()) for d, i, body in entries]
    cites, hits = [], []
    for display, lines, kinds in docs:
        if display == refs_display:
            continue
        for idx, (txt, k) in enumerate(zip(lines, kinds), 1):
            if k not in SCANNED_KINDS:
                continue
            if CITE_RE.search(txt) and any(_looks_like_num_list(m.group(1))
                                           for m in CITE_RE.finditer(txt)):
                errors.append("引用制混用：%s:%d 出现编号制标记 %s，但 --citation-style=author-year"
                              "（引用制是参数，先统一制式再机检）"
                              % (display, idx, CITE_RE.search(txt).group(0)))
            for m in AY_PAREN_RE.finditer(txt):
                inner = m.group(1)
                if not YEAR_RE.search(inner):
                    continue
                for item in AY_ITEM_SPLIT_RE.split(inner):
                    item = item.strip()
                    ym = YEAR_RE.search(item)
                    if not ym:
                        continue
                    name = item[:ym.start()].strip(" ,，、(")
                    anchor = _ay_anchor(name)
                    if not anchor:
                        continue
                    year = ym.group(0)
                    cites.append((anchor, year, display, idx))
    stats["cites"] = len(cites)
    for anchor, year, display, idx in cites:
        if not any(anchor in body and year in body for _d, _i, body in lower_entries):
            hits.append((display, idx, "cite-missing",
                         "正文引用 (%s, %s)，文献表无该著者+年份的条目" % (anchor, year)))
    cited_pairs = set((a, y) for a, y, _d, _i in cites)
    for display, idx, body in entries:
        low = body.lower()
        if not any(low.find(a) >= 0 and y in low for a, y in cited_pairs):
            hits.append((display, idx, "ref-uncited",
                         "条目正文从未引用（%s）" % body[:60]))
    stats["missing"] = sum(1 for h in hits if h[2] == "cite-missing")
    stats["uncited"] = sum(1 for h in hits if h[2] == "ref-uncited")
    return hits, stats, errors


# ---------------------------------------------------------------- 判据 1''：条目重复（软）

def _norm_entry_text(body):
    """条目归一：小写 + 去非字母数字。连字符/空格/标点差异不掩盖重复。"""
    return re.sub(r"\W+", "", str(body or "").lower(), flags=re.UNICODE)


def check_ref_entry_dups(docs, refs_display):
    """文献表条目内容去重提示（report-only：只进 notes，不改退出码）。"""
    entries = []
    for display, lines, kinds in docs:
        ref_only = refs_display is not None and display == refs_display
        if refs_display is not None and not ref_only:
            continue
        for idx, (txt, k) in enumerate(zip(lines, kinds), 1):
            if k not in SCANNED_KINDS:
                continue
            m = ENTRY_RE.match(txt)
            if not m:
                continue
            body = txt[m.end():].strip()
            if body:
                entries.append((display, idx, body))
    notes = []
    for j in range(1, len(entries)):
        norm_j = _norm_entry_text(entries[j][2])
        if not norm_j:
            continue
        plain_j = " ".join(str(entries[j][2]).lower().split())
        exact = near = None
        for i in range(j):
            if _norm_entry_text(entries[i][2]) == norm_j:
                exact = i
                break
        if exact is None:
            for i in range(j):
                plain_i = " ".join(str(entries[i][2]).lower().split())
                if difflib.SequenceMatcher(None, plain_i, plain_j).ratio() \
                        >= DUP_NEAR_THRESHOLD:
                    near = i
                    break
        if exact is not None:
            notes.append((entries[j][0], entries[j][1], "ref-dup",
                          "条目内容与 %s:%d 重复（归一后逐字相同，请核对是否同一文献被录两次）"
                          % (entries[exact][0], entries[exact][1])))
        elif near is not None:
            notes.append((entries[j][0], entries[j][1], "ref-dup",
                          "条目内容与 %s:%d 近似重复（相似度 ≥%.2f，请核对）"
                          % (entries[near][0], entries[near][1], DUP_NEAR_THRESHOLD)))
    return notes


# ---------------------------------------------------------------- 判据 2：图表编号 ↔ 正文提及

def _cn(kind):
    return "图" if kind == "fig" else "表"


def check_figures(docs):
    hits, errors = [], []
    declared, mentioned = {}, {}
    for display, lines, kinds in docs:
        for idx, (txt, k) in enumerate(zip(lines, kinds), 1):
            if k not in SCANNED_KINDS:
                continue
            body = txt
            cap = CAPTION_RE.match(txt)
            if cap:
                key = (KIND_OF_TOKEN[cap.group(1)], int(cap.group(2)))
                if key in declared:
                    prev = declared[key]
                    if prev != (display, idx):
                        errors.append("图注编号重复：%s %d，%s:%d 与 %s:%d"
                                      % (_cn(key[0]), key[1], prev[0], prev[1], display, idx))
                else:
                    declared[key] = (display, idx)
                body = txt[cap.end():]
            for m in MENTION_RE.finditer(body):
                mentioned.setdefault((KIND_OF_TOKEN[m.group(1)], int(m.group(2))),
                                     (display, idx))
            # 编号位数之外：CAPTION/MENTION_RE 的 [0-9]{1,3} 会让四位以上整体失明，
            # 静默 rc=0 就是「检查②绿了」的假信号，故宁可判成输入不合口径。
            for m in OVERLONG_RE.finditer(txt):
                errors.append("图/表编号超出 1–999 口径：%s:%d 的 %s（本脚本按 1–3 位建模；"
                              "若确是超大编号请换制式，若是笔误请改正，若指年份请写成「2020 年」）"
                              % (display, idx, m.group(0).strip()))
    for key in sorted(set(declared) - set(mentioned)):
        display, idx = declared[key]
        hits.append((display, idx, "fig-uncited",
                     "%s %d 有注但正文从未提及（声明于 %s:%d）"
                     % (_cn(key[0]), key[1], display, idx)))
    for key in sorted(set(mentioned) - set(declared)):
        display, idx = mentioned[key]
        hits.append((display, idx, "fig-dangling",
                     "%s %d 在正文被提及，但没有该编号的图注/表注（提及于 %s:%d；"
                     "图注须以分隔符收尾，如 Fig. %d.）"
                     % (_cn(key[0]), key[1], display, idx, key[1])))
    st = {"caps": len(declared), "mentions": len(mentioned),
          "uncited": sum(1 for h in hits if h[2] == "fig-uncited"),
          "dangling": sum(1 for h in hits if h[2] == "fig-dangling")}
    return hits, st, errors


# ---------------------------------------------------------------- 判据 3：术语归一

def check_terms(docs):
    groups = {}
    for display, lines, kinds in docs:
        for idx, (txt, k) in enumerate(zip(lines, kinds), 1):
            if k not in SCANNED_KINDS or ENTRY_RE.match(txt):
                continue
            for rx, cls in ((PCT_RE, "pct"), (SUB_RE, "sub")):
                for m in rx.finditer(txt):
                    if cls == "pct":
                        key, surface = ("pct", m.group(1).lower()), m.group(0)
                    else:
                        key = ("sub", m.group(1).lower() + m.group(2))
                        surface = m.group(0)
                    slot = groups.setdefault(key, {})
                    if surface not in slot:
                        slot[surface] = [0, display, idx]
                    slot[surface][0] += 1
    hits = []
    for key in sorted(groups):
        slot = groups[key]
        if len(slot) < 2:
            continue
        forms = sorted(slot, key=lambda s: (slot[s][1], slot[s][2]))
        shown = " 与 ".join("%r（%d 次，首现 %s:%d）" % (f, slot[f][0], slot[f][1], slot[f][2])
                            for f in forms)
        hits.append((slot[forms[0]][1], slot[forms[0]][2], "terms-unnormalized",
                     "术语未归一：%s" % shown))
    return hits, {"candidates": len(groups), "mixed": len(hits)}, []


# ---------------------------------------------------------------- 装配

def run_all(paths, refs_arg, style):
    """返回 (hits, notes, errors, summary)。errors 非空即 rc=2 面。"""
    hits, notes, errors = [], [], []
    summary = {}
    files, errs = collect_inputs(paths)
    errors += errs
    if not paths:
        errors.append("没有输入：给出 md 文件或目录（或用 --selftest）")
        return hits, notes, errors, summary
    if refs_arg:
        if os.path.isdir(refs_arg):
            errors.append("--refs 须是单个文件（给了目录：%s）" % refs_arg)
            return hits, notes, errors, summary
        if not os.path.exists(refs_arg):
            errors.append("--refs 路径不存在：%s" % refs_arg)
            return hits, notes, errors, summary
    refs_display = None
    if refs_arg:
        cand = os.path.abspath(refs_arg)
        for display, path in files:
            if os.path.realpath(path) == os.path.realpath(cand):
                refs_display = display
                break
        if refs_display is None:
            # --refs 指向输入集之外的独立文献表文件：单独加载，display 用文件名。
            refs_display = os.path.basename(cand)
            docs_extra, errs2 = load_docs([(refs_display, cand)])
            errors += errs2
        else:
            docs_extra = []
    else:
        docs_extra = []
    docs, errs3 = load_docs(files)
    errors += errs3
    docs += docs_extra
    if not docs:
        errors.append("没有可检的输入（全部读失败或无 *.md）")
        return hits, notes, errors, summary

    if style == "numeric":
        h, st, e = check_refs_numeric(docs, refs_display)
        summary["refs"] = st
    else:
        h, st, e = check_refs_author_year(docs, refs_display)
        summary["refs"] = st
    hits += h
    errors += e
    notes += check_ref_entry_dups(docs, refs_display)

    h, st, e = check_figures(docs)
    hits += h
    errors += e
    summary["figures"] = st

    h, st, e = check_terms(docs)
    hits += h
    errors += e
    summary["terms"] = st
    return hits, notes, errors, summary


def emit(hits, notes, errors, summary, style):
    for display, idx, code, msg in hits:
        print("[FAIL] %s:%d  %s  %s" % (display, idx, code, msg))
    for display, idx, code, msg in notes:
        print("[note] %s:%d  %s  %s" % (display, idx, code, msg))
    for e in errors:
        print("[err ] %s" % e)
    r = summary.get("refs") or {}
    f = summary.get("figures") or {}
    t = summary.get("terms") or {}
    print("SUMMARY: style=%s  条目 %d / 引用 %d（缺 %d / 未引 %d）| "
          "图注表注 %d / 提及 %d（未提 %d / 悬空 %d）| 术语候选 %d（未归一 %d）"
          % (style, r.get("entries", 0), r.get("cites", 0), r.get("missing", 0),
             r.get("uncited", 0), f.get("caps", 0), f.get("mentions", 0),
             f.get("uncited", 0), f.get("dangling", 0),
             t.get("candidates", 0), t.get("mixed", 0)))


# ---------------------------------------------------------------- 自测

def _st_capture(argv):
    """进程内跑 main()，返回 (rc, stdout+stderr)。"""
    out = io.StringIO()
    old_o, old_e = sys.stdout, sys.stderr
    sys.stdout = sys.stderr = out
    try:
        rc = main(argv)
    except SystemExit as exc:
        rc = exc.code if isinstance(exc.code, int) else EXIT_USAGE
    finally:
        sys.stdout, sys.stderr = old_o, old_e
    return rc, out.getvalue()


def _st_write(path, text):
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)
    return path


def run_selftest() -> int:
    fails = []

    def check(name, got, want):
        if got != want:
            fails.append("%s: got %r want %r" % (name, got, want))
            print("  FAIL %s: got %r want %r" % (name, got, want))
        else:
            print("  OK   %s" % name)

    tmp = tempfile.mkdtemp(prefix="ptk-consistency-")
    old_cwd = os.getcwd()
    try:
        os.chdir(tmp)
        os.mkdir("ms")
        # 正样本：引用、图表、术语全部一致
        good = ("# Paper\n\nWe cite [1] and [2-3] here. See Fig. 1 and Table 1.\n\n"
                "Strength was 45 wt% at 20 C.\n\nFig. 1. Strength.\n\nTable 1: Composition.\n")
        _st_write("ms/a.md", good)
        _st_write("refs.md", "[1] Alpha 2020\n[2] Beta 2021\n[3] Gamma 2022\n")

        rc, out = _st_capture(["ms", "--refs", "refs.md"])
        check("正样本 rc=0", rc, EXIT_OK)
        check("正样本报告 PASS", "RESULT: FAIL" not in out, True)

        # 回归（批 A1）：`***` 在 CommonMark 是 thematic break，不是围栏。
        # 修复前它被当围栏 → 其间引用整段免检（rc=0 假绿）；修复后必须报 ref-missing。
        _st_write("ms/a.md", good + "\n***\n\nExtra cite [9].\n\n***\n")
        rc, out = _st_capture(["ms", "--refs", "refs.md"])
        check("*** 之间夹引用 → rc=1（不得当围栏跳过）", rc, EXIT_FAIL)
        check("*** 之间报 ref-missing", "ref-missing" in out, True)

        # 判据 1：引用不存在的条目
        _st_write("ms/a.md", good.replace("cite [1]", "cite [4]"))
        rc, out = _st_capture(["ms", "--refs", "refs.md"])
        check("引用无该条目 → rc=1", rc, EXIT_FAIL)
        check("报 ref-missing", "ref-missing" in out, True)

        # 判据 1：条目从未引用
        _st_write("ms/a.md", good.replace(" and [2-3]", ""))
        rc, out = _st_capture(["ms", "--refs", "refs.md"])
        check("条目未引用 → rc=1", rc, EXIT_FAIL)
        check("报 ref-uncited", "ref-uncited" in out, True)

        # 判据 1：区间反序（rc=2 面；三条条目仍各自被引用，故不产生附带命中）
        _st_write("ms/a.md", good.replace("[1] and [2-3]", "[1] and [2] and [3] and [3-2]"))
        rc, out = _st_capture(["ms", "--refs", "refs.md"])
        check("区间反序 → rc=2", rc, EXIT_USAGE)
        check("报区间反序", "区间反序" in out, True)

        # 判据 1：形似引用（全角括号；原引用保留，避免附带 ref-uncited）
        _st_write("ms/a.md", good + "\nAnother marker ［４］ was left over.\n")
        rc, out = _st_capture(["ms", "--refs", "refs.md"])
        check("全角括号引用 → rc=2", rc, EXIT_USAGE)
        check("报引用标记不合口径", "引用标记不合口径" in out, True)

        # 判据 1：无条目源
        _st_write("ms/a.md", "# Paper\n\nNo refs here.\n")
        rc, out = _st_capture(["ms"])
        check("无条目源 → rc=2", rc, EXIT_USAGE)
        check("说明检查①无法进行", "检查①无法进行" in out, True)

        # 条目源唯一化：--refs 文件里的 [1] 不算引用（用独立文献表，不污染上面的 refs.md）
        _st_write("ms/a.md", "# Paper\n\nWe cite [1] and [2].\n\n"
                             "See Fig. 1 and Table 1.\n\nFig. 1. S.\n\nTable 1: C.\n")
        _st_write("refs2.md", "[1] Alpha 2020\n[2] Beta 2021\n")
        rc, out = _st_capture(["ms", "--refs", "refs2.md"])
        check("条目源唯一化后 rc=0", rc, EXIT_OK)

        # 判据 2：有注无提及 / 有提及无注
        _st_write("ms/a.md", good.replace(" See Fig. 1 and Table 1.", ""))
        rc, out = _st_capture(["ms", "--refs", "refs.md"])
        check("图注未被提及 → rc=1", rc, EXIT_FAIL)
        check("报 fig-uncited", "fig-uncited" in out, True)
        _st_write("ms/a.md", good.replace("See Fig. 1 and Table 1.",
                                          "See Fig. 1 and Table 1 and Fig. 5."))
        rc, out = _st_capture(["ms", "--refs", "refs.md"])
        check("悬空提及 → rc=1", rc, EXIT_FAIL)
        check("报 fig-dangling", "fig-dangling" in out, True)

        # 判据 2：四位编号（rc=2 面）
        _st_write("ms/a.md", good + "\nFig. 1000. Overlong caption.\n")
        rc, out = _st_capture(["ms", "--refs", "refs.md"])
        check("四位图号 → rc=2", rc, EXIT_USAGE)
        check("报超出 1–999 口径", "1–999" in out, True)

        # 判据 3：术语共存
        _st_write("ms/a.md", good + "\nSecond batch was 45 wt % again.\n")
        rc, out = _st_capture(["ms", "--refs", "refs.md"])
        check("wt% 与 wt % 共存 → rc=1", rc, EXIT_FAIL)
        check("报 terms-unnormalized", "terms-unnormalized" in out, True)
        _st_write("ms/a.md", good + "\nWe measured CO2 and CO_2 both.\n")
        rc, out = _st_capture(["ms", "--refs", "refs.md"])
        check("CO2 与 CO_2 共存 → rc=1", rc, EXIT_FAIL)
        _st_write("ms/a.md", good + "\nThe value reached 45 in 2020.\n")
        rc, out = _st_capture(["ms", "--refs", "refs.md"])
        check("正常散文不误报术语 → rc=0", rc, EXIT_OK)

        # 围栏内不计：fence 里的 [9] 不算引用
        _st_write("ms/a.md", good + "\n```\ncite [9]\n```\n")
        rc, out = _st_capture(["ms", "--refs", "refs.md"])
        check("围栏内引用不计 → rc=0", rc, EXIT_OK)

        # 未闭合围栏 → rc=2
        _st_write("ms/a.md", good + "\n```\nno close\n")
        rc, out = _st_capture(["ms", "--refs", "refs.md"])
        check("未闭合围栏 → rc=2", rc, EXIT_USAGE)
        check("报未闭合围栏", "未闭合围栏" in out, True)

        # 非 UTF-8 / NUL → rc=2
        with open("ms/bad.md", "wb") as fh:
            fh.write(b"# Bad\n\x00\x01binary\n")
        rc, out = _st_capture(["ms", "--refs", "refs.md"])
        check("NUL 文本 → rc=2", rc, EXIT_USAGE)
        check("报读不了", "读不了" in out, True)
        os.remove("ms/bad.md")

        # 作者年制：正反一对
        _st_write("ms/ay.md", "# Paper\n\nPrior work (Smith, 2020; 张三，2021) agrees.\n"
                              "See Fig. 1 and Table 1.\n\nFig. 1. S.\n\nTable 1: C.\n")
        _st_write("ayrefs.md", "Smith, J. 2020. A study. Journal.\n"
                               "张三. 2021. 一项研究. 期刊.\n")
        rc, out = _st_capture(["ms/ay.md", "--refs", "ayrefs.md",
                               "--citation-style", "author-year"])
        check("作者年制正样本 rc=0", rc, EXIT_OK)
        _st_write("ms/ay.md", "# Paper\n\nPrior work (Smith, 2019) agrees.\n"
                              "See Fig. 1 and Table 1.\n\nFig. 1. S.\n\nTable 1: C.\n")
        rc, out = _st_capture(["ms/ay.md", "--refs", "ayrefs.md",
                               "--citation-style", "author-year"])
        check("作者年制年份不符 → rc=1", rc, EXIT_FAIL)
        check("报 cite-missing", "cite-missing" in out, True)

        # 作者年制缺 --refs → rc=2
        rc, out = _st_capture(["ms/ay.md", "--citation-style", "author-year"])
        check("作者年制缺 --refs → rc=2", rc, EXIT_USAGE)

        # 引用制混用 → rc=2（两条作者年制引用都在位，不产生附带 ref-uncited）
        _st_write("ms/ay.md", "# Paper\n\nPrior work [1] agrees, as does (Smith, 2020; 张三，2021).\n"
                              "See Fig. 1 and Table 1.\n\nFig. 1. S.\n\nTable 1: C.\n")
        rc, out = _st_capture(["ms/ay.md", "--refs", "ayrefs.md",
                               "--citation-style", "author-year"])
        check("引用制混用 → rc=2", rc, EXIT_USAGE)
        check("报引用制混用", "引用制混用" in out, True)
        os.remove("ms/ay.md")            # 清场：ay.md 保留会给后续数字制片样本补上图表提及

        # FAIL 优先于 usage-error
        _st_write("ms/a.md", good.replace("See Fig. 1 and Table 1.", "") + "\n```\nopen\n")
        rc, out = _st_capture(["ms", "--refs", "refs.md"])
        check("FAIL 优先于 usage-error → rc=1", rc, EXIT_FAIL)

        # 只读承诺：输入字节零改动（跑前快照，跑后逐字节比对）
        _st_write("ms/a.md", good)
        snap = {os.path.join(root, f): open(os.path.join(root, f), "rb").read()
                for root, _d, fs in os.walk(".") for f in fs}
        _st_capture(["ms", "--refs", "refs.md"])
        snap2 = {os.path.join(root, f): open(os.path.join(root, f), "rb").read()
                 for root, _d, fs in os.walk(".") for f in fs}
        check("输入文件字节零改动", snap == snap2, True)

        # 路径不存在 → rc=2
        rc, out = _st_capture(["nope-dir"])
        check("输入路径不存在 → rc=2", rc, EXIT_USAGE)
        rc, out = _st_capture(["ms", "--refs", "nope.md"])
        check("--refs 不存在 → rc=2", rc, EXIT_USAGE)
    finally:
        os.chdir(old_cwd)
        import shutil
        shutil.rmtree(tmp, ignore_errors=True)
        check("临时目录用毕即删", os.path.isdir(tmp), False)
    if fails:
        print("CONSISTENCY-CHECK SELFTEST FAIL（%d 项）" % len(fails))
        for f in fails:
            print("  - " + f)
        return EXIT_FAIL
    print("CONSISTENCY-CHECK SELFTEST PASS")
    return EXIT_OK


# ---------------------------------------------------------------- CLI

def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        prog="consistency-check.py",
        description="合稿一致性机检（引用 ↔ 文献表 / 图表编号 ↔ 提及 / 术语归一）")
    ap.add_argument("paths", nargs="*", help="md 文件或目录（目录递归收 *.md）")
    ap.add_argument("--refs", help="文献表所在单个文件（编号制条目行首 [n]；作者年制为含年份行）")
    ap.add_argument("--citation-style", default="numeric", choices=CITATION_STYLES,
                    help="引用制（默认 numeric；author-year 须配 --refs）")
    ap.add_argument("--selftest", action="store_true", help="离线自测：合成样本 + 临时目录")
    args = ap.parse_args(argv)

    if args.selftest:
        return run_selftest()

    hits, notes, errors, summary = run_all(args.paths, args.refs, args.citation_style)
    emit(hits, notes, errors, summary, args.citation_style)
    # FAIL 优先于 usage-error：不一致不得被路径错误糊成 0。
    if hits:
        print("RESULT: FAIL (%d)" % len(hits))
        return EXIT_FAIL
    if errors:
        print("RESULT: USAGE-ERROR (%d)" % len(errors))
        return EXIT_USAGE
    print("RESULT: PASS")
    return EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
