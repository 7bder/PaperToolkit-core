#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tools/verify.py — PaperToolkit 机检判据件（工单轨 / 引擎轨共用）

形态锁死：  python tools/verify.py task-<id> [--project DIR]
自测：      python tools/verify.py --selftest
列任务：    python tools/verify.py --list

退出码：0 PASS / 1 FAIL / 2 形态错（用法错、manifest schema 不符、空断言、目录当文件）
契约：contracts/verify-manifest.schema.json（schema=2）
断言：files / json_files / globs / absent_paths / run / recompute / trace / count_distinct
"""
from __future__ import annotations

import argparse
import contextlib
import glob as _glob
from collections import Counter
import hashlib
import io
import json
import math
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

SCHEMA_VERSION = 2
MANIFEST_REL = Path("tools") / "verify-manifest.json"
WAIVER_REL = Path("00-admin") / "08-waivers.md"
# waiver 台账的合法形态：编号 | 断言 | 签发人 | 日期 | 理由（契约 contracts/waivers.schema.md）。
# 「waiver 签发」是人闸门，但此前任意 `| W-1 | A1 |` 两列行即生效、且无签发人与理由字段，
# 等于 agent 可以自己加一行把非 CRITICAL 失败降级——闸门是软的。
WAIVER_MIN_COLS = 5

PASS, FAIL, WAIVED = "PASS", "FAIL", "WAIVED"
RC_PASS, RC_FAIL, RC_ERROR = 0, 1, 2

# 核心证明类断言不可被 waiver 豁免：命中即形态错（rc=2），不是降级。
CRITICAL_TYPES = {"run", "recompute", "trace"}

# 与 tools/trace-build.py 逐字同源的"口径常量"：守卫 50-parity.py 比对两边是否相等。
# 历史上 claim 正则两处不一（C-[0-9]+ vs C-[A-Za-z0-9-]+），"C-2024a" 被生成器丢行、
# 却被判据判孤儿——两边都按自己的规则"正确"，只有放一起才看得出分歧。
CLAIM_ID_RE = re.compile(r"C-[A-Za-z0-9-]+")
REFS_TOKEN_RE = re.compile(r"refs:([A-Za-z0-9_.:-]+)")


def _resolve(project: Path, rel: str) -> Path:
    """把项目相对路径钉在项目根内；绝对路径与 `..` 一律形态错。"""
    p = Path(rel)
    if p.is_absolute() or ".." in p.parts:
        raise FormError(f"越界路径: {rel}")
    return project / p


class FormError(Exception):
    """形态错 → 退出码 2。"""


def _read_strict(path: Path) -> str:
    data = path.read_bytes()
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise FormError(f"{path} 非 UTF-8：{exc}") from exc


def _require_file(path: Path) -> None:
    if path.is_dir():
        raise FormError(f"{path} 是目录，不是文件")


def load_manifest(project: Path) -> dict:
    mpath = project / MANIFEST_REL
    if not mpath.is_file():
        raise FormError(f"找不到 {MANIFEST_REL}")
    try:
        manifest = json.loads(_read_strict(mpath))
    except json.JSONDecodeError as exc:
        raise FormError(f"{MANIFEST_REL} JSON 非法：{exc}") from exc
    if manifest.get("schema") != SCHEMA_VERSION:
        raise FormError(
            f"manifest schema={manifest.get('schema')} 期望 {SCHEMA_VERSION}（须显式迁移）"
        )
    return manifest


def load_waivers(project: Path) -> dict:
    """读 waiver 台账：编号 → 断言 id。形态不符即 FormError（不静默降级为"无 waiver"）。

    只认 5 列（编号|断言|签发人|日期|理由）：缺列或缺值说明没人真的签发过，
    不能拿它换一个 WAIVED。CRITICAL 断言另有拒受理逻辑，见 verify_task。
    """
    wpath = project / WAIVER_REL
    if not wpath.is_file():
        return {}
    waivers = {}
    for lineno, line in enumerate(
            wpath.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
        stripped = line.strip()
        if not stripped.startswith("|"):
            continue
        cells = [c.strip() for c in stripped.strip("|").split("|")]
        if not cells or not cells[0].startswith("W-"):
            continue
        if all(set(c) <= set("-: ") and "-" in c for c in cells if c):
            continue                                   # 表头分隔行
        if len(cells) < WAIVER_MIN_COLS:
            raise FormError(
                f"{WAIVER_REL}:{lineno} waiver 须 {WAIVER_MIN_COLS} 列"
                f"（编号|断言|签发人|日期|理由），实为 {len(cells)} 列：{stripped[:60]}")
        if not all(cells[1:WAIVER_MIN_COLS]):
            raise FormError(
                f"{WAIVER_REL}:{lineno} waiver 的断言/签发人/日期/理由不得为空：{stripped[:60]}")
        waivers[cells[1]] = cells[0]
    return waivers


def _assert_files(a: dict, project: Path):
    paths = a.get("paths") or []
    if not paths:
        raise FormError("files 断言缺 paths")
    missing = []
    for rel in paths:
        p = _resolve(project, rel)
        _require_file(p)
        if not p.is_file() or p.stat().st_size == 0:
            missing.append(rel)
    if missing:
        return FAIL, f"缺失/为空: {', '.join(missing)}"
    return PASS, f"{len(paths)} 个文件均存在且非空"


def _assert_json_files(a: dict, project: Path):
    paths = a.get("paths") or []
    keys = a.get("keys") or []
    if not paths:
        raise FormError("json_files 断言缺 paths")
    problems = []
    for rel in paths:
        p = _resolve(project, rel)
        _require_file(p)
        if not p.is_file():
            problems.append(f"{rel}: 不存在")
            continue
        try:
            data = json.loads(_read_strict(p))
        except FormError:
            raise
        except json.JSONDecodeError as exc:
            problems.append(f"{rel}: 解码失败 {exc}")
            continue
        for k in keys:
            if k not in data or data[k] in (None, "", [], {}):
                problems.append(f"{rel}: 键 {k} 缺失或为空")
    if problems:
        return FAIL, "; ".join(problems)
    return PASS, f"{len(paths)} 个 JSON 合法"


def _assert_globs(a: dict, project: Path):
    patterns = a.get("patterns") or []
    minimum = int(a.get("min", 1))
    if not patterns:
        raise FormError("globs 断言缺 patterns")
    for pat in patterns:
        pp = Path(pat)
        if pp.is_absolute() or ".." in pp.parts:
            raise FormError(f"globs 越界路径: {pat}")
    if a.get("per_dir"):
        return _assert_globs_per_dir(patterns, minimum, project)
    total = 0
    for pat in patterns:
        hits = [Path(x) for x in _glob.glob(str(project / pat), recursive=True)]
        total += sum(1 for h in hits if h.is_file())
    if total < minimum:
        return FAIL, f"匹配 {total} < 下限 {minimum}"
    return PASS, f"匹配 {total} ≥ {minimum}"


def _assert_globs_per_dir(patterns: list, minimum: int, project: Path):
    """逐目录校验（F-7）：每个命中目录都必须含齐全部文件名。

    语义：所有 pattern 共用同一段目录模式（最后一段必须是纯文件名），
    目录由该模式展开；`min` = 目录数下限。总命中数语义会被「一个 step 凑齐三件」
    蒙过，这里改成「每个 step 各自四件齐」。
    """
    dirs, names = set(), []
    for pat in patterns:
        posix = str(pat).replace("\\", "/")
        d, _, name = posix.rpartition("/")
        if not d or not name or any(ch in name for ch in "*?["):
            raise FormError(f"per_dir 的 pattern 须为「目录模式/文件名」且文件名不含通配：{pat}")
        dirs.add(d)
        names.append(name)
    if len(dirs) > 1:
        raise FormError(f"per_dir 要求各 pattern 的目录部分相同，实为 {sorted(dirs)}")
    if len(set(names)) != len(names):
        raise FormError(f"per_dir 的 pattern 文件名重复：{names}")
    dirpat = dirs.pop()
    hit_dirs = sorted({h for h in (Path(x) for x in _glob.glob(
        str(project / dirpat), recursive=True)) if h.is_dir()})
    if len(hit_dirs) < minimum:
        return FAIL, f"目录 {len(hit_dirs)} 个 < 下限 {minimum}（模式 {dirpat}）"
    missing = []
    for d in hit_dirs:
        for name in names:
            f = d / name
            if not f.is_file() or f.stat().st_size == 0:
                missing.append(f.relative_to(project).as_posix())
    if missing:
        shown = ", ".join(missing[:4])
        more = f" 等 {len(missing)} 个" if len(missing) > 4 else ""
        return FAIL, f"{len(hit_dirs)} 个目录未齐/为空：{shown}{more}"
    return PASS, f"{len(hit_dirs)} 个目录 × {len(names)} 个文件均齐"


def _assert_absent(a: dict, project: Path):
    paths = a.get("paths") or []
    if not paths:
        raise FormError("absent_paths 断言缺 paths")
    found = [rel for rel in paths if _resolve(project, rel).exists()]
    if found:
        return FAIL, f"不应存在: {', '.join(found)}"
    return PASS, f"{len(paths)} 个路径均不存在（符合预期）"


def _assert_run(a: dict, project: Path):
    cmd = a.get("cmd") or []
    expect = int(a.get("expect_rc", 0))
    if not cmd:
        raise FormError("run 断言缺 cmd")
    proc = subprocess.run(cmd, cwd=str(project), capture_output=True)
    err = proc.stderr.decode("utf-8", errors="replace").strip()
    out = proc.stdout.decode("utf-8", errors="replace").strip()
    if proc.returncode != expect:
        # 工具常把结论打在 stdout（如 review-pair 的 RESULT: FAIL）：两路都取，别只报 stderr
        lines = [ln for ln in (err or out).splitlines() if ln.strip()]
        detail = lines[-1].strip() if lines else "（无输出）"
        return FAIL, f"rc={proc.returncode} 期望 {expect}: {detail[:200]}"
    return PASS, f"rc={expect}"


def _find_summary(project: Path, step: dict):
    for item in step.get("outputs") or []:
        rel = str(item.get("path", ""))
        if rel.endswith("summary.json"):
            return _resolve(project, rel)
    guess = project / "analysis" / "steps" / str(step.get("id", "")) / "summary.json"
    return guess if guess.is_file() else None


def _load_summary(path: Path | None) -> dict | None:
    if path is None or not path.is_file():
        return None
    data = json.loads(_read_strict(path))
    return data if isinstance(data, dict) else None


def _assert_recompute(a: dict, project: Path):
    spec = a.get("recompute") or {}
    step_id = spec.get("step_id")
    keys = spec.get("keys") or []
    tolerance = float(spec.get("tolerance", 1e-9))
    if not step_id or not keys:
        raise FormError("recompute 断言缺 step_id/keys")
    am = project / "analysis" / "manifest.json"
    if not am.is_file():
        return FAIL, "analysis/manifest.json 不存在"
    manifest = json.loads(_read_strict(am))
    step = next((s for s in manifest.get("steps", []) if s.get("id") == step_id), None)
    if step is None:
        return FAIL, f"manifest 中无 step {step_id}"
    if not step.get("recomputable", False):
        return FAIL, f"step {step_id} recomputable=false，不得当 direct-data"
    summary = _find_summary(project, step)
    before = _load_summary(summary)
    if before is None:
        return FAIL, f"step {step_id} 重跑前无 summary.json，无法建立复算基线"
    missing_before = [k for k in keys if k not in before or before[k] in (None, "", [], {})]
    if missing_before:
        return FAIL, f"重跑前 summary 缺键/为空: {', '.join(missing_before)}"
    run = step.get("run")
    if not run:
        return FAIL, f"step {step_id} 无 run，无法复算"
    proc = subprocess.run(run, shell=True, cwd=str(project), capture_output=True)
    if proc.returncode != 0:
        err = proc.stderr.decode("utf-8", errors="replace").strip()
        return FAIL, f"重跑失败 rc={proc.returncode}: {err[:200]}"
    after = _load_summary(summary)
    if after is None:
        return FAIL, f"step {step_id} 重跑后未产出 summary.json"
    mismatch = []
    for k in keys:
        if k not in after or after[k] in (None, "", [], {}):
            mismatch.append(f"{k}=缺失")
            continue
        old, new = before[k], after[k]
        both_num = (
            isinstance(old, (int, float)) and not isinstance(old, bool)
            and isinstance(new, (int, float)) and not isinstance(new, bool)
        )
        if both_num:
            if not math.isclose(float(old), float(new), rel_tol=tolerance,
                                abs_tol=tolerance):
                mismatch.append(f"{k}: {old} -> {new}")
        elif old != new:
            mismatch.append(f"{k}: {old!r} -> {new!r}")
    if mismatch:
        return FAIL, f"复算不一致（tolerance={tolerance}）: {', '.join(mismatch[:5])}"
    return PASS, f"复算一致（{len(keys)} 键，tolerance={tolerance}）"


def _md_table(path: Path) -> tuple[list[str], list[dict]]:
    """解析**第一张** Markdown 表：返回 (表头, 行字典)；无表头即形态错。

    只取第一张表：遇到表外内容即停。此前不设边界，会把后面的表格行也按首表表头解析——
    实测 4 行里 3 行是别的表的污染数据，直接导致 `count_distinct` 的 min_rows 被喂饱
    （防凑数判据反而被凑数）、`trace` 的 claim 行被无关表格污染。
    检测到文件里还有表时打提示：不静默，也不擅自替用户挑表。
    """
    lines = _read_strict(path).splitlines()
    header: list[str] | None = None
    rows: list[dict] = []
    for idx, line in enumerate(lines):
        s = line.strip()
        if not s.startswith("|"):
            if header is not None:
                if any(rest.strip().startswith("|") for rest in lines[idx:]):
                    print(f"  [提示] {path.name} 含多张表：仅第一张参与判定"
                          f"（目标表请置于文件首个表格）")
                break
            continue
        cells = [c.strip() for c in s.strip("|").split("|")]
        if not cells:
            continue
        if header is None:
            header = cells
            continue
        if all(c and set(c) <= set("-: ") and "-" in c for c in cells):
            continue
        rows.append(dict(zip(header, cells)))
    if header is None:
        raise FormError(f"{path} 不是 Markdown 表")
    return header, rows


def _row_get(row: dict, *names: str) -> str:
    for name in names:
        if name in row:
            return str(row[name]).strip()
    return ""


def _claim_ids(project: Path) -> set[str] | None:
    path = project / "20-lit" / "20-claims-map.md"
    if not path.is_file():
        return None
    _, rows = _md_table(path)
    ids = set()
    for row in rows:
        cid = _row_get(row, "claim_id", "claim", "主张")
        if CLAIM_ID_RE.fullmatch(cid):
            ids.add(cid)
    return ids


def _ref_ids(project: Path) -> set[str] | None:
    path = project / "20-lit" / "22-refs.json"
    if not path.is_file():
        return None
    data = json.loads(_read_strict(path))
    items = data if isinstance(data, list) else data.get("refs", [])
    ids = set()
    for item in items:
        if not isinstance(item, dict):
            continue
        for key in ("id", "citekey", "key", "doi"):
            if item.get(key):
                ids.add(str(item[key]))
                break
    return ids


def _manifest_steps(project: Path) -> dict[str, dict] | None:
    path = project / "analysis" / "manifest.json"
    if not path.is_file():
        return None
    data = json.loads(_read_strict(path))
    return {
        str(step["id"]): step
        for step in data.get("steps", [])
        if isinstance(step, dict) and step.get("id")
    }


def _assert_trace(a: dict, project: Path):
    spec = a.get("trace") or {}
    matrix_rel = spec.get("matrix")
    allow = int(spec.get("allow_orphans", 0))
    require_ext = bool(spec.get("require_external_disclosed", True))
    if not matrix_rel:
        raise FormError("trace 断言缺 matrix")
    p = _resolve(project, matrix_rel)
    if not p.is_file():
        return FAIL, f"追溯矩阵不存在: {matrix_rel}"
    header, rows = _md_table(p)
    if not any(h in header for h in ("claim_id", "claim", "主张")):
        raise FormError("trace 矩阵缺 claim_id 列")
    claim_ids_matrix: set[str] = set()
    refs_used: set[str] = set()
    step_cells: list[str] = []
    external_bad: list[str] = []
    refuted_bad: list[str] = []
    stale: list[str] = []
    orphan_rows: list[str] = []      # 矩阵里承认「claim 未落到正文」的行
    for row in rows:
        cid = _row_get(row, "claim_id", "claim", "主张")
        if cid:
            claim_ids_matrix.add(cid)
        evidence = _row_get(row, "证据", "evidence")
        refs_used.update(REFS_TOKEN_RE.findall(evidence))
        step_cell = _row_get(row, "分析 step", "分析step", "step")
        if step_cell:
            step_cells.append(step_cell)
        status = _row_get(row, "状态", "status").lower()
        if status == "stale":
            stale.append(cid or "?")
        if status == "orphan":
            orphan_rows.append(cid or "?")
        if require_ext and evidence.lower().startswith("external:"):
            level = _row_get(row, "判据级别", "级别", "level").lower()
            boundary = _row_get(row, "边界", "boundary").lower()
            if (level != "exploratory"
                    and "limitation" not in boundary
                    and "限制" not in boundary
                    and status != "downgraded"):
                external_bad.append(cid or "?")
    if stale:
        return FAIL, f"矩阵含 stale 行: {', '.join(stale[:5])}"
    claims = _claim_ids(project)
    if claims is None:
        return FAIL, "20-lit/20-claims-map.md 不存在，无法判孤儿 claim"
    refs = _ref_ids(project)
    if refs is None:
        return FAIL, "20-lit/22-refs.json 不存在，无法判孤儿引用"
    steps = _manifest_steps(project)
    if steps is None:
        return FAIL, "analysis/manifest.json 不存在，无法判孤儿产物"
    orphan_claims = sorted(claims - claim_ids_matrix)
    orphan_refs = sorted(refs - refs_used)
    used_steps = {sid for sid in steps if any(sid in cell for cell in step_cells)}
    orphan_products = sorted(set(steps) - used_steps)
    for sid, step in steps.items():
        if step.get("outcome") == "refuted" and not step.get("superseded_by"):
            if any(sid in cell for cell in step_cells):
                refuted_bad.append(sid)
    if external_bad:
        return FAIL, f"external 证据未披露: {', '.join(external_bad[:5])}"
    if refuted_bad:
        return FAIL, f"refuted step 仍被引用: {', '.join(refuted_bad[:5])}"
    orphan_total = (len(orphan_claims) + len(orphan_refs) + len(orphan_products)
                    + len(orphan_rows))
    if orphan_total > allow:
        detail = []
        if orphan_claims:
            detail.append(f"claim={','.join(orphan_claims[:3])}")
        if orphan_refs:
            detail.append(f"ref={','.join(orphan_refs[:3])}")
        if orphan_products:
            detail.append(f"product={','.join(orphan_products[:3])}")
        if orphan_rows:
            detail.append(f"未落位={','.join(orphan_rows[:3])}")
        return FAIL, f"孤儿 {orphan_total} > 允许 {allow}（{'；'.join(detail)}）"
    return PASS, f"孤儿 0（claim/ref/product），external 已披露"


def _assert_count_distinct(a: dict, project: Path):
    """表格「指定列去重数」判据：报告规范对照表防复制凑数。

    能力边界（别指望它包办）：只拦机械凑数——同一行或同一句话复制 N 遍；
    内容是否真的对应该条规范，机检做不到，归评审环 L2 层。
    文件缺失或不成表 → FAIL（不得因缺文件而 PASS）；
    表头对不上 → 形态错（表头由模板固化，对不上即契约漂移）。
    """
    spec = a.get("count_distinct") or {}
    unknown = sorted(set(spec) - {"path", "column", "min_rows", "distinct_min", "exclude"})
    if unknown:
        raise FormError(f"count_distinct 含未知键 {unknown}")
    rel = spec.get("path")
    column = spec.get("column")
    if not rel or not column:
        raise FormError("count_distinct 断言缺 path/column")
    min_rows = spec.get("min_rows")
    distinct_min = spec.get("distinct_min")
    if min_rows is None and distinct_min is None:
        raise FormError("count_distinct 须至少给 min_rows 或 distinct_min")
    for name, val in (("min_rows", min_rows), ("distinct_min", distinct_min)):
        if val is not None and (isinstance(val, bool) or not isinstance(val, int) or val < 0):
            raise FormError(f"count_distinct 的 {name} 须是非负整数（实得 {val!r}）")
    exclude = {str(x).strip().casefold() for x in (spec.get("exclude") or [])}
    p = _resolve(project, rel)
    _require_file(p)
    if not p.is_file() or p.stat().st_size == 0:
        return FAIL, f"对照表缺失或为空: {rel}"
    try:
        header, rows = _md_table(p)
    except FormError:
        return FAIL, f"{rel} 未按 Markdown 表填写（无法逐条核对）"
    if column not in header:
        raise FormError(f"{rel} 表头无「{column}」列（实际表头 {header}）")
    if min_rows is not None and len(rows) < min_rows:
        return FAIL, f"对照表 {len(rows)} 行 < 下限 {min_rows}（条目未逐条覆盖）"
    values = []
    for row in rows:
        v = str(row.get(column, "")).strip()
        if not v or v.casefold() in exclude:
            continue
        values.append(v)
    distinct = len(set(values))
    if distinct_min is not None and distinct < distinct_min:
        top = Counter(values).most_common(3)
        dup = "；".join(f"「{k}」×{n}" for k, n in top) or "（无有效值）"
        return FAIL, (f"「{column}」去重 {distinct} < 下限 {distinct_min}"
                      f"（重复最多：{dup}）")
    return PASS, f"{len(rows)} 行，「{column}」去重 {distinct}"


_CHECKERS = {
    "files": _assert_files,
    "json_files": _assert_json_files,
    "globs": _assert_globs,
    "absent_paths": _assert_absent,
    "run": _assert_run,
    "recompute": _assert_recompute,
    "trace": _assert_trace,
    "count_distinct": _assert_count_distinct,
}

# 导出给守卫做白名单一致性比对：verify 认得的类型 == 生成器能发射的类型。
# 两份名单历史上分散在三处（本文件 _CHECKERS、gen-worklist-track.ASSERTION_TYPES、
# 40-profiles.ASSERTION_TYPES），加类型漏改一处就会出现「生成了但判不了」或静默死代码。
# 故这里写成**字面量**（守卫用 ast 静态读），并在下面用运行期校验钉死它与 _CHECKERS 一致。
ASSERTION_TYPES = frozenset({"files", "json_files", "globs", "absent_paths",
                             "run", "recompute", "trace", "count_distinct"})

if ASSERTION_TYPES != frozenset(_CHECKERS):
    raise RuntimeError(
        "ASSERTION_TYPES 与 _CHECKERS 键不一致："
        f"{sorted(ASSERTION_TYPES ^ frozenset(_CHECKERS))}（改了 _CHECKERS 就要同步本节）")


def run_assertion(a: dict, project: Path):
    checker = _CHECKERS.get(a.get("type"))
    if checker is None:
        raise FormError(f"未知断言类型: {a.get('type')}")
    return checker(a, project)


def _analysis_fingerprint(project: Path):
    """当前 analysis/manifest.json 的指纹；缺失或坏即 None（只用于过期提示，不参与判定）。"""
    p = project / "analysis" / "manifest.json"
    if not p.is_file():
        return None
    try:
        data = json.loads(_read_strict(p))
    except (FormError, json.JSONDecodeError):
        return None
    steps = [s for s in (data.get("steps") or []) if isinstance(s, dict)]
    payload = [[str(s.get("id")), str(s.get("source_hash")), str(s.get("outcome"))]
               for s in sorted(steps, key=lambda x: str(x.get("id")))]
    return "sha256:" + hashlib.sha256(
        json.dumps(payload, ensure_ascii=False).encode("utf-8")).hexdigest()


def _stale_note(manifest: dict, project: Path) -> None:
    """F-4：工单生成后 manifest 变了（新增 step / 回填 outcome）→ recompute 断言已过期。"""
    recorded = manifest.get("manifest_fingerprint")
    if not recorded:
        return
    current = _analysis_fingerprint(project)
    if current is None:
        print("  [提示] analysis/manifest.json 缺失：本工单的 recompute 断言无源可依")
        return
    if current != recorded:
        print(f"  [提示] 工单已过期：manifest 指纹 {current[7:19]}… ≠ 工单记录 "
              f"{str(recorded)[7:19]}…（新增 step 或回填 outcome 后须重跑 "
              f"gen-worklist-track.py）")


# 只在「前置是否已完成」上做判定，不触发子进程/复算/矩阵扫描
STRUCTURAL_TYPES = frozenset({"files", "json_files", "globs", "absent_paths"})


def _dep_status(manifest: dict, dep_id: str, project: Path) -> tuple:
    """F-6：前置任务是否完成（只看结构化断言）。返回 (done, 说明)。"""
    dep = next((t for t in manifest.get("tasks", []) if t.get("task") == dep_id), None)
    if dep is None:
        return False, f"前置 {dep_id} 不在判据清单（生成器应已拦住，检查手改）"
    asserts = [a for a in (dep.get("assertions") or []) if a.get("type") in STRUCTURAL_TYPES]
    if not asserts:
        return False, f"前置 {dep_id} 无结构化断言，无法判定是否完成"
    for a in asserts:
        try:
            verdict, msg = run_assertion(a, project)
        except FormError as exc:
            return False, f"前置 {dep_id} 形态错：{exc}"
        if verdict != PASS:
            return False, f"前置 {dep_id} 未完成（{a.get('id') or a.get('type')}：{msg}）"
    return True, ""


def verify_task(project: Path, task_id: str) -> int:
    try:
        manifest = load_manifest(project)
    except FormError as exc:
        print(f"[形态错] {exc}")
        return RC_ERROR
    entry = next((t for t in manifest.get("tasks", []) if t.get("task") == task_id), None)
    if entry is None:
        print(f"[形态错] manifest 中无 {task_id}")
        return RC_ERROR
    assertions = entry.get("assertions") or []
    if not assertions:
        print(f"[形态错] {task_id} 断言为空（禁止静默 PASS）")
        return RC_ERROR
    try:
        waivers = load_waivers(project)
    except FormError as exc:
        # 形态错必须 rc=2：此前这行在 try 之外，waiver 表形态不符会抛 traceback 退成 rc=1，
        # 把"台账不合规"伪装成"断言失败"。
        print(f"[形态错] {exc}")
        return RC_ERROR
    print(f"[verify] {task_id}")
    _stale_note(manifest, project)
    blocked = []
    for dep in entry.get("depends_on") or []:
        done, note = _dep_status(manifest, str(dep), project)
        if not done:
            blocked.append(str(dep))
            print(f"  [blocked] {note}")
    failed = 0
    total = 0
    for a in assertions:
        aid = a.get("id") or a.get("type")
        total += 1
        try:
            verdict, msg = run_assertion(a, project)
        except FormError as exc:
            print(f"  [形态错] {aid} {exc}")
            return RC_ERROR
        except Exception as exc:  # noqa: BLE001
            verdict, msg = FAIL, f"内部错误 {exc}"
        if verdict == FAIL and aid in waivers:
            if a.get("type") in CRITICAL_TYPES:
                print(f"  [形态错] {aid} 属 CRITICAL 断言，不可豁免"
                      f"（waiver {waivers[aid]}）")
                return RC_ERROR
            verdict, msg = WAIVED, f"{msg}（waiver {waivers[aid]}）"
        if verdict == FAIL:
            failed += 1
        print(f"  [{verdict}] {aid} ({a.get('type')}) {msg}")
    if failed:
        print(f"RESULT: FAIL ({failed}/{total} 未通过)")
        return RC_FAIL
    if blocked:
        # 前置未完成即「被阻塞」：本任务断言即便全过，也不得算完成（F-6）
        print(f"RESULT: BLOCKED (前置未完成：{', '.join(blocked)})")
        return RC_FAIL
    print(f"RESULT: PASS ({total}/{total})")
    return RC_PASS


def list_tasks(project: Path) -> int:
    try:
        manifest = load_manifest(project)
    except FormError as exc:
        print(f"[形态错] {exc}")
        return RC_ERROR
    for t in manifest.get("tasks", []):
        print(f"{t.get('task')}\t{len(t.get('assertions', []))} 断言\t{t.get('description', '')}")
    return RC_PASS


def selftest() -> int:
    tmp = Path(tempfile.mkdtemp(prefix="ptk-verify-"))
    try:
        (tmp / "tools").mkdir()
        (tmp / "a.txt").write_text("ok", encoding="utf-8")
        (tmp / "b.json").write_text(json.dumps({"items": [1]}), encoding="utf-8")
        (tmp / "c.json").write_text(json.dumps({"other": 1}), encoding="utf-8")
        (tmp / "adir").mkdir()
        manifest = {
            "schema": 2,
            "tasks": [
                {"task": "task-pass", "assertions": [
                    {"type": "files", "id": "A1", "paths": ["a.txt"]},
                    {"type": "json_files", "id": "A2", "paths": ["b.json"], "keys": ["items"]},
                ]},
                {"task": "task-fail", "assertions": [
                    {"type": "files", "id": "B1", "paths": ["missing.txt"]},
                ]},
                {"task": "task-keys", "assertions": [
                    {"type": "json_files", "id": "C1", "paths": ["c.json"], "keys": ["items"]},
                ]},
                {"task": "task-dir", "assertions": [
                    {"type": "files", "id": "D1", "paths": ["adir"]},
                ]},
                {"task": "task-empty", "assertions": []},
            ],
        }
        (tmp / "tools" / "verify-manifest.json").write_text(
            json.dumps(manifest, ensure_ascii=False), encoding="utf-8"
        )
        cases = [
            ("task-pass", RC_PASS),
            ("task-fail", RC_FAIL),
            ("task-keys", RC_FAIL),
            ("task-dir", RC_ERROR),
            ("task-empty", RC_ERROR),
            ("task-nope", RC_ERROR),
        ]
        ok = True
        for tid, want in cases:
            with contextlib.redirect_stdout(io.StringIO()):
                got = verify_task(tmp, tid)
            if got != want:
                ok = False
            print(f"  [{'ok' if got == want else 'BAD'}] {tid}: rc={got} (期望 {want})")
        bad = {"schema": 1, "tasks": [
            {"task": "task-pass", "assertions": [{"type": "files", "paths": ["a.txt"]}]}]}
        (tmp / "tools" / "verify-manifest.json").write_text(
            json.dumps(bad, ensure_ascii=False), encoding="utf-8"
        )
        with contextlib.redirect_stdout(io.StringIO()):
            got = verify_task(tmp, "task-pass")
        if got != RC_ERROR:
            ok = False
        print(f"  [{'ok' if got == RC_ERROR else 'BAD'}] schema=1 被拒: rc={got} (期望 {RC_ERROR})")
        print("SELFTEST:", "PASS" if ok else "FAIL")
        return RC_PASS if ok else RC_FAIL
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        prog="verify.py",
        description="PaperToolkit 机检判据件：python tools/verify.py task-<id>",
    )
    parser.add_argument("task", nargs="?")
    parser.add_argument("--project", default=".")
    parser.add_argument("--list", action="store_true")
    parser.add_argument("--selftest", action="store_true")
    args = parser.parse_args(argv)
    if args.selftest:
        return selftest()
    project = Path(args.project).resolve()
    if args.list:
        return list_tasks(project)
    if not args.task:
        print("用法: python tools/verify.py task-<id> [--project DIR]", file=sys.stderr)
        return RC_ERROR
    return verify_task(project, args.task)


if __name__ == "__main__":
    sys.exit(main())