#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""scripts/guards/40-profiles.py — 领域档守卫（M7b）

在技能仓根运行：
    python scripts/guards/40-profiles.py
    python scripts/guards/40-profiles.py --selftest

检查：
    P-1 每个 profile 能被解析（extends 无环、父档存在、id==文件名）
    P-2 每档 `assertion_floor` 非空且断言类型合法
    P-3 每档相对基类**至少有 1 处实质差异**（否则「加了等于没加」）
    P-4 `axes.reporting` / `fragments` 声明的碎片都在 static/manifest.yaml 登记
    P-5 每档能在空项目上生成工单（build_taskgraph 无异常）
    P-6 换档必须变产物：断言集或工单头（policies/fragments）至少一处不同

退出码：0 全绿 / 1 有红
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
GEN = ROOT / "adapters" / "gen-worklist-track.py"
ASSERTION_TYPES = {"files", "json_files", "globs", "absent_paths", "run", "recompute",
                   "trace", "count_distinct"}


def _load_gen():
    spec = importlib.util.spec_from_file_location("gen_worklist", GEN)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _profile_ids() -> list:
    return sorted(p.stem for p in (ROOT / "profiles").glob("*.yaml"))


def _fingerprints(mod, profile: dict, mode: dict, tasks: dict, fragments: dict,
                  project: Path) -> tuple:
    """把一档的产物压成两个可比指纹：断言集、工单头。"""
    graph, _ = mod.build_taskgraph(mode, profile, profile["id"], tasks, project,
                                   "2026-01-01", fragments)
    asserts = []
    for t in graph["tasks"]:
        for a in t["assertions"]:
            asserts.append([t["id"], a.get("id"), a.get("type"),
                            a.get("paths") or a.get("patterns") or a.get("recompute")
                            or a.get("trace")])
    header = [graph["policies"], graph["fragments"]]
    return json.dumps(asserts, sort_keys=True, ensure_ascii=False), \
        json.dumps(header, sort_keys=True, ensure_ascii=False), graph


def _diff_summary(base: dict, prof: dict) -> list:
    """相对基类的实质差异（只看会影响产物的键）。"""
    diffs = []
    if prof.get("assertion_floor") != base.get("assertion_floor"):
        diffs.append("assertion_floor")
    if prof.get("fragments") != base.get("fragments"):
        diffs.append("fragments")
    if prof.get("back_matter") != base.get("back_matter"):
        diffs.append("back_matter")
    if (prof.get("axes") or {}) != (base.get("axes") or {}):
        diffs.append("axes")
    bp, pp = base.get("evidence_policy") or {}, prof.get("evidence_policy") or {}
    changed = [k for k in pp if bp.get(k) != pp.get(k)]
    if changed:
        diffs.append("evidence_policy:" + ",".join(sorted(changed)))
    return diffs


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="40-profiles.py")
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args(argv)
    if args.selftest:
        return selftest()

    mod = _load_gen()
    problems, rows = [], []
    base = mod.load_profile(ROOT, "00-base-empirical")
    fragments = mod.load_fragments(ROOT)
    mode = mod._load_yaml(ROOT / "modes" / "data-first.yaml") or {}
    tasks = mod.load_tasks(ROOT)

    tmp = Path(tempfile.mkdtemp(prefix="ptk-profiles-"))
    try:
        project = tmp / "proj"
        project.mkdir()
        base_fp = None
        for pid in _profile_ids():
            try:
                prof = mod.load_profile(ROOT, pid)          # P-1
            except Exception as exc:                        # noqa: BLE001
                problems.append(f"P-1 {pid}: 解析失败（{exc}）")
                continue
            floor = prof.get("assertion_floor") or []
            if not floor:
                problems.append(f"P-2 {pid}: assertion_floor 为空")
            for a in floor:
                if a.get("type") not in ASSERTION_TYPES:
                    problems.append(f"P-2 {pid}: 断言类型非法 {a.get('type')!r}")
                if not a.get("id"):
                    a["id"] = "F1"                          # 与生成器一致：floor 由生成器编号
            declared = list((prof.get("axes") or {}).get("reporting") or []) \
                + list(prof.get("fragments") or [])
            for frag in declared:
                if frag not in fragments:                   # P-4
                    problems.append(f"P-4 {pid}: 碎片未在 static/manifest.yaml 登记：{frag}")
            diffs = _diff_summary(base, prof) if pid != base["id"] else ["（基类）"]
            if pid != base["id"] and not diffs:             # P-3
                problems.append(f"P-3 {pid}: 相对基类无任何差异（加了等于没加）")
            try:
                afp, hfp, graph = _fingerprints(mod, prof, mode, tasks, fragments, project)
            except Exception as exc:                        # noqa: BLE001
                problems.append(f"P-5 {pid}: 生成失败（{type(exc).__name__}: {exc}）")
                continue
            if pid == base["id"]:
                base_fp = (afp, hfp)
            elif base_fp and (afp, hfp) == base_fp:         # P-6
                problems.append(f"P-6 {pid}: 产物与基类完全相同（换档等于没换）")
            reps = (prof.get("axes") or {}).get("reporting") or []
            rows.append((pid, len(diffs), len(floor), len(graph["tasks"]),
                         sum(len(t["assertions"]) for t in graph["tasks"]),
                         ",".join(reps) or "-",
                         ",".join(prof.get("fragments") or []) or "-"))
    finally:
        import shutil
        shutil.rmtree(tmp, ignore_errors=True)

    print(f"{'profile':28s} {'差异':>4s} {'floor':>5s} {'任务':>4s} {'断言':>4s}  "
          f"{'reporting':22s} fragments")
    for r in rows:
        print(f"{r[0]:28s} {r[1]:4d} {r[2]:5d} {r[3]:4d} {r[4]:4d}  {r[5]:22s} {r[6]}")
    print(f"\n档数 {len(rows)} / 问题 {len(problems)}")
    for p in problems:
        print(f"  [FAIL] {p}")
    print("RESULT:", "PASS" if not problems else f"FAIL ({len(problems)})")
    return 0 if not problems else 1


def selftest() -> int:
    """反向控制：把差异抹平 / 篡改碎片后，守卫必须判红。"""
    fails = []

    def check(name, got, want):
        if got != want:
            fails.append(f"{name}: got {got!r} want {want!r}")
            print(f"  FAIL {name}: got {got!r} want {want!r}")
        else:
            print(f"  OK   {name}")

    mod = _load_gen()
    base_id = "00-base-empirical"
    base = mod.load_profile(ROOT, base_id)
    child_ids = sorted(p.stem for p in (ROOT / "profiles").glob("*.yaml")
                       if p.stem != base_id)
    if not child_ids:
        check("存在可用子档", False, True)
        return 1
    child_id = child_ids[0]
    prof = mod.load_profile(ROOT, child_id)
    check(f"差异识别：{child_id} 至少 3 处",
          len(_diff_summary(base, prof)) >= 3, True)
    check(f"差异识别：{child_id} 含 axes", "axes" in _diff_summary(base, prof), True)
    check("基类自比 → 无差异", _diff_summary(base, base), [])

    # 抹平差异的合成档：只剩 id → P-3 必红
    flat = dict(base, id="99-flat", extends=None)
    check("抹平差异 → 差异列表为空", _diff_summary(base, flat), [])

    # 环检测
    tmp = Path(tempfile.mkdtemp(prefix="ptk-prof-cycle-"))
    try:
        (tmp / "profiles").mkdir()
        (tmp / "static").mkdir()
        (tmp / "profiles" / "loop-a.yaml").write_text(
            "schema: 1\nid: loop-a\nextends: loop-b\n", encoding="utf-8")
        (tmp / "profiles" / "loop-b.yaml").write_text(
            "schema: 1\nid: loop-b\nextends: loop-a\n", encoding="utf-8")
        try:
            mod.load_profile(tmp, "loop-a")
            check("extends 成环 → 抛错", False, True)
        except Exception as exc:                            # noqa: BLE001
            check("extends 成环 → 抛错", "成环" in str(exc), True)
        (tmp / "profiles" / "orphan.yaml").write_text(
            "schema: 1\nid: orphan\nextends: nope\n", encoding="utf-8")
        try:
            mod.load_profile(tmp, "orphan")
            check("父档不存在 → 抛错", False, True)
        except Exception as exc:                            # noqa: BLE001
            check("父档不存在 → 抛错", "找不到 profile" in str(exc), True)
    finally:
        import shutil
        shutil.rmtree(tmp, ignore_errors=True)

    if fails:
        print(f"PROFILES-GUARD SELFTEST FAIL（{len(fails)} 项）")
        for f in fails:
            print("  - " + f)
        return 1
    print("PROFILES-GUARD SELFTEST PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
