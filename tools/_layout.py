#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tools/_layout.py — 论文项目布局的唯一代码入口

真源：`contracts/layout.yaml`。查找顺序：
  1. `<skill_root>/contracts/layout.yaml`（技能仓 tools/ 场景）
  2. `./layout.yaml`（论文项目 tools/ 的 vendored 副本，由 install.py 复制）
  3. 内置默认值（最后兜底，防止缺文件时静默跑错）

本模块只暴露**论文项目**路径；技能仓自身的领域路径由 L3 adapters 自行解析。
"""
from __future__ import annotations

from pathlib import Path

try:
    import yaml
except Exception:  # pyyaml 缺失时用内置默认值；verify.py 保持 stdlib 可运行
    yaml = None

_DEFAULT_PATHS = {
    "manifest": "analysis/manifest.json",
    "steps_dir": "analysis/steps",
    "plan": "analysis/plan-<round>.md",
    "summary": "summary.json",
    "notebook": "notebook.ipynb",
    "step_script": "step.py",
    "step_doc": "step.md",
    "out_dir": "out",
    "claims": "20-lit/20-claims-map.md",
    "refs": "20-lit/22-refs.json",
    "candidates": "20-lit/21-candidates.json",
    "trace_matrix": "20-lit/24-trace-matrix.md",
    "citation_audit": "20-lit/25-citation-audit.md",
    "fulltext": "20-lit/fulltext",
    "figures": "figures/figures.md",
    "sections": "30-manuscript/sections",
    "draft_order": "30-manuscript/30-draft-order.json",
    "full_manuscript": "30-manuscript/full-manuscript.md",
    "review_comments": "40-review/40-comments.md",
    "review_response": "40-review/41-response-to-review.md",
    "review_round_plan": "40-review/42-round-plan-r<N>-<date>.md",
    "review_summary": "40-review/43-round-summary.md",
    "review_raw": "40-review/raw",
    "typeset": "50-typeset/latex/main.tex",
    "submission": "60-submission",
    "adoption": "00-admin/06-adoption.md",
    "waivers": "00-admin/08-waivers.md",
    "verify_manifest": "tools/verify-manifest.json",
    "worklist": "tools/worklist-tasks.md",
    "taskgraph": "build/taskgraph.json",
}


def _candidates() -> list:
    here = Path(__file__).resolve()
    return [
        here.parent.parent / "contracts" / "layout.yaml",
        here.with_name("layout.yaml"),
    ]


def _load() -> dict:
    paths = dict(_DEFAULT_PATHS)
    if yaml is None:
        return paths
    for p in _candidates():
        if not p.is_file():
            continue
        try:
            data = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
        except Exception:
            continue
        if isinstance(data, dict) and isinstance(data.get("paths"), dict):
            paths.update({k: str(v) for k, v in data["paths"].items()})
        return paths
    return paths


PATHS = _load()


def path(key: str) -> str:
    if key not in PATHS:
        raise KeyError(f"layout.yaml 缺 paths.{key}")
    return PATHS[key]
