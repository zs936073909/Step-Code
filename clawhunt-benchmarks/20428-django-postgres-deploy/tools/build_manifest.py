#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""生成或校验 package_manifest.json（SHA-256 与字节数，防交付重复与篡改）。--check 用于只读校验。"""
import hashlib
import json
import sys
from pathlib import Path

PACK = Path(__file__).resolve().parent.parent
MANIFEST = PACK / "package_manifest.json"


def compute():
    files = {}
    for p in sorted(PACK.rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(PACK).as_posix()
        if rel == "package_manifest.json" or "__pycache__" in rel or rel.endswith(".pyc"):
            continue
        b = p.read_bytes()
        files[rel] = {"size_bytes": len(b), "sha256": hashlib.sha256(b).hexdigest()}
    return {
        "package": "clawhunt-20428-b5-django-postgres-deploy",
        "order_id": 20428,
        "hash_algorithm": "sha256",
        "file_count": len(files),
        "note": "package_manifest.json 自身不计入哈希清单；__pycache__ 与 .pyc 运行产物不入包。",
        "files": files,
    }


if __name__ == "__main__":
    cur = compute()
    if "--check" in sys.argv:
        if not MANIFEST.exists():
            print("MANIFEST MISSING")
            sys.exit(1)
        old = json.loads(MANIFEST.read_text(encoding="utf-8"))
        if old != cur:
            missing = set(cur["files"]) - set(old.get("files", {}))
            extra = set(old.get("files", {})) - set(cur["files"])
            changed = [k for k in cur["files"] if k in old.get("files", {}) and cur["files"][k] != old["files"][k]]
            print(f"MANIFEST MISMATCH missing={sorted(missing)[:5]} extra={sorted(extra)[:5]} changed={changed[:8]}")
            sys.exit(1)
        print(f"MANIFEST OK ({cur['file_count']} files verified)")
        sys.exit(0)
    MANIFEST.write_text(json.dumps(cur, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"MANIFEST WRITTEN ({cur['file_count']} files)")
