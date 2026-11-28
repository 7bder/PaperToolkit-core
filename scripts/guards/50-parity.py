#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""scripts/guards/50-parity.py — 口径一致性守卫（D-21）

**为什么需要它**：同一个概念在两个文件里各写一遍，两边都按自己的规则"正确"，
只有放一起才看得出分歧。这类分歧已经产生过 6 类缺陷：

| # | 分歧 | 后果 |
|---|---|---|
| N-1 | 围栏集合（`***` 算不算 fence） | 其间内容整段免检 → 假绿 |
| N-2 | claim id 字符集 | 生成器丢行 / 判据判孤儿，两边都说自己对 |
| N-3 | `refs:` citekey 字符集 | 中文 id 永远判孤儿 |
| N-4 | 多表解析（只读第一张？混着读？） | 行数可被别的表喂饱 → 防凑数判据失效 |
| N-5 | 发布面真源（MANIFEST.in vs 硬编码清单） | 白名单说发布、安装器不 vend |
| N-6 | 断言类型白名单（三份） | 生成了判不了 / 判得了永不发射 |

它们**都不会自己暴露**：不报错、不告警，只是安静地让判据软一档。

用法：
    python scripts/guards/50-parity.py            # 检查真实仓
    python scripts/guards/50-parity.py --selftest # 自测（提取器 + 比较器反向控制）

退出码：0 一致 / 1 有分歧
"""
from __future__ import annotations

import argparse
import ast
import importlib.util
import sys
import tempfile
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.dont_write_bytecode = True

ROOT = Path(__file__).resolve().parents[2]
TOOLS = ROOT / "tools"
ADAPTERS = ROOT / "adapters"
GUARDS = ROOT / "scripts" / "guards"


def _load(path: Path, name: str):
    """按文件路径导入模块（tools/ 下多为连字符命名，不能 import 语句加载）。"""
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"无法加载 {path}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _ast_value(path: Path, name: str):
    """取模块级字面量（不执行模块，用于纯常量比对）。"""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    for node in tree.body:
        if isinstance(node, ast.Assign):
            targets, value = node.targets, node.value
        elif isinstance(node, ast.AnnAssign) and node.value is not None:
            targets, value = [node.target], node.value
        else:
            continue
        if not any(isinstance(t, ast.Name) and t.id == name for t in targets):
            continue
        if isinstance(value, ast.Call) and isinstance(value.func, ast.Name) \
                and value.func.id in {"frozenset", "set", "tuple", "list"} and value.args:
            value = value.args[0]
        try:
            return ast.literal_eval(value)
        except (ValueError, SyntaxError) as exc:
            raise RuntimeError(f"{path.name} 的 {name} 不是字面量") from exc
    raise RuntimeError(f"{path.name} 找不到 {name}")


def _diff(label: str, a, b) -> list:
    """比较两个值，返回人类可读的差异（空列表 = 一致）。"""
    if a == b:
        return []
    if isinstance(a, (set, frozenset)) or isinstance(b, (set, frozenset)):
        sa, sb = set(a), set(b)
        only_a, only_b = sorted(sa - sb), sorted(sb - sa)
        return [f"{label}: 两边不一致，A 独有 {only_a}，B 独有 {only_b}"]
    return [f"{label}: 两边不一致，A={a!r} B={b!r}"]


def check() -> tuple:
    """跑 N-1..N-6，返回 (findings, notes)。"""
    findings, notes = [], []

    cc = _load(TOOLS / "consistency-check.py", "cc_check")
    ts = _load(ADAPTERS / "typeset-latex.py", "ts_latex")

    # N-1 围栏集合：`***` 在 CommonMark 是 thematic break，不能当 fence
    findings += _diff("N-1 FENCE_MARKS（consistency vs typeset）",
                      cc.FENCE_MARKS, ts.FENCE_MARKS)
    notes.append(f"N-1 围栏集合 {cc.FENCE_MARKS}")

    vf = _load(TOOLS / "verify.py", "vf_check")
    tb = _load(TOOLS / "trace-build.py", "tb_check")

    # N-2 / N-3 正则口径（比较 pattern 字符串；字符集必须一致，词边界属用法）
    findings += _diff("N-2 CLAIM_ID_RE", vf.CLAIM_ID_RE.pattern, tb.CLAIM_ID_RE.pattern)
    findings += _diff("N-3 REFS_TOKEN_RE", vf.REFS_TOKEN_RE.pattern,
                      tb.REFS_TOKEN_RE.pattern)
    notes.append(f"N-2 claim 字符集 {vf.CLAIM_ID_RE.pattern}")
    notes.append(f"N-3 refs 字符集 {vf.REFS_TOKEN_RE.pattern}")

    # N-4 多表解析：两边都不得把第二张表算进来（一边截断、一边硬失败都算"不算进来"）
    rp = _load(TOOLS / "review-pair.py", "rp_check")
    tmp = Path(tempfile.mkdtemp(prefix="ptk-parity-"))
    try:
        fixture = tmp / "two-tables.md"
        fixture.write_text(
            "| 条目 | 状态 |\n|---|---|\n| 1 | yes |\n\n中间文字\n\n"
            "| 别的 | 列 |\n|---|---|\n| x | y |\n| z | w |\n", encoding="utf-8")
        _, v_rows = vf._md_table(fixture)
        if len(v_rows) != 1:
            findings.append(f"N-4 verify._md_table 读到了第二张表的数据：{len(v_rows)} 行（应 1 行）")
        try:
            r_rows = rp.read_table(fixture, ["条目", "状态"])
            if len(r_rows) != 1:
                findings.append(
                    f"N-4 review-pair.read_table 读到了第二张表：{len(r_rows)} 行（应 1 行）")
            else:
                notes.append("N-4 多表解析：verify 截断 / review-pair 截断")
        except Exception as exc:                       # noqa: BLE001
            if "只读第一张表" not in str(exc):
                findings.append(f"N-4 review-pair.read_table 异常但原因不明：{exc}")
            else:
                notes.append("N-4 多表解析：verify 截断 / review-pair 硬失败（均不采信第二张表）")
    finally:
        import shutil
        shutil.rmtree(tmp, ignore_errors=True)

    # N-5 发布面真源：MANIFEST.in 声明的东西必须真的进发布面
    inst = _load(ROOT / "install.py", "inst_check")
    try:
        single, dirs = inst.manifest_specs()
        released = set(inst.release_files())
        for rel in single:
            if rel not in released:
                findings.append(f"N-5 MANIFEST include {rel} 未进发布面（声明了却不复制）")
        for d in dirs:
            if not any(k.startswith(d + "/") for k in released):
                findings.append(f"N-5 MANIFEST recursive-include {d}/ 没有任何文件进发布面")
        notes.append(f"N-5 发布面 {len(released)} 个文件（来源 MANIFEST.in）")
    except SystemExit as exc:
        findings.append(f"N-5 MANIFEST.in 无法解析：{exc}")

    # N-6 断言类型白名单三份一致
    v_types = set(vf.ASSERTION_TYPES)
    g_types = set(_ast_value(ADAPTERS / "gen-worklist-track.py", "ASSERTION_TYPES"))
    p_types = set(_ast_value(GUARDS / "40-profiles.py", "ASSERTION_TYPES"))
    findings += _diff("N-6 ASSERTION_TYPES（verify vs 生成器）", v_types, g_types)
    findings += _diff("N-6 ASSERTION_TYPES（verify vs 40-profiles）", v_types, p_types)
    notes.append(f"N-6 断言类型 {len(v_types)} 类")

    return findings, notes


def selftest() -> int:
    """自测：提取器能取到真实常量，比较器能发现差异、相等时不误报。"""
    fails = []

    def chk(name, got, want):
        if got != want:
            fails.append(name)
            print(f"  FAIL {name}: got {got!r} want {want!r}")
        else:
            print(f"  OK   {name}")

    try:
        fm = _ast_value(TOOLS / "consistency-check.py", "FENCE_MARKS")
        chk("能提取 FENCE_MARKS", isinstance(fm, tuple) and "```" in fm, True)
        chk("`***` 不在围栏集合里", "***" in fm, False)
    except RuntimeError as exc:
        fails.append("提取 FENCE_MARKS")
        print(f"  FAIL 提取 FENCE_MARKS: {exc}")

    chk("相等 → 无差异", _diff("X", ("a", "b"), ("a", "b")), [])
    chk("集合多一项 → 报差异", bool(_diff("X", {"a"}, {"a", "b"})), True)
    chk("元组多一项 → 报差异", bool(_diff("X", ("a",), ("a", "b"))), True)
    chk("正则 pattern 不同 → 报差异",
        bool(_diff("X", r"C-[0-9]+", r"C-[A-Za-z0-9-]+")), True)

    print("SELFTEST:", "PASS" if not fails else "FAIL")
    return 0 if not fails else 1


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="50-parity.py",
                                 description="口径一致性守卫：同一概念的多份实现必须相等")
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args(argv)
    if args.selftest:
        return selftest()

    findings, notes = check()
    for n in notes:
        print(f"  [info] {n}")
    for f in findings:
        print(f"  [FAIL] {f}")
    if findings:
        print(f"RESULT: FAIL（{len(findings)} 项口径分歧）")
        return 1
    print("RESULT: PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
