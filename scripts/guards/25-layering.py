#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""scripts/guards/25-layering.py — 分层违规机检（M1）

依赖方向（DESIGN §2.2）：
    L2 tools/   只依赖 L0 契约；不 import 引擎，不硬编码 L1 的 profiles/modes/static。
    L3 adapters/ 依赖 L0+L1；不 import 引擎，不 import L2 tools 的业务态。

用法：
    python scripts/guards/25-layering.py
    python scripts/guards/25-layering.py --selftest

退出码：0 全绿 / 1 有红
"""
from __future__ import annotations

import argparse
import ast
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TOOLS = ROOT / "tools"
ADAPTERS = ROOT / "adapters"

TOOL_FORBIDDEN_IMPORTS = {"orchd", "adapters", "profiles", "modes", "scripts"}
TOOL_FORBIDDEN_LITERALS = ("profiles/", "modes/", "static/")
ADAPTER_FORBIDDEN_IMPORTS = {"orchd", "tools"}


def imports_of(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8", errors="replace"))
    names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                names.add(alias.name.split(".")[0])
        elif isinstance(node, ast.ImportFrom) and node.module:
            names.add(node.module.split(".")[0])
    return names


def check_tree(root: Path) -> list[str]:
    problems: list[str] = []
    tools = root / "tools"
    adapters = root / "adapters"
    if tools.is_dir():
        for path in sorted(tools.glob("*.py")):
            rel = path.relative_to(root).as_posix()
            for name in imports_of(path) & TOOL_FORBIDDEN_IMPORTS:
                problems.append(f"{rel}: L2 不得 import {name}")
            text = path.read_text(encoding="utf-8", errors="replace")
            for literal in TOOL_FORBIDDEN_LITERALS:
                if literal in text:
                    problems.append(f"{rel}: L2 不得硬编码 L1 路径 {literal}")
    if adapters.is_dir():
        for path in sorted(adapters.glob("*.py")):
            rel = path.relative_to(root).as_posix()
            for name in imports_of(path) & ADAPTER_FORBIDDEN_IMPORTS:
                problems.append(f"{rel}: L3 不得 import {name}")
    return problems


def selftest() -> int:
    tmp = Path(tempfile.mkdtemp(prefix="ptk-layering-"))
    try:
        (tmp / "tools").mkdir()
        (tmp / "adapters").mkdir()
        (tmp / "tools" / "clean.py").write_text(
            "import json\n", encoding="utf-8")
        (tmp / "tools" / "bad_import.py").write_text(
            "import orchd\n", encoding="utf-8")
        (tmp / "tools" / "bad_literal.py").write_text(
            "PATH = 'profiles/10-x.yaml'\n", encoding="utf-8")
        (tmp / "adapters" / "bad_adapter.py").write_text(
            "import tools\n", encoding="utf-8")
        problems = check_tree(tmp)
        expect = 3
        ok = len(problems) == expect
        print(f"  [{'ok' if ok else 'BAD'}] layering selftest: "
              f"{len(problems)} problems (期望 {expect})")
        for p in problems:
            print(f"      - {p}")
        print("SELFTEST:", "PASS" if ok else "FAIL")
        return 0 if ok else 1
    finally:
        import shutil
        shutil.rmtree(tmp, ignore_errors=True)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--selftest", action="store_true")
    args = parser.parse_args()
    if args.selftest:
        return selftest()
    problems = check_tree(ROOT)
    if problems:
        for problem in problems:
            print(f"[FAIL] {problem}")
        print(f"RESULT: FAIL ({len(problems)})")
        return 1
    print("RESULT: PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
