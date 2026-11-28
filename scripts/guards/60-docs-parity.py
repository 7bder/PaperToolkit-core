#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""scripts/guards/60-docs-parity.py — 文档计数/版本/能力表 ↔ 磁盘

检查（发布面文档，不含 CHANGELOG/ROADMAP 历史）：
  G-1 契约数：README / SKILL / docs/00 / docs/20 ↔ contracts/ 实际文件数
  G-2 领域档数：README / SKILL ↔ profiles/*.yaml
  G-3 守卫数：README / docs/40 ↔ scripts/guards/*.py
  G-4 断言数：README / SKILL / docs/00 / assets/README ↔ verify-manifest enum
  G-5 docs 页数：README ↔ docs/*.md
  G-6 版本：README / docs/README ↔ VERSION
  G-7 SKILL 能力表：反引号里的仓内路径必须存在

退出码：0 全绿 / 1 有红
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DOCS = ROOT / "docs"
TOP_PREFIXES = (
    "contracts/", "profiles/", "modes/", "references/", "static/",
    "assets/", "adapters/", "tools/", "scripts/", "docs/",
    "SKILL.md", "README.md", "VERSION", "MANIFEST.in", "install.py",
    "CHANGELOG.md",
)


def _read(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


def _count(problems: list, rel: str, pattern: str, label: str, actual: int) -> None:
    m = re.search(pattern, _read(rel))
    if not m:
        problems.append(f"{rel} 未找到{label}")
        return
    got = int(m.group(1))
    if got != actual:
        problems.append(f"{rel} {label}={got}，磁盘={actual}")


def check_counts(problems: list) -> None:
    vm = json.loads((ROOT / "contracts" / "verify-manifest.schema.json")
                    .read_text(encoding="utf-8"))
    actual = {
        "contracts": len([p for p in (ROOT / "contracts").iterdir() if p.is_file()]),
        "profiles": len(list((ROOT / "profiles").glob("*.yaml"))),
        "guards": len(list((ROOT / "scripts" / "guards").glob("*.py"))),
        "assertions": len(vm["definitions"]["assertion"]["properties"]["type"]["enum"]),
        "docs": len(list(DOCS.glob("*.md"))),
    }
    _count(problems, "README.md", r"(\d+)\s*个契约", "契约数", actual["contracts"])
    _count(problems, "README.md", r"(\d+)\s*个领域档", "领域档数", actual["profiles"])
    _count(problems, "README.md", r"(\d+)\s*个守卫", "守卫数", actual["guards"])
    _count(problems, "README.md", r"(\d+)\s*类断言", "断言数", actual["assertions"])
    _count(problems, "README.md", r"docs/[^\n]*?（(\d+)\s*页）", "docs 页数",
           actual["docs"])
    _count(problems, "SKILL.md", r"contracts/[^\n]*?（(\d+)\s*件）", "契约数",
           actual["contracts"])
    _count(problems, "SKILL.md", r"profiles/\*\.yaml[^\n]*?（(\d+)\s*档", "领域档数",
           actual["profiles"])
    _count(problems, "SKILL.md", r"(\d+)\s*类断言", "断言数", actual["assertions"])
    _count(problems, "docs/00-what-is-this.md", r"contracts/`?\s*(\d+)\s*件", "契约数",
           actual["contracts"])
    _count(problems, "docs/00-what-is-this.md", r"(\d+)\s*类断言", "断言数",
           actual["assertions"])
    _count(problems, "docs/20-starting-points.md", r"contracts/`?\s*(\d+)\s*件", "契约数",
           actual["contracts"])
    _count(problems, "docs/40-commands.md", r"(\d+)\s*个守卫", "守卫数", actual["guards"])
    _count(problems, "assets/README.md", r"（(\d+)\s*类）", "断言数", actual["assertions"])


def check_version(problems: list) -> None:
    version = _read("VERSION").strip()
    for rel, pattern in (
        ("README.md", r"\*\*版本\*\*：`?([0-9]+\.[0-9]+\.[0-9]+)"),
        ("docs/README.md", r"版本：`?([0-9]+\.[0-9]+\.[0-9]+)"),
    ):
        m = re.search(pattern, _read(rel))
        if not m:
            problems.append(f"{rel} 未找到版本号")
        elif m.group(1) != version:
            problems.append(f"{rel} 版本={m.group(1)}，VERSION={version}")


def check_skill_paths(problems: list) -> None:
    text = _read("SKILL.md")
    seen = set()
    for m in re.finditer(r"`([^`]+)`", text):
        token = m.group(1).strip()
        if token in seen:
            continue
        seen.add(token)
        if not token.startswith(TOP_PREFIXES):
            continue
        if any(ch in token for ch in "*{}<>") or " " in token:
            continue
        if not (ROOT / token).exists():
            problems.append(f"SKILL.md 能力表路径不存在: {token}")


def main() -> int:
    problems: list = []
    check_counts(problems)
    check_version(problems)
    check_skill_paths(problems)
    if problems:
        for p in problems:
            print(f"[FAIL] {p}")
        print(f"RESULT: FAIL ({len(problems)})")
        return 1
    print("RESULT: PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
