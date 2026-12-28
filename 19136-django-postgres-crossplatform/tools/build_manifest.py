#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""重建 source_traceability.csv 与 package_manifest.json（逐文件 SHA-256）。

用法：python tools/build_manifest.py --root . [--out package_manifest.json]
排除：__pycache__/、*.pyc、package_manifest.json 自身。
"""
import argparse, csv, hashlib, json, time
from pathlib import Path

SKIP_DIRS = {"__pycache__", ".git", ".pytest_cache"}
SKIP_SUFFIX = {".pyc", ".pyo"}
CODE_SUFFIX = {".py", ".html", ".css", ".sh"}
DATA_SUFFIX = {".json", ".csv"}

ORIGIN = [
    ("01_task_spec/", "文档", "原创合成（工单对话形式）"),
    ("02_initial_workspace/", "初始工程代码", "原创合成（PC 单端基线）"),
    ("03_reference_solution_a/", "参考解 A 代码", "原创合成（排他约束 + base64 游标）"),
    ("03_reference_solution_b/", "参考解 B 代码", "原创合成（行锁 + HMAC 游标）"),
    ("04_verifier/", "判分脚本", "原创合成（独立黑盒）"),
    ("tools/", "辅助工具", "原创合成（应用参考解/证据/对账/变异/清单）"),
    ("evidence/", "实测证据", "本包脚本在本地真实运行生成的 JSON 报告"),
    ("README.md", "文档", "原创合成"),
    ("LICENSE", "许可", "MIT + CC0-1.0 声明"),
    ("LICENSE_AND_SOURCES.md", "许可", "原创合成"),
    ("THIRD_PARTY_NOTICES.md", "许可", "原创合成"),
    ("source_traceability.csv", "追溯表", "本脚本生成"),
]


def license_of(rel: str) -> str:
    if rel.endswith(".py") or rel.endswith(".html") or rel.endswith(".css") or rel.endswith(".sh"):
        return "MIT"
    return "CC0-1.0"


def origin_of(rel: str) -> str:
    for pre, cat, org in ORIGIN:
        if rel == pre or rel.startswith(pre):
            return f"{cat}|{org}"
    return "其他|原创合成"


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=str(Path(__file__).resolve().parent.parent))
    ap.add_argument("--out", default="")
    a = ap.parse_args()
    root = Path(a.root).resolve()
    files = []
    for p in sorted(root.rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(root).as_posix()
        if any(part in SKIP_DIRS for part in p.relative_to(root).parts):
            continue
        if p.suffix in SKIP_SUFFIX or rel == "package_manifest.json":
            continue
        files.append((rel, p))
    # source_traceability.csv
    with (root / "source_traceability.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["path", "category", "origin", "author", "license", "bytes", "sha256", "note"])
        for rel, p in files:
            cat, org = origin_of(rel).split("|", 1)
            note = ""
            if rel == "source_traceability.csv":
                note = "自引用：哈希在生成后写入，以 package_manifest.json 为准"
            elif rel == "LICENSE":
                note = "代码 MIT；文档数据 CC0-1.0"
            elif rel == "THIRD_PARTY_NOTICES.md":
                note = "仅声明依赖，不分发第三方源码"
            w.writerow([rel, cat, org, "张硕 / ClawHunt Agent zs-docs-helper (#19136)", license_of(rel), p.stat().st_size, sha256(p), note])
    entries = [{"path": rel, "bytes": p.stat().st_size, "sha256": sha256(p), "license": ("MIT" if rel == "LICENSE" else license_of(rel))} for rel, p in files]
    entries.sort(key=lambda e: e["path"])
    manifest = {
        "package": "clawhunt-19136-django-postgres-crossplatform",
        "order_id": 19136, "bid_id": 167500, "version": "1.0",
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "file_count": len(entries), "total_bytes": sum(e["bytes"] for e in entries),
        "licenses": {"code": "MIT", "docs_and_synthetic_data": "CC0-1.0"},
        "notes": "生成器 tools/build_manifest.py；排除 __pycache__/*.pyc 与 package_manifest.json 自身；source_traceability.csv 的 sha256 为其生成时刻值",
        "files": entries,
    }
    out = Path(a.out) if a.out else root / "package_manifest.json"
    out.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"manifest: {len(entries)} files, {manifest['total_bytes']} bytes → {out}")


if __name__ == "__main__":
    main()
