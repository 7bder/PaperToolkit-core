#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tools/review-pair.py — 评审环机检（意见 ↔ 裁定 ↔ 返修 ↔ 收敛）

契约：`contracts/review-loop.schema.md`（schema 1）

用法：
    python tools/review-pair.py --project .                    # 机检意见表与返修表
    python tools/review-pair.py --project . --allow-pending    # 评审中：允许未裁定
    python tools/review-pair.py --project . --require-converged  # 投稿前：必须已收敛
    python tools/review-pair.py --project . --report out.json  # 统计落盘
    python tools/review-pair.py --selftest

退出码：0 全绿（或按参数允许）/ 1 判据未过 / 2 形态错

判据（P-1…P-8）与收敛口径见契约 §6/§7。本工具**只读**评审产物，不写任何文件
（`--report` 除外），裁定权在人（闸门 G22）。
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import tempfile
from pathlib import Path

from _layout import PATHS

COMMENTS_REL = PATHS["review_comments"]
RESPONSES_REL = PATHS["review_response"]
REVIEW_DIR = COMMENTS_REL.rsplit("/", 1)[0]
ROUND_PLAN_GLOB = Path(PATHS["review_round_plan"]).name.replace("<N>", "*").replace("<date>", "*")
ROUND_SUMMARY_REL = PATHS["review_summary"]

COLUMNS_C = ["id", "round", "reviewer", "layer", "level", "locate", "comment",
             "verdict", "reason", "state"]
COLUMNS_R = ["id", "round", "locate", "change", "evidence"]
LEVELS = {"CRITICAL", "MAJOR", "MINOR"}
LAYERS = {"L1", "L2", "L3", "L4", "L5", "L6"}
VERDICTS = {"accept", "reject", "defer", "pending"}
STATES = {"open", "fixed", "verified", "rejected", "deferred"}
VAGUE_LOCATE = {"", "-", "—", "全文", "通篇", "all", "n/a"}
ROUND_RE = re.compile(r"^R([1-9][0-9]*)$")
ID_RE = re.compile(r"^R-[0-9]+$")

RC_PASS, RC_FAIL, RC_ERROR = 0, 1, 2
MINOR_RATIO_WARN = 0.8
MINOR_COMMENTS = 5
DEFAULT_MIN_REVIEWERS = 2
DEFAULT_REQUIRE_LAYERS = 0


class FormError(Exception):
    """形态错 → rc=2（不是「评审没过」，是「表本身不合格」）。"""


def _read(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except FileNotFoundError as exc:
        raise FormError(f"找不到 {path.name}") from exc
    except UnicodeDecodeError as exc:
        raise FormError(f"{path.name} 非 UTF-8：{exc}") from exc


def _blank(value) -> bool:
    """"-" / "—" 与空等价：表格里用占位符不算「写了理由/复验锚」。"""
    return str(value or "").strip() in ("", "-", "—")


def _split_row(line: str) -> list:
    return [c.strip() for c in line.strip().strip("|").split("|")]


def read_table(path: Path, columns: list) -> list:
    """读 Markdown 表：按表头列名取值，列序无关；缺列即形态错。

    **只读第一张表**，且发现后面还有表就硬失败：按轮拆成多张表时，第二张及以后的
    意见会被静默忽略，而收敛判据只数读到的行——那等于「不写的轮次自动算零新增」。
    """
    lines = _read(path).splitlines()
    rows, header, in_table = [], None, False
    for lineno, line in enumerate(lines, 1):
        stripped = line.strip()
        if not stripped.startswith("|"):
            if in_table and rows:
                if any(rest.strip().startswith("|") for rest in lines[lineno:]):
                    raise FormError(
                        f"{path.name}:{lineno} 之后还有表格：本工具只读第一张表。"
                        f"按轮拆表会让后续轮次被静默忽略（收敛判据失真）；"
                        f"请用 round 列区分轮次，保持单表")
                break
            in_table = False
            header = None
            continue
        cells = _split_row(stripped)
        if header is None:
            header = [c.lower() for c in cells]
            missing = [c for c in columns if c not in header]
            if missing:
                raise FormError(f"{path.name}:{lineno} 表头缺列 {missing}（需 {columns}）")
            in_table = True
            continue
        if all(re.fullmatch(r":?-{2,}:?", c) for c in cells if c):
            continue
        if len(cells) != len(header):
            raise FormError(f"{path.name}:{lineno} 单元格 {len(cells)} 个，表头 {len(header)} 列")
        rows.append({header[i]: cells[i] for i in range(len(header))})
    if header is None:
        raise FormError(f"{path.name} 没有可读的 Markdown 表")
    return rows


def plan_rounds(project: Path) -> set:
    """轮次也从 42-round-plan-r<N>-*.md 读：轮次必须先有计划，才谈得上收敛。"""
    rounds = set()
    for p in sorted((project / REVIEW_DIR).glob(ROUND_PLAN_GLOB)):
        m = re.search(r"-r([1-9][0-9]*)-", p.name)
        if m:
            rounds.add(int(m.group(1)))
    return rounds


# ---------------------------------------------------------------- 校验

def validate_comments(rows: list) -> tuple:
    """P-1/P-2/P-3/P-7：返回 (findings, ids)。形态错直接抛 FormError。"""
    findings, ids = [], []
    for i, r in enumerate(rows, 1):
        rid = r.get("id", "").strip()
        tag = f"第 {i} 行" if not rid else rid
        if not ID_RE.match(rid):
            raise FormError(f"{tag}: id 须形如 R-1，实为 {rid!r}")
        if rid in ids:
            raise FormError(f"{tag}: id 重复（意见 id 只增不改）")
        ids.append(rid)
        if not ROUND_RE.match(r.get("round", "")):
            raise FormError(f"{tag}: round 须形如 R1，实为 {r.get('round')!r}")
        if not r.get("reviewer", "").strip():
            raise FormError(f"{tag}: reviewer 为空（异构评审人是硬要求）")
        if r.get("layer") not in LAYERS:
            raise FormError(f"{tag}: layer 须为 L1–L6，实为 {r.get('layer')!r}")
        if r.get("level") not in LEVELS:
            raise FormError(f"{tag}: level 须为 CRITICAL/MAJOR/MINOR，实为 {r.get('level')!r}")
        if r.get("locate", "").strip() in VAGUE_LOCATE:
            raise FormError(f"{tag}: locate 须定位到节/表/图/行，实为 {r.get('locate')!r}")
        if not r.get("comment", "").strip():
            raise FormError(f"{tag}: comment 为空（评审意见不得空白）")
        verdict, state = r.get("verdict", ""), r.get("state", "")
        if verdict not in VERDICTS:
            raise FormError(f"{tag}: verdict 须为 accept/reject/defer/pending，实为 {verdict!r}")
        if state not in STATES:
            raise FormError(f"{tag}: state 须为 open/fixed/verified/rejected/deferred，"
                            f"实为 {state!r}")
        if verdict == "accept" and state not in ("fixed", "verified", "open"):
            raise FormError(f"{tag}: accept 的 state 只能是 fixed/verified/open，实为 {state}")
        if verdict == "reject" and state != "rejected":
            raise FormError(f"{tag}: reject 的 state 必须是 rejected，实为 {state}")
        if verdict == "defer" and state != "deferred":
            raise FormError(f"{tag}: defer 的 state 必须是 deferred，实为 {state}")
        if verdict == "pending" and state != "open":
            raise FormError(f"{tag}: pending 的 state 必须是 open，实为 {state}")
        if verdict == "reject" and _blank(r.get("reason")):
            raise FormError(f"{tag}: reject 必须写理由（驳回不是静默）")
        if verdict == "defer" and not re.search(r"R[1-9][0-9]*", r.get("reason") or ""):
            raise FormError(f"{tag}: defer 的理由须写明推到哪轮（如 →R3）")
    return findings, ids


def validate_responses(rows: list, comment_ids: list) -> tuple:
    """P-5/P-6 + 形态：孤儿返修行、verified 无锚。"""
    findings = []
    for i, r in enumerate(rows, 1):
        rid = r.get("id", "").strip()
        if not ID_RE.match(rid):
            raise FormError(f"返修表第 {i} 行: id 须形如 R-1，实为 {rid!r}")
        if not ROUND_RE.match(r.get("round", "")):
            raise FormError(f"返修表第 {i} 行: round 须形如 R1，实为 {r.get('round')!r}")
        if _blank(r.get("change")) or str(r.get("change")).strip() in ("已修改", "fixed"):
            raise FormError(f"返修表第 {i} 行: change 须写清改了什么（不可只写「已修改」）")
    return findings


def check(project: Path, allow_pending: bool, min_reviewers: int,
          require_layers: int) -> tuple:
    """跑 P-1…P-8。返回 (findings, stats, comments, responses)。"""
    crows = read_table(project / COMMENTS_REL, COLUMNS_C)
    rrows = read_table(project / RESPONSES_REL, COLUMNS_R)
    findings = []
    _, cids = validate_comments(crows)
    validate_responses(rrows, cids)

    by_id = {r["id"].strip(): r for r in crows}
    resp_by_id: dict = {}
    for r in rrows:
        resp_by_id.setdefault(r["id"].strip(), []).append(r)

    # P-2 已裁定
    pending = [i for i in cids if by_id[i]["verdict"] == "pending"]
    if pending:
        msg = f"{len(pending)} 条未裁定（{', '.join(pending[:6])}"
        msg += " 等）" if len(pending) > 6 else "）"
        if allow_pending:
            print(f"  [warn] P-2 {msg}——按 --allow-pending 放行（评审进行中）")
        else:
            findings.append(("P-2", msg + "：裁定是人工闸门（G22），未裁定不得进返修"))

    # P-4 accept 必有配对
    for i in cids:
        if by_id[i]["verdict"] != "accept":
            continue
        pairs = resp_by_id.get(i, [])
        if not pairs:
            findings.append(("P-4", f"{i} 已接受但返修表无配对行（意见悬空）"))

    # P-5 孤儿返修行
    for i in sorted(resp_by_id):
        if i not in by_id:
            findings.append(("P-5", f"返修表 {i} 不在意见表（未授权改动 / id 打错）"))

    # P-6 verified 需复验锚
    for r in rrows:
        if by_id.get(r["id"].strip(), {}).get("state") == "verified" \
                and _blank(r.get("evidence")):
            findings.append(("P-6", f"{r['id']} 已标 verified 但返修行缺 evidence（复验锚）"))

    # P-8 同轮评审人数
    rounds = sorted({int(ROUND_RE.match(r["round"]).group(1)) for r in crows})
    for rd in rounds:
        who = {r["reviewer"].strip() for r in crows if int(ROUND_RE.match(r["round"]).group(1)) == rd}
        if len(who) < min_reviewers:
            findings.append(("P-8", f"R{rd} 只有 {len(who)} 个评审人 < {min_reviewers}"
                                    f"（异构视角 ≥{min_reviewers}）"))

    layers = sorted({r["layer"] for r in crows})
    if require_layers and len(layers) < require_layers:
        missing = sorted(LAYERS - set(layers))
        findings.append(("P-9", f"六层覆盖不足：{len(layers)}/{require_layers}，缺 {missing}"))

    # C1-b：有计划、无意见行 —— 不硬判（可能真的零意见），但必须让人看见。
    # 收敛判据按「意见表里的 CRIT/MAJOR 行数」算，空轮会自动算成零新增；
    # 若不提示，凭空建一个空的 42-round-plan-r2.md 就能凑出"连续两轮无新增"。
    planned = plan_rounds(project)
    seen = {int(ROUND_RE.match(r["round"]).group(1)) for r in crows}
    for rd in sorted(planned - seen):
        print(f"  [warn] R{rd} 有 round-plan 但意见表无该轮行：若该轮确实零意见，"
              f"请写进 43-round-summary.md；否则收敛会把它当零新增")

    stats = _stats(crows, rrows, rounds, layers)
    return findings, stats, crows, rrows


def _stats(crows: list, rrows: list, rounds: list, layers: list) -> dict:
    by_level, by_round = {}, {}
    for r in crows:
        by_level[r["level"]] = by_level.get(r["level"], 0) + 1
        by_round.setdefault(r["round"], {"CRITICAL": 0, "MAJOR": 0, "MINOR": 0})
        by_round[r["round"]][r["level"]] += 1
    total = len(crows) or 1
    minor = by_level.get("MINOR", 0)
    return {
        "comments": len(crows),
        "responses": len(rrows),
        "by_level": by_level,
        "by_round": by_round,
        "layers": layers,
        "reviewers": sorted({r["reviewer"] for r in crows}),
        "minor_ratio": round(minor / total, 3),
    }


def convergence(crows: list, rounds: set) -> dict:
    """连续两轮无新增 CRITICAL/MAJOR 才算收敛（契约 §7）。"""
    new = {rd: 0 for rd in rounds}
    for r in crows:
        if r["level"] in ("CRITICAL", "MAJOR"):
            rd = int(ROUND_RE.match(r["round"]).group(1))
            new[rd] = new.get(rd, 0) + 1
    seq = sorted(new)
    converged_at = None
    for i in range(1, len(seq)):
        a, b = seq[i - 1], seq[i]
        if b - a == 1 and new[a] == 0 and new[b] == 0:
            converged_at = b
            break
    return {"new_crit_major_by_round": {f"R{k}": v for k, v in sorted(new.items())},
            "rounds": len(seq), "converged": converged_at is not None,
            "converged_at": f"R{converged_at}" if converged_at else None}


# ---------------------------------------------------------------- 自测

def selftest() -> int:
    fails = []

    def check_eq(name, got, want):
        if got != want:
            fails.append(f"{name}: got {got!r} want {want!r}")
            print(f"  FAIL {name}: got {got!r} want {want!r}")
        else:
            print(f"  OK   {name}")

    tmp = Path(tempfile.mkdtemp(prefix="ptk-review-"))
    try:
        proj = tmp / "paper"
        (proj / "40-review").mkdir(parents=True)

        def w(rel, text):
            q = proj / rel
            q.parent.mkdir(parents=True, exist_ok=True)
            q.write_text(text, encoding="utf-8", newline="\n")

        head = ("| id | round | reviewer | layer | level | locate | comment | "
                "verdict | reason | state |\n|---|---|---|---|---|---|---|---|---|---|\n")
        rhead = ("| id | round | locate | change | evidence |\n|---|---|---|---|---|\n")

        def comments(*rows):
            return head + "".join(rows)

        def responses(*rows):
            return rhead + "".join(rows)

        # 干净基线：两条 MINOR，两个异构评审人，都有返修与复验锚
        base_rows = (
            "| R-1 | R1 | Reviewer 3 | L2 | MINOR | §3.2 表 2 | 表注缺单位 | "
            "accept | 补单位 | fixed |\n"
            "| R-2 | R1 | Reviewer 4 | L4 | MINOR | §5 第 2 段 | 措辞不一致 | "
            "accept | 统一术语 | verified |\n"
        )
        base_resp = (
            "| R-1 | R1 | §3.2 表 2 | 表注补 N 与单位 | 表 4 |\n"
            "| R-2 | R1 | §5 第 2 段 | 统一为 bus travel | 行 3 |\n"
        )
        w(COMMENTS_REL, comments(base_rows))
        w(RESPONSES_REL, responses(base_resp))
        w("40-review/42-round-plan-r1-2026-11-27.md", "plan r1\n")

        # C1-a：按轮拆成多张表 → 硬失败（修复前第二张表被静默忽略，
        # 等于「不写进第一张表的轮次自动算零新增」，收敛可被摆布）
        w(COMMENTS_REL, comments(base_rows) + "\n### R2\n\n" + comments(
            "| R-3 | R2 | Reviewer 5 | L2 | MINOR | §4 | 二轮意见 | accept | 已改 | fixed |\n"))
        try:
            check(proj, True, 2, 0)
            check_eq("多表意见 → 形态错", "未抛错", "FormError")
        except FormError as exc:
            check_eq("多表意见 → 形态错", "只读第一张表" in str(exc), True)
        w(COMMENTS_REL, comments(base_rows))

        # C1-b：有计划文件但该轮零意见行 → 告警，但不改退出码
        import contextlib as _ctx
        import io as _io
        w("40-review/42-round-plan-r2-2026-11-28.md", "plan r2\n")
        _buf = _io.StringIO()
        with _ctx.redirect_stdout(_buf):
            _f, _s, _c, _r = check(proj, True, 2, 0)
        check_eq("plan 有该轮但零意见 → 告警",
                 "R2 有 round-plan" in _buf.getvalue(), True)
        check_eq("该告警不进 findings（不改退出码）", _f, [])
        (proj / "40-review" / "42-round-plan-r2-2026-11-28.md").unlink()

        findings, stats, crows, _ = check(proj, False, 2, 0)
        check_eq("全绿基线 findings=0", [f[0] for f in findings], [])
        check_eq("统计：意见 2 条", stats["comments"], 2)
        check_eq("统计：覆盖层", stats["layers"], ["L2", "L4"])
        check_eq("统计：评审人 2 位", len(stats["reviewers"]), 2)
        conv = convergence(crows, plan_rounds(proj))
        check_eq("只有一轮 → 未收敛（需连续两轮）", conv["converged"], False)

        w("40-review/42-round-plan-r2-2026-11-28.md", "plan r2\n")
        conv = convergence(read_table(proj / COMMENTS_REL, COLUMNS_C), plan_rounds(proj))
        check_eq("R1/R2 均无新增 CRIT/MAJOR → 收敛于 R2", conv["converged_at"], "R2")

        # P-2 未裁定
        w(COMMENTS_REL, comments(base_rows.replace("accept | 补单位 | fixed",
                                                  "pending | - | open")))
        check_eq("未裁定 → P-2", [f[0] for f in check(proj, False, 2, 0)[0]], ["P-2"])
        check_eq("--allow-pending 放行", check(proj, True, 2, 0)[0], [])
        w(COMMENTS_REL, comments(base_rows))

        # P-4 意见悬空
        w(RESPONSES_REL, responses("| R-2 | R1 | §5 第 2 段 | 统一术语 | 行 3 |\n"))
        check_eq("accept 无配对 → P-4",
                 sorted(f[0] for f in check(proj, False, 2, 0)[0]), ["P-4"])

        # P-5 孤儿返修行
        w(RESPONSES_REL, responses(base_resp
                                   + "| R-9 | R1 | §6 | 顺手改了结论 | - |\n"))
        check_eq("孤儿返修行 → P-5",
                 sorted(f[0] for f in check(proj, False, 2, 0)[0]), ["P-5"])

        # P-6 verified 缺复验锚
        w(RESPONSES_REL, responses(
            "| R-1 | R1 | §3.2 表 2 | 补 N 与单位 | 表 4 |\n"
            "| R-2 | R1 | §5 第 2 段 | 统一术语 | - |\n"))
        check_eq("verified 缺 evidence → P-6",
                 sorted(f[0] for f in check(proj, False, 2, 0)[0]), ["P-6"])
        w(RESPONSES_REL, responses(base_resp))

        # P-8 同轮评审人不足
        w(COMMENTS_REL, comments(base_rows.replace("Reviewer 4", "Reviewer 3")))
        check_eq("同轮单评审人 → P-8（默认 2）",
                 sorted(f[0] for f in check(proj, False, 2, 0)[0]), ["P-8"])
        check_eq("--min-reviewers 1 → 放行", check(proj, False, 1, 0)[0], [])
        w(COMMENTS_REL, comments(base_rows))

        # P-9 六层覆盖
        check_eq("--require-layers 6 → P-9",
                 sorted(f[0] for f in check(proj, False, 2, 6)[0]), ["P-9"])

        # 形态错（rc=2 面）
        bad = [
            ("level 非法", base_rows.replace("| MINOR |", "| BLOCKER |", 1)),
            ("locate 写全文", base_rows.replace("§3.2 表 2", "全文", 1)),
            ("reject 无理由", base_rows.replace("accept | 补单位 | fixed",
                                                "reject | - | rejected")),
            ("defer 未写轮次", base_rows.replace("accept | 补单位 | fixed",
                                                 "defer | 下轮再说 | deferred")),
            ("verdict 与 state 不自洽", base_rows.replace("accept | 补单位 | fixed",
                                                          "accept | 补单位 | rejected")),
            ("id 重复", base_rows + base_rows.splitlines()[0] + "\n"),
            ("reviewer 空", base_rows.replace("Reviewer 3", " ")),
        ]
        for name, ctext in bad:
            w(COMMENTS_REL, head + ctext)
            try:
                check(proj, False, 2, 0)
                check_eq(f"{name} → FormError", False, True)
            except FormError:
                check_eq(f"{name} → FormError", True, True)
        w(COMMENTS_REL, comments(base_rows))

        # 返修表：缺表 / 缺列 / change 只写「已修改」
        (proj / RESPONSES_REL).unlink()
        try:
            check(proj, False, 2, 0)
            check_eq("缺返修表 → FormError", False, True)
        except FormError:
            check_eq("缺返修表 → FormError", True, True)
        w(RESPONSES_REL, "| id | round | locate | change |\n|---|---|---|---|\n")
        try:
            check(proj, False, 2, 0)
            check_eq("返修表缺 evidence 列 → FormError", False, True)
        except FormError:
            check_eq("返修表缺 evidence 列 → FormError", True, True)
        w(RESPONSES_REL, responses("| R-1 | R1 | §3.2 | 已修改 | 表 4 |\n"
                                   "| R-2 | R1 | §5 | 统一术语 | 行 3 |\n"))
        try:
            check(proj, False, 2, 0)
            check_eq("change 只写「已修改」→ FormError", False, True)
        except FormError:
            check_eq("change 只写「已修改」→ FormError", True, True)
        w(RESPONSES_REL, responses(base_resp))

        # 收敛：R1 有 MAJOR 时需 R2 与 R3 都干净
        w(COMMENTS_REL, comments(base_rows.replace("| MINOR |", "| MAJOR |", 1)
                                 .replace("| L2 |", "| L2 |", 1)))
        conv = convergence(read_table(proj / COMMENTS_REL, COLUMNS_C), plan_rounds(proj))
        check_eq("R1 有 MAJOR、只有 R2 → 未收敛", conv["converged"], False)
        w("40-review/42-round-plan-r3-2026-11-29.md", "plan r3\n")
        conv = convergence(read_table(proj / COMMENTS_REL, COLUMNS_C), plan_rounds(proj))
        check_eq("R2/R3 均干净 → 收敛于 R3", conv["converged_at"], "R3")

        # 只刷 MINOR 的轮次不算中断，但 minor_ratio 要能反映
        w(COMMENTS_REL, comments(base_rows
                                 + "| R-3 | R2 | Reviewer 5 | L4 | MINOR | §6 | 措辞 | "
                                   "accept | 改 | fixed |\n"))
        w(RESPONSES_REL, responses(base_resp
                                   + "| R-3 | R2 | §6 | 改措辞 | 行 4 |\n"))
        _, stats, _, _ = check(proj, False, 2, 0)
        check_eq("minor_ratio 可算", stats["minor_ratio"], 1.0)

        # CLI 面
        w(COMMENTS_REL, comments(base_rows))
        w(RESPONSES_REL, responses(base_resp))
        check_eq("--require-converged 已收敛 → rc=0",
                 main(["--project", str(proj), "--require-converged"]), RC_PASS)
        for f in (proj / REVIEW_DIR).glob(ROUND_PLAN_GLOB):
            f.unlink()
        check_eq("--require-converged 未收敛 → rc=1",
                 main(["--project", str(proj), "--require-converged"]), RC_FAIL)
        check_eq("不要求收敛时 → rc=0", main(["--project", str(proj)]), RC_PASS)
        rep = tmp / "report.json"
        rc = main(["--project", str(proj), "--report", str(rep)])
        data = json.loads(rep.read_text(encoding="utf-8"))
        check_eq("--report 写出统计", (rc, data["comments"]), (RC_PASS, 2))
        check_eq("--report 含收敛段", data["convergence"]["converged"], False)
    finally:
        import shutil
        shutil.rmtree(tmp, ignore_errors=True)
        check_eq("临时目录用毕即删", tmp.is_dir(), False)
    if fails:
        print(f"REVIEW-PAIR SELFTEST FAIL（{len(fails)} 项）")
        for f in fails:
            print("  - " + f)
        return 1
    print("REVIEW-PAIR SELFTEST PASS")
    return 0


# ---------------------------------------------------------------- CLI

def run(project: Path, allow_pending: bool, require_converged: bool,
        min_reviewers: int, require_layers: int, report: str) -> int:
    try:
        findings, stats, crows, _ = check(project, allow_pending, min_reviewers,
                                          require_layers)
    except FormError as exc:
        print(f"[形态错] {exc}")
        return RC_ERROR
    conv = convergence(crows, plan_rounds(project))

    print(f"[review-pair] {COMMENTS_REL}")
    print(f"  意见 {stats['comments']} 条 / 返修 {stats['responses']} 行 / "
          f"评审人 {len(stats['reviewers'])} 位")
    lv = stats["by_level"]
    print(f"  分级：CRITICAL {lv.get('CRITICAL', 0)} / MAJOR {lv.get('MAJOR', 0)} / "
          f"MINOR {lv.get('MINOR', 0)}（MINOR 占比 {stats['minor_ratio']}）")
    print(f"  覆盖层：{', '.join(stats['layers'])}")
    print(f"  新增 CRIT/MAJOR：{conv['new_crit_major_by_round'] or '（无）'}"
          f" → 收敛：{'是（' + str(conv['converged_at']) + '）' if conv['converged'] else '否'}")
    if stats["minor_ratio"] > MINOR_RATIO_WARN and stats["comments"] >= MINOR_COMMENTS:
        print("  [warn] MINOR 占比 >80%：疑似「刷 MINOR 凑轮次」，收敛判据不被触发")

    for code, msg in findings:
        print(f"  [FAIL] {code} {msg}")

    if conv["converged"] and conv["converged_at"]:
        stale = _stale_hint(project)
        if stale:
            print(f"  [warn] {stale}")

    if report:
        payload = dict(stats, convergence=conv,
                       findings=[{"code": c, "msg": m} for c, m in findings],
                       schema=1)
        Path(report).write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
                                encoding="utf-8")
        print(f"  [ok] 统计 → {report}")

    if findings:
        print(f"RESULT: FAIL ({len(findings)} 项)")
        return RC_FAIL
    if require_converged and not conv["converged"]:
        print("RESULT: FAIL（未收敛：需要连续两轮无新增 CRITICAL/MAJOR）")
        return RC_FAIL
    print("RESULT: PASS" + ("（已收敛）" if conv["converged"] else "（未要求收敛）"))
    return RC_PASS


def _stale_hint(project: Path) -> str:
    """版本对账：追溯矩阵里的 stale 行意味着结论被重算过，评审结论需复验。"""
    p = project / PATHS["trace_matrix"]
    if not p.is_file():
        return ""
    n = sum(1 for line in p.read_text(encoding="utf-8", errors="replace").splitlines()
            if line.strip().startswith("|") and "| stale |" in line)
    return f"追溯矩阵有 {n} 行 stale：受影响 claim 的评审结论需复验（契约 §8）" if n else ""


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="review-pair.py")
    ap.add_argument("--project", default=".")
    ap.add_argument("--allow-pending", action="store_true",
                    help="评审进行中：允许 verdict=pending（只告警）")
    ap.add_argument("--require-converged", action="store_true",
                    help="投稿前硬门：必须已收敛（连续两轮无新增 CRITICAL/MAJOR）")
    ap.add_argument("--min-reviewers", type=int, default=DEFAULT_MIN_REVIEWERS,
                    help="同轮最少异构评审人数（默认 2）")
    ap.add_argument("--require-layers", type=int, default=DEFAULT_REQUIRE_LAYERS,
                    help="要求覆盖的检查层数（0=不要求；投稿前自审常用 6）")
    ap.add_argument("--report", default=None, help="统计 JSON 落盘路径")
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args(argv)

    if args.selftest:
        return selftest()
    return run(Path(args.project).resolve(), args.allow_pending, args.require_converged,
               args.min_reviewers, args.require_layers, args.report)


if __name__ == "__main__":
    sys.exit(main())
