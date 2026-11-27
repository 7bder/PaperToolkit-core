#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""install.py — PaperToolkit 安装 / 自检

把发布面 vendor 到论文仓（消费者），使论文仓自足、无需跨目录。

用法:
    python install.py --project <paper-dir>   # 装技能副本 + 判据件 + 反馈箱 + AGENTS.md
    python install.py --selftest              # 技能自检（verify --selftest + 守卫）
    python install.py --list                  # 列发布面

安装布局（论文仓内）:
    <paper>/skills/papertoolkit/   技能发布面副本（派生物，勿手改）
    <paper>/tools/verify.py        判据件（verify_command 约定位置）
    <paper>/00-admin/99-skill-feedback.md   回流收件箱
    <paper>/AGENTS.md              论文仓规则

退出码：0 成功 / 1 自检失败 / 2 用法错
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PKG_REL = Path("skills") / "papertoolkit"
META_NAME = ".install-meta.json"
SKIP_NAMES = {"__pycache__", META_NAME}
SKIP_SUFFIXES = (".pyc", ".pyo")
# 副本内会在运行时生成、不属于发布面的目录（gen-worklist-track 把 build/taskgraph.json
# 写在 skill_root/build/ 下，装到论文仓后就成了副本里的「多出文件」）
GENERATED_DIRS = {"build"}
RELEASE_DIRS = [
    "contracts", "profiles", "modes", "references", "static", "assets",
    "adapters", "tools", "scripts"
]
RELEASE_FILES = [
    "SKILL.md", "README.md", "VERSION", "MANIFEST.in", "CHANGELOG.md",
    "LICENSE"
]
SKELETON = [
    "00-admin", "10-data", "20-lit", "analysis", "figures", "30-manuscript",
    "40-review", "50-typeset", "60-submission", "raw"
]

FEEDBACK_TEMPLATE = """# 技能回流收件箱（SKILL FEEDBACK）

> 用途：在论文仓遇到技能问题时就地记一行，防丢，**不改本文件之外的技能副本**。
> 类别：缺陷 / 疑问 / 改进　状态：open / 已回流 / 已修复
> 真正修改只在技能仓 `C:\\VibeCoding\\skills\\V2-PaperToolkit` 发生。

| id | 日期 | 类别 | 现象 | 最小复现 | 期望 vs 实际 | 临时绕过 | 状态 |
|---|---|---|---|---|---|---|---|
| F-1 | YYYY-MM-DD | 缺陷 |  |  |  |  | open |
"""

AGENTS_TEMPLATE = """# 论文仓 AGENTS.md

## 目录边界（硬规则）
- **本仓（论文仓）= 干活的地方**：写论文、跑技能命令都在这里完成。
- **技能仓**：`C:\\VibeCoding\\skills\\V2-PaperToolkit` —— 只在那里**改工具**。
- **绝不手改** `skills/papertoolkit/`（技能副本是派生物，重装会覆盖）。

## 技能位置与常用命令
- 技能副本：`skills/papertoolkit/`
- 生成工单轨：`python skills/papertoolkit/adapters/gen-worklist-track.py --mode data-first --project .`
- 新建 step：`python skills/papertoolkit/adapters/new-step.py --id 01-clean --round feasibility --project . ...`
- 回填结局（自动重算指纹）：`python skills/papertoolkit/adapters/new-step.py --id 01-clean --set-outcome confirmed --project .`
- 输入换文件后重算哈希：`python skills/papertoolkit/adapters/new-step.py --rehash --project .`
- 清点资产：`python skills/papertoolkit/adapters/intake-scan.py --mode data-first --project .`
- 机检：`python tools/verify.py task-<id>` ；列任务：`python tools/verify.py --list`

## 工单新鲜度（硬规则）
- `tools/verify.py` 每次会比对 `analysis/manifest.json` 指纹；提示「工单已过期」= 必须重跑生成命令，
  否则 `recompute` 断言查的是旧 step 集合。
- 状态 `blocked` / `RESULT: BLOCKED` = 前置任务未完成，**不是**本任务做完了。

## 与开发仓（技能仓）交互
开发仓（唯一真源）：`C:\\VibeCoding\\skills\\V2-PaperToolkit`

1. **反馈（论文仓 → 开发仓）**：遇技能问题 → 记 `00-admin/99-skill-feedback.md` 一行（**必带最小复现 + 临时绕过**，先绕过别停，反馈不阻塞论文），并告知用户"有 N 条待回流"。
2. **处理（开发仓侧）**：用户在技能仓开 agent，读本仓该文件 → 逐条判定：缺陷 → 技能仓改 + `CHANGELOG` D-N；论文问题 → 就地关闭；回写状态「已回流」。
3. **同步（开发仓 → 论文仓）**：先核对副本是否过期，再重装：
   `python C:\\VibeCoding\\skills\\V2-PaperToolkit\\install.py --project . --check`
   （rc=0 一致 / rc=1 已过期或副本被改 / rc=2 未装或旧版无元数据）→ 需要时
   `python C:\\VibeCoding\\skills\\V2-PaperToolkit\\install.py --project .`
   （只覆盖 `skills/papertoolkit/`，**不动论文产物**）；重装后核对 `skills/papertoolkit/VERSION`，并跑 `python tools/verify.py --list` 确认可用。
4. **铁律**：本仓 agent **不直接改技能仓**；可读技能仓、可执行 install（显式、单向）。
"""


def list_release() -> int:
    print((ROOT / "MANIFEST.in").read_text(encoding="utf-8"))
    return 0


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _skip(path: Path) -> bool:
    return path.name in SKIP_NAMES or path.suffix in SKIP_SUFFIXES


def release_files() -> dict:
    """发布面清单：相对技能根的 posix 路径 → sha256（不含缓存与安装元数据）。"""
    files = {}
    for rel in RELEASE_FILES:
        p = ROOT / rel
        if p.is_file():
            files[p.relative_to(ROOT).as_posix()] = _sha256(p)
    for d in RELEASE_DIRS:
        base = ROOT / d
        if not base.is_dir():
            continue
        for p in sorted(base.rglob("*")):
            if p.is_file() and not _skip(p) and not any(q.name in SKIP_NAMES
                                                       for q in p.parents):
                files[p.relative_to(ROOT).as_posix()] = _sha256(p)
    return files


def _version() -> str:
    p = ROOT / "VERSION"
    return p.read_text(encoding="utf-8").strip() if p.is_file() else "unknown"


def vendor(project: Path) -> int:
    project.mkdir(parents=True, exist_ok=True)
    pkg = project / PKG_REL
    pkg.mkdir(parents=True, exist_ok=True)
    for rel in RELEASE_FILES:
        src = ROOT / rel
        if src.is_file():
            shutil.copy2(src, pkg / rel)
    for d in RELEASE_DIRS:
        src = ROOT / d
        if src.is_dir():
            shutil.copytree(src, pkg / d, dirs_exist_ok=True)
    print(f"[ok] 技能副本 → {pkg.relative_to(project).as_posix()}/（v{_version()}）")

    files = release_files()
    (pkg / META_NAME).write_text(json.dumps({
        "schema": 1,
        "version": _version(),
        "installed_at": datetime.date.today().isoformat(),
        "file_count": len(files),
        "files": files,
    }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"[ok] 安装元数据 → {META_NAME}（v{_version()}，{len(files)} 个文件；"
          f"`install.py --project . --check` 可核对是否过期）")

    (project / "tools").mkdir(exist_ok=True)
    shutil.copy2(ROOT / "tools" / "verify.py", project / "tools" / "verify.py")
    print("[ok] 判据件 → tools/verify.py")

    for d in SKELETON:
        (project / d).mkdir(exist_ok=True)

    fb = project / "00-admin" / "99-skill-feedback.md"
    if not fb.exists():
        fb.parent.mkdir(parents=True, exist_ok=True)
        fb.write_text(FEEDBACK_TEMPLATE, encoding="utf-8")
        print("[ok] 反馈箱 → 00-admin/99-skill-feedback.md")
    else:
        print("[skip] 反馈箱已存在，保留")

    agents = project / "AGENTS.md"
    if not agents.exists():
        agents.write_text(AGENTS_TEMPLATE, encoding="utf-8")
        print("[ok] 规则 → AGENTS.md")
    else:
        print("[skip] AGENTS.md 已存在，保留")
    return 0


def _installed_files(pkg: Path) -> dict:
    """副本目录里实际落盘的文件哈希（相对副本根）；运行时产物目录不计入。"""
    files = {}
    for p in sorted(pkg.rglob("*")):
        if not p.is_file() or _skip(p):
            continue
        rel = p.relative_to(pkg)
        if any(q.name in SKIP_NAMES or q.name in GENERATED_DIRS for q in rel.parents):
            continue
        files[rel.as_posix()] = _sha256(p)
    return files


def check(project: Path) -> int:
    """F-2：核对副本是否落后于技能仓（版本 + 逐文件哈希），不再「盲装」。

    三类漂移分开报，因为处置不同：
      - 副本被改/损坏（disk ≠ 安装时记录）→ 重装（副本是派生物，不存在「保留本地修改」）
      - 技能仓已更新（安装时记录 ≠ 当前源）→ 重装以取新版
      - 文件增减 → 同上
    """
    pkg = project / PKG_REL
    if not pkg.is_dir():
        print(f"[未安装] 找不到 {PKG_REL.as_posix()}/：先跑 install.py --project .",
              file=sys.stderr)
        return 2
    meta_path = pkg / META_NAME
    if not meta_path.is_file():
        print(f"[旧版安装] 缺 {PKG_REL.as_posix()}/{META_NAME}（装的时候还没有版本痕迹）："
              f"重装一次即可获得 --check 能力", file=sys.stderr)
        return 2
    try:
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        print(f"[旧版安装] {META_NAME} 读不了（{type(exc).__name__}）：重装", file=sys.stderr)
        return 2

    recorded, want, disk = (meta.get("files") or {}), release_files(), _installed_files(pkg)
    tampered = sorted(k for k in set(recorded) & set(disk) if recorded[k] != disk[k])
    stale = sorted(k for k in set(recorded) & set(want) if recorded[k] != want[k])
    missing = sorted(set(want) - set(disk))
    extra = sorted(set(disk) - set(want))
    print(f"[check] 副本：v{meta.get('version')}（装于 {meta.get('installed_at')}，"
          f"{len(disk)} 个文件）")
    print(f"[check] 技能仓：v{_version()}（{len(want)} 个文件）")

    drift = bool(tampered or stale or missing or extra)
    for label, items in (("副本被改动", tampered), ("技能仓已更新", stale),
                         ("技能仓有、副本缺", missing), ("副本多出", extra)):
        if items:
            shown = "、".join(items[:5]) + (f" 等 {len(items)} 个" if len(items) > 5 else "")
            print(f"[drift] {label}：{shown}")

    vt, src_vt = project / "tools" / "verify.py", ROOT / "tools" / "verify.py"
    if not vt.is_file():
        print("[drift] tools/verify.py 不存在（判据件缺失）")
        drift = True
    elif _sha256(vt) != _sha256(src_vt):
        print("[drift] tools/verify.py 与技能仓不一致")
        drift = True

    if drift:
        print("RESULT: DRIFT（重装：python install.py --project .）")
        return 1
    print("RESULT: OK（副本与技能仓一致，无需重装）")
    return 0


def selftest() -> int:
    ok = True
    vt = ROOT / "tools" / "verify.py"
    ok = ok and subprocess.run(
        [sys.executable, "-X", "utf8",
         str(vt), "--selftest"]).returncode == 0
    for guard in ("10-doc-refs.py", "40-profiles.py"):
        gd = ROOT / "scripts" / "guards" / guard
        ok = ok and subprocess.run([sys.executable, "-X", "utf8",
                                    str(gd)]).returncode == 0

    # F-2：安装 → 自检一致 → 篡改/删元数据必须判出
    import tempfile
    tmp = Path(tempfile.mkdtemp(prefix="ptk-install-"))
    try:
        proj = tmp / "paper"
        with _quiet():
            vendor(proj)
        ok = ok and _assert("未改动 → check rc=0", check(proj), 0)
        # 运行期产物（gen-worklist 写在 skill_root/build/）不算漂移
        gen = proj / PKG_REL / "build" / "taskgraph.json"
        gen.parent.mkdir(parents=True, exist_ok=True)
        gen.write_text("{}\n", encoding="utf-8")
        ok = ok and _assert("build/ 产物不算漂移", check(proj), 0)
        target = proj / PKG_REL / "tools" / "verify.py"
        target.write_text(target.read_text(encoding="utf-8") + "\n# tamper\n",
                          encoding="utf-8")
        ok = ok and _assert("副本被改 → check rc=1", check(proj), 1)
        (proj / PKG_REL / META_NAME).unlink()
        ok = ok and _assert("缺元数据 → check rc=2", check(proj), 2)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print("SELFTEST:", "PASS" if ok else "FAIL")
    return 0 if ok else 1


class _quiet:
    """自测里压掉 vendor 的进度输出（只看结论）。"""

    def __enter__(self):
        import contextlib
        import io
        self._buf = io.StringIO()
        self._ctx = contextlib.redirect_stdout(self._buf)
        self._ctx.__enter__()

    def __exit__(self, *exc):
        self._ctx.__exit__(*exc)
        return False


def _assert(name: str, got, want) -> bool:
    flag = got == want
    print(f"  [{'ok' if flag else 'BAD'}] {name}: rc={got}（期望 {want}）")
    return flag


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="install.py")
    ap.add_argument("--project")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--check", action="store_true",
                    help="核对已装副本与技能仓是否一致（版本 + 逐文件哈希）；rc=1 表示已过期")
    args = ap.parse_args(argv)
    if args.list:
        return list_release()
    if args.selftest:
        return selftest()
    if args.project:
        project = Path(args.project).resolve()
        return check(project) if args.check else vendor(project)
    print("用法: python install.py --project <dir> [--check] | --selftest | --list",
          file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
