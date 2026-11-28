#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""scripts/guards/30-verify-selftest.py — 判据基座自测（M1）

对 `tools/verify.py` 的 8 类断言做正反控制，并覆盖：
- 三份断言类型白名单（verify / 生成器 / profile 守卫）必须一致；
- count_distinct 的复制凑数、条目缺漏、表头漂移、文件缺失；
- schema 版本头、空断言、目录当文件、非 UTF-8、路径越界；
- recompute 的 tolerance 数值比对；
- trace 的孤儿 claim/ref/product、external 披露、refuted 硬 FAIL；
- waiver 的 CRITICAL 不可豁免。

用法：
    python scripts/guards/30-verify-selftest.py

退出码：0 全绿 / 1 有红
"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
VERIFY = ROOT / "tools" / "verify.py"


def run_verify(project: Path, task: str) -> int:
    return run_verify_out(project, task)[0]


def run_verify_out(project: Path, task: str) -> tuple:
    proc = subprocess.run(
        [sys.executable, "-X", "utf8", str(VERIFY), task, "--project", str(project)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    return proc.returncode, (proc.stdout or "") + (proc.stderr or "")


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def manifest(tasks: list[dict], schema: int = 2) -> dict:
    return {"schema": schema, "tasks": tasks}


def build_fixture(tmp: Path) -> dict:
    write(tmp / "a.txt", "ok\n")
    write(tmp / "b.json", json.dumps({"items": [1]}))
    write(tmp / "c.json", json.dumps({"other": 1}))
    (tmp / "adir").mkdir()
    (tmp / "bad.bin").write_bytes(b"\xff\xfe\x00")
    outside = tmp.parent / "ptk-outside.txt"
    write(outside, "outside\n")

    # count_distinct 正反 fixture：表头四列与 assets/reporting-checklist.template.md 一致
    head = "| 条目 | 状态 | 稿件定位 | 未满足修法 |\n|---|---|---|---|\n"
    write(tmp / "40-review" / "reporting-pass.md", head + "\n".join([
        "| 1 | yes | 引言 1 | — |",
        "| 2 | yes | 方法 2.1 | — |",
        "| 3 | yes | 方法 2.2 | — |",
        "| 4 | yes | 结果 3.1 | — |",
        "| 5 | partial | 讨论 4.1 | 补第 2 段 |",
        "| 6 | yes | 表 2 | — |",
    ]) + "\n")
    # 逐条复制同一句（含列入 exclude 的「全文」）：行数够、去重不足 → 必须红
    write(tmp / "40-review" / "reporting-dup.md", head + "\n".join(
        [f"| {i} | yes | 方法 2.1 | — |" for i in range(1, 7)]) + "\n")
    write(tmp / "40-review" / "reporting-copy-all.md", head + "\n".join(
        [f"| {i} | yes | 全文 | — |" for i in range(1, 7)]) + "\n")
    # 条目没填全：行数不足 → 必须红
    write(tmp / "40-review" / "reporting-short.md",
          head + "| 1 | yes | 引言 1 | — |\n| 2 | yes | 方法 2.1 | — |\n")
    # 表头被改名（契约漂移）→ 形态错，不能降级为 FAIL
    write(tmp / "40-review" / "reporting-nocol.md",
          "| 条目 | 状态 | 位置 | 未满足修法 |\n|---|---|---|---|\n| 1 | yes | 引言 1 | — |\n")
    # 批 A4 回归：同文件第二张表不得被按首表表头解析（否则 min_rows 可被别的表喂饱）
    write(tmp / "40-review" / "mixed.md",
          "| 条目 | 状态 |\n|---|---|\n| 1 | yes |\n\n中间说明文字\n\n"
          "| 别的 | 列 |\n|---|---|\n| x | y |\n| z | w |\n")

    step_dir = tmp / "analysis" / "steps" / "01-recompute"
    write(step_dir / "step.py", (
        "from pathlib import Path\n"
        "import json\n"
        "base = Path(__file__).resolve().parent\n"
        "mode = (base / 'mode.txt').read_text(encoding='utf-8').strip()\n"
        "value = 2.0 if mode == 'fail' else 1.0\n"
        "(base / 'summary.json').write_text(json.dumps({'value': value}), "
        "encoding='utf-8')\n"
    ))
    write(step_dir / "mode.txt", "pass")
    write(step_dir / "summary.json", json.dumps({"value": 1.0}))

    step = {
        "id": "01-recompute",
        "round": "feasibility",
        "hypothesis": "H1: value stable",
        "outcome": "confirmed",
        "superseded_by": None,
        "inputs": [{"path": "a.txt", "kind": "raw", "hash": "sha256:0"}],
        "outputs": [{"path": "analysis/steps/01-recompute/summary.json",
                     "kind": "data"}],
        "params": {"main": 1, "tested": [1, 2]},
        "summary_keys": ["value"],
        "claims": ["C-1"],
        "recomputable": True,
        "source_hash": "sha256:0",
        "run": f'"{sys.executable}" analysis/steps/01-recompute/step.py',
    }
    write(tmp / "analysis" / "manifest.json",
          json.dumps({"schema": 2, "steps": [step]}, ensure_ascii=False, indent=2))

    claims = """# claims

| claim_id | 陈述句 | 证据类型 | 证据门限 | needs | 边界 | 状态 |
|---|---|---|---|---|---|---|
| C-1 | X 与 Y 正相关 | 关联 | B | - | 样本内 | ok |
| C-2 | external 结果仅供参考 | 观察 | exploratory | - | Limitations | ok |
"""
    write(tmp / "20-lit" / "20-claims-map.md", claims)
    write(tmp / "20-lit" / "22-refs.json",
          json.dumps({"refs": [{"id": "R-1", "doi": "10.1/x"}]}))

    header = ("| claim_id | 正文位置 | 证据 | 分析 step | summary 键 | "
              "Fig./Table | 边界 | 判据级别 | 状态 |\n"
              "|---|---|---|---|---|---|---|---|---|\n")
    pass_matrix = header + (
        "| C-1 | 30-manuscript/sections/01-intro.md#L1 | refs:R-1 | "
        "01-recompute | value | - | 样本内 | A | ok |\n"
        "| C-2 | 30-manuscript/sections/01-intro.md#L2 | external:dataset | "
        "01-recompute | value | - | Limitations | exploratory | ok |\n"
    )
    orphan_matrix = header + (
        "| C-1 | 30-manuscript/sections/01-intro.md#L1 | refs:R-1 | "
        "01-recompute | value | - | 样本内 | A | ok |\n"
    )
    external_matrix = header + (
        "| C-1 | 30-manuscript/sections/01-intro.md#L1 | refs:R-1 | "
        "01-recompute | value | - | 样本内 | A | ok |\n"
        "| C-2 | 30-manuscript/sections/01-intro.md#L2 | external:dataset | "
        "01-recompute | value | - | 样本内 | A | ok |\n"
    )
    status_orphan_matrix = header + (
        "| C-1 | - | refs:R-1 | 01-recompute | value | - | 样本内 | A | orphan |\n"
        "| C-2 | 30-manuscript/sections/01-intro.md#L2 | external:dataset | "
        "01-recompute | value | - | Limitations | exploratory | ok |\n"
    )
    write(tmp / "30-manuscript" / "trace-pass.md", pass_matrix)
    write(tmp / "30-manuscript" / "trace-status-orphan.md", status_orphan_matrix)
    write(tmp / "30-manuscript" / "trace-orphan.md", orphan_matrix)
    write(tmp / "30-manuscript" / "trace-external.md", external_matrix)

    write(tmp / "00-admin" / "08-waivers.md", """# waivers

| 编号 | 断言 | 签发人 | 日期 | 理由 |
|---|---|---|---|---|
| W-1 | W1 | Chen Qi | 2026-11-27 | 非 CRITICAL 测试 |
| W-2 | W2 | Chen Qi | 2026-11-27 | CRITICAL 测试 |
""")

    # per_dir（F-7）：两个完整 step 目录 + 一个残缺 step 目录
    four = ("step.py", "step.md", "notebook.ipynb", "summary.json")
    for sid in ("01-a", "02-b"):
        for name in four:
            write(tmp / "pd-pass" / sid / name, f"{sid}/{name}\n")
    for name in four:
        write(tmp / "pd-bad" / "01-a" / name, f"01-a/{name}\n")
    for name in ("step.py", "step.md"):                    # 02-b 缺 notebook + summary
        write(tmp / "pd-bad" / "02-b" / name, f"02-b/{name}\n")
    for name in ("step.py", "step.md", "notebook.ipynb"):
        write(tmp / "pd-empty" / "01-a" / name, "x\n")
    write(tmp / "pd-empty" / "01-a" / "summary.json", "")   # 存在但为空

    pd_patterns = [f"pd-pass/*/{n}" for n in four]
    bad_patterns = [f"pd-bad/*/{n}" for n in four]
    empty_patterns = [f"pd-empty/*/{n}" for n in four]

    return {
        "step": step,
        "tasks": [
            {"task": "task-files-pass",
             "assertions": [{"type": "files", "id": "F1", "paths": ["a.txt"]}]},
            {"task": "task-files-fail",
             "assertions": [{"type": "files", "id": "F2", "paths": ["missing.txt"]}]},
            {"task": "task-json-pass",
             "assertions": [{"type": "json_files", "id": "J1",
                             "paths": ["b.json"], "keys": ["items"]}]},
            {"task": "task-json-fail",
             "assertions": [{"type": "json_files", "id": "J2",
                             "paths": ["c.json"], "keys": ["items"]}]},
            {"task": "task-glob-pass",
             "assertions": [{"type": "globs", "id": "G1",
                             "patterns": ["*.txt"], "min": 1}]},
            {"task": "task-glob-dir",
             "assertions": [{"type": "globs", "id": "G2",
                             "patterns": ["adir"], "min": 1}]},
            {"task": "task-glob-total-blind",
             "assertions": [{"type": "globs", "id": "G3",
                             "patterns": bad_patterns, "min": 4}]},
            {"task": "task-perdir-pass",
             "assertions": [{"type": "globs", "id": "G4",
                             "patterns": pd_patterns, "per_dir": True, "min": 2}]},
            {"task": "task-perdir-bad",
             "assertions": [{"type": "globs", "id": "G5",
                             "patterns": bad_patterns, "per_dir": True, "min": 1}]},
            {"task": "task-perdir-empty",
             "assertions": [{"type": "globs", "id": "G6",
                             "patterns": empty_patterns, "per_dir": True, "min": 1}]},
            {"task": "task-perdir-mindir",
             "assertions": [{"type": "globs", "id": "G7",
                             "patterns": pd_patterns, "per_dir": True, "min": 3}]},
            {"task": "task-perdir-mixed",
             "assertions": [{"type": "globs", "id": "G8", "per_dir": True,
                             "patterns": ["pd-pass/*/step.py", "pd-bad/*/step.md"]}]},
            {"task": "task-dep-ok",
             "depends_on": ["task-files-pass"],
             "assertions": [{"type": "files", "id": "P1", "paths": ["a.txt"]}]},
            {"task": "task-dep-blocked",
             "depends_on": ["task-files-fail"],
             "assertions": [{"type": "files", "id": "P2", "paths": ["a.txt"]}]},
            {"task": "task-absent-pass",
             "assertions": [{"type": "absent_paths", "id": "N1",
                             "paths": ["no-such"]}]},
            {"task": "task-absent-fail",
             "assertions": [{"type": "absent_paths", "id": "N2",
                             "paths": ["a.txt"]}]},
            {"task": "task-run-pass",
             "assertions": [{"type": "run", "id": "R1",
                             "cmd": [sys.executable, "-c", "print('ok')"]}]},
            {"task": "task-run-fail",
             "assertions": [{"type": "run", "id": "R2",
                             "cmd": [sys.executable, "-c",
                                     "raise SystemExit(3)"], "expect_rc": 0}]},
            {"task": "task-run-fail-stdout",
             "assertions": [{"type": "run", "id": "R3",
                             "cmd": [sys.executable, "-c",
                                     "print('RESULT: FAIL (1 项)'); raise SystemExit(3)"],
                             "expect_rc": 0}]},
            {"task": "task-traversal",
             "assertions": [{"type": "files", "id": "T1",
                             "paths": ["../ptk-outside.txt"]}]},
            {"task": "task-nonutf8",
             "assertions": [{"type": "json_files", "id": "U1",
                             "paths": ["bad.bin"]}]},
            {"task": "task-empty", "assertions": []},
            {"task": "task-recompute-pass",
             "assertions": [{"type": "recompute", "id": "C1",
                             "recompute": {"step_id": "01-recompute",
                                           "keys": ["value"],
                                           "tolerance": 1e-6}}]},
            {"task": "task-recompute-fail",
             "assertions": [{"type": "recompute", "id": "C2",
                             "recompute": {"step_id": "01-recompute",
                                           "keys": ["value"],
                                           "tolerance": 1e-6}}]},
            {"task": "task-trace-pass",
             "assertions": [{"type": "trace", "id": "X1",
                             "trace": {"matrix": "30-manuscript/trace-pass.md"}}]},
            {"task": "task-trace-orphan",
             "assertions": [{"type": "trace", "id": "X2",
                             "trace": {"matrix": "30-manuscript/trace-orphan.md"}}]},
            {"task": "task-trace-status-orphan",
             "assertions": [{"type": "trace", "id": "X5",
                             "trace": {"matrix": "30-manuscript/trace-status-orphan.md"}}]},
            {"task": "task-trace-external",
             "assertions": [{"type": "trace", "id": "X3",
                             "trace": {"matrix": "30-manuscript/trace-external.md"}}]},
            {"task": "task-trace-refuted",
             "assertions": [{"type": "trace", "id": "X4",
                             "trace": {"matrix": "30-manuscript/trace-pass.md"}}]},
            {"task": "task-waiver-noncritical",
             "assertions": [{"type": "files", "id": "W1",
                             "paths": ["missing-waived.txt"]}]},
            {"task": "task-waiver-critical",
             "assertions": [{"type": "run", "id": "W2",
                             "cmd": [sys.executable, "-c",
                                     "raise SystemExit(3)"]}]},
            {"task": "task-cd-pass",
             "assertions": [{"type": "count_distinct", "id": "CD1",
                             "count_distinct": {"path": "40-review/reporting-pass.md",
                                                "column": "稿件定位", "min_rows": 6,
                                                "distinct_min": 4, "exclude": ["全文"]}}]},
            {"task": "task-cd-dup",
             "assertions": [{"type": "count_distinct", "id": "CD2",
                             "count_distinct": {"path": "40-review/reporting-dup.md",
                                                "column": "稿件定位", "min_rows": 6,
                                                "distinct_min": 4, "exclude": ["全文"]}}]},
            {"task": "task-cd-copy-all",
             "assertions": [{"type": "count_distinct", "id": "CD3",
                             "count_distinct": {"path": "40-review/reporting-copy-all.md",
                                                "column": "稿件定位", "min_rows": 6,
                                                "distinct_min": 1, "exclude": ["全文"]}}]},
            {"task": "task-cd-short",
             "assertions": [{"type": "count_distinct", "id": "CD4",
                             "count_distinct": {"path": "40-review/reporting-short.md",
                                                "column": "稿件定位", "min_rows": 6}}]},
            {"task": "task-cd-nocol",
             "assertions": [{"type": "count_distinct", "id": "CD5",
                             "count_distinct": {"path": "40-review/reporting-nocol.md",
                                                "column": "稿件定位"}}]},
            {"task": "task-cd-missing",
             "assertions": [{"type": "count_distinct", "id": "CD6",
                             "count_distinct": {"path": "40-review/reporting-none.md",
                                                "column": "稿件定位", "distinct_min": 3}}]},
            {"task": "task-cd-badarg",
             "assertions": [{"type": "count_distinct", "id": "CD7",
                             "count_distinct": {"path": "40-review/reporting-pass.md",
                                                "column": "稿件定位", "min_rows": "6"}}]},
            {"task": "task-cd-multitable",
             "assertions": [{"type": "count_distinct", "id": "CD8",
                             "count_distinct": {"path": "40-review/mixed.md",
                                                "column": "条目", "min_rows": 2}}]},
        ],
    }


def literal_set(path: Path, name: str) -> set:
    """从源码取模块级字面量集合（ast 解析，不 import——避免执行副作用）。"""
    import ast as _ast
    tree = _ast.parse(path.read_text(encoding="utf-8"))
    for node in tree.body:
        if isinstance(node, _ast.Assign):
            targets, value = node.targets, node.value
        elif isinstance(node, _ast.AnnAssign) and node.value is not None:
            targets, value = [node.target], node.value
        else:
            continue
        if not any(isinstance(t, _ast.Name) and t.id == name for t in targets):
            continue
        if isinstance(value, _ast.Set):
            return {e.value for e in value.elts if isinstance(e, _ast.Constant)}
        if isinstance(value, _ast.Call) and isinstance(value.func, _ast.Name) \
                and value.func.id in {"frozenset", "set"} and value.args:
            arg = value.args[0]
            if isinstance(arg, (_ast.Set, _ast.List, _ast.Tuple)):
                return {e.value for e in arg.elts if isinstance(e, _ast.Constant)}
        raise AssertionError(f"{path.name} 的 {name} 不是字面量集合（守卫读不懂，先改成字面量）")
    raise AssertionError(f"{path.name} 找不到 {name}")


def check_assertion_types_parity() -> bool:
    """三份断言类型白名单必须完全一致（verify / 生成器 / profile 守卫）。

    漏改一处不会自己暴露：要么「生成了但判不了」（跑到才 rc=2），
    要么「判得了但永不发射」（死代码，没有测试会碰到）。所以静态比对。
    """
    sources = {
        "tools/verify.py": ROOT / "tools" / "verify.py",
        "adapters/gen-worklist-track.py": ROOT / "adapters" / "gen-worklist-track.py",
        "scripts/guards/40-profiles.py": ROOT / "scripts" / "guards" / "40-profiles.py",
    }
    try:
        found = {label: literal_set(p, "ASSERTION_TYPES") for label, p in sources.items()}
    except AssertionError as exc:
        print(f"  [BAD] 白名单一致性：{exc}")
        return False
    union = set().union(*found.values())
    ok = True
    for label, types in found.items():
        missing = sorted(union - types)
        if missing:
            ok = False
            print(f"  [BAD] {label} 缺 {missing}")
    if ok:
        print(f"  [ok] 三份白名单一致（{len(union)} 类：{', '.join(sorted(union))}）")
    return ok


def main() -> int:
    tmp = Path(tempfile.mkdtemp(prefix="ptk-verify-selftest-"))
    outside = tmp.parent / "ptk-outside.txt"
    ok = check_assertion_types_parity()
    try:
        fixture = build_fixture(tmp)
        write(tmp / "tools" / "verify-manifest.json",
              json.dumps(manifest(fixture["tasks"]), ensure_ascii=False, indent=2))

        cases = [
            ("task-files-pass", 0),
            ("task-files-fail", 1),
            ("task-json-pass", 0),
            ("task-json-fail", 1),
            ("task-glob-pass", 0),
            ("task-glob-dir", 1),
            ("task-glob-total-blind", 0),   # 旧语义：残缺目录也能凑够总数 → 必须能过（对照）
            ("task-perdir-pass", 0),
            ("task-perdir-bad", 1),         # 新语义：逐目录校验 → 必红
            ("task-perdir-empty", 1),
            ("task-perdir-mindir", 1),
            ("task-perdir-mixed", 2),
            ("task-dep-ok", 0),
            ("task-dep-blocked", 1),
            ("task-absent-pass", 0),
            ("task-absent-fail", 1),
            ("task-run-pass", 0),
            ("task-run-fail", 1),
            ("task-traversal", 2),
            ("task-nonutf8", 2),
            ("task-empty", 2),
            ("task-recompute-pass", 0),
            ("task-cd-pass", 0),
            ("task-cd-dup", 1),          # 同一句复制 6 遍：行数够、去重不足
            ("task-cd-copy-all", 1),     # 整列「全文」：被 exclude 剔除后无可计值
            ("task-cd-short", 1),        # 条目没填全：行数 < min_rows
            ("task-cd-nocol", 2),        # 表头被改名：形态错，不得降级为 FAIL
            ("task-cd-missing", 1),      # 文件不存在：不得因缺文件而 PASS
            ("task-cd-badarg", 2),       # min_rows 写成字符串：形态错
            ("task-cd-multitable", 1),   # 第二张表不得被算进来（修复前 4 行 → 假绿）
        ]
        for task, want in cases:
            got = run_verify(tmp, task)
            ok = ok and got == want
            print(f"  [{'ok' if got == want else 'BAD'}] {task}: rc={got} (期望 {want})")

        # recompute：改大数值后必须失败（证明 tolerance 真的在比对）
        write(tmp / "analysis" / "steps" / "01-recompute" / "mode.txt", "fail")
        write(tmp / "analysis" / "steps" / "01-recompute" / "summary.json",
              json.dumps({"value": 1.0}))
        got = run_verify(tmp, "task-recompute-fail")
        ok = ok and got == 1
        print(f"  [{'ok' if got == 1 else 'BAD'}] task-recompute-fail: rc={got} (期望 1)")

        # 恢复到可复算基线，供 trace 用例使用
        write(tmp / "analysis" / "steps" / "01-recompute" / "mode.txt", "pass")
        write(tmp / "analysis" / "steps" / "01-recompute" / "summary.json",
              json.dumps({"value": 1.0}))
        got = run_verify(tmp, "task-trace-pass")
        ok = ok and got == 0
        print(f"  [{'ok' if got == 0 else 'BAD'}] task-trace-pass: rc={got} (期望 0)")

        for task in ("task-trace-orphan", "task-trace-external", "task-trace-status-orphan"):
            got = run_verify(tmp, task)
            ok = ok and got == 1
            print(f"  [{'ok' if got == 1 else 'BAD'}] {task}: rc={got} (期望 1)")

        # refuted 且无 superseded_by、仍被矩阵引用 → 硬 FAIL
        refuted = dict(fixture["step"])
        refuted["outcome"] = "refuted"
        write(tmp / "analysis" / "manifest.json",
              json.dumps({"schema": 2, "steps": [refuted]}, ensure_ascii=False))
        got = run_verify(tmp, "task-trace-refuted")
        ok = ok and got == 1
        print(f"  [{'ok' if got == 1 else 'BAD'}] task-trace-refuted: rc={got} (期望 1)")
        write(tmp / "analysis" / "manifest.json",
              json.dumps({"schema": 2, "steps": [fixture["step"]]},
                         ensure_ascii=False))

        got = run_verify(tmp, "task-waiver-noncritical")
        ok = ok and got == 0
        print(f"  [{'ok' if got == 0 else 'BAD'}] task-waiver-noncritical: rc={got} (期望 0)")

        got = run_verify(tmp, "task-waiver-critical")
        ok = ok and got == 2
        print(f"  [{'ok' if got == 2 else 'BAD'}] task-waiver-critical: rc={got} (期望 2)")

        # 批 B3 回归：waiver 须 5 列（编号|断言|签发人|日期|理由）。
        # 修复前任意两列行即生效 → "waiver 签发"这道人闸门可被 agent 自己加行绕过。
        wpath = tmp / "00-admin" / "08-waivers.md"
        good_waiver = wpath.read_text(encoding="utf-8")
        wpath.write_text("| 编号 | 断言 | 理由 |\n|---|---|---|\n| W-1 | W1 | 少两列 |\n",
                         encoding="utf-8")
        got = run_verify(tmp, "task-waiver-noncritical")
        ok = ok and got == 2
        print(f"  [{'ok' if got == 2 else 'BAD'}] waiver 缺列 → rc=2: rc={got} (期望 2)")
        wpath.write_text("| 编号 | 断言 | 签发人 | 日期 | 理由 |\n|---|---|---|---|---|\n"
                         "| W-1 | W1 |  | 2026-11-28 | 签发人留空 |\n", encoding="utf-8")
        got = run_verify(tmp, "task-waiver-noncritical")
        ok = ok and got == 2
        print(f"  [{'ok' if got == 2 else 'BAD'}] waiver 签发人为空 → rc=2: rc={got} (期望 2)")
        wpath.write_text(good_waiver, encoding="utf-8")

        # run 断言失败时，工具的 stdout 结论行必须被带出来（否则只看到空原因）
        rc, out = run_verify_out(tmp, "task-run-fail-stdout")
        ok = ok and rc == 1 and "RESULT: FAIL" in out
        print(f"  [{'ok' if rc == 1 and 'RESULT: FAIL' in out else 'BAD'}] "
              f"run 失败带出 stdout 结论: rc={rc}")

        # F-6：前置未完成时须显式报 blocked，且不得算完成（rc=1）
        rc, out = run_verify_out(tmp, "task-dep-blocked")
        ok = ok and rc == 1 and "[blocked]" in out and "BLOCKED" in out
        print(f"  [{'ok' if rc == 1 and 'BLOCKED' in out else 'BAD'}] "
              f"task-dep-blocked 报 [blocked]+BLOCKED: rc={rc}")
        rc, out = run_verify_out(tmp, "task-dep-ok")
        ok = ok and rc == 0 and "blocked" not in out
        print(f"  [{'ok' if rc == 0 and 'blocked' not in out else 'BAD'}] "
              f"task-dep-ok 前置完成不误报: rc={rc}")

        # F-4：manifest 指纹与工单记录不一致 → 提示过期，但不改退出码
        write(tmp / "tools" / "verify-manifest.json", json.dumps(
            dict(manifest(fixture["tasks"]), manifest_fingerprint="sha256:" + "1" * 64),
            ensure_ascii=False))
        rc, out = run_verify_out(tmp, "task-files-pass")
        ok = ok and rc == 0 and "工单已过期" in out
        print(f"  [{'ok' if rc == 0 and '工单已过期' in out else 'BAD'}] "
              f"manifest 变更提示过期: rc={rc}")
        write(tmp / "tools" / "verify-manifest.json",
              json.dumps(manifest(fixture["tasks"]), ensure_ascii=False, indent=2))

        # schema 版本头：旧版本必须 rc=2
        write(tmp / "tools" / "verify-manifest.json",
              json.dumps(manifest(fixture["tasks"], schema=1), ensure_ascii=False))
        got = run_verify(tmp, "task-files-pass")
        ok = ok and got == 2
        print(f"  [{'ok' if got == 2 else 'BAD'}] schema=1 被拒: rc={got} (期望 2)")

        print("SELFTEST:", "PASS" if ok else "FAIL")
        return 0 if ok else 1
    finally:
        import shutil
        shutil.rmtree(tmp, ignore_errors=True)
        if outside.exists():
            outside.unlink()


if __name__ == "__main__":
    sys.exit(main())
