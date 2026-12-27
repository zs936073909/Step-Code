#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把参考解覆盖到初始 workspace 副本上，生成候选工程目录（演示 AC4 与参考解一致性）。"""
import argparse
import shutil
from pathlib import Path

ap = argparse.ArgumentParser()
ap.add_argument("--solution", choices=["a", "b"], required=True)
ap.add_argument("--output", required=True)
ap.add_argument("--pack-root", default=str(Path(__file__).resolve().parent.parent))
args = ap.parse_args()
pack = Path(args.pack_root).resolve()
out = Path(args.output).resolve()
shutil.rmtree(out, ignore_errors=True)
shutil.copytree(pack / "02_initial_workspace", out, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
src = pack / ("03_reference_solution_a" if args.solution == "a" else "03_reference_solution_b")
for item in src.rglob("*"):
    if item.is_file() and "__pycache__" not in str(item) and not item.name.endswith(".pyc") and item.name != "SOLUTION_NOTES.md":
        rel = item.relative_to(src)
        dst = out / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(item, dst)
print(f"Applied solution {args.solution.upper()} over initial workspace -> {out}")
