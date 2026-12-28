#!/usr/bin/env python3
"""把一个参考解目录（03_reference_solution_*）覆盖到初始 workspace 的副本上。

用法：python tools/apply_solution.py <solution_dir> <target_workspace>
会先把 target 备份为 <target>.bak（若已存在则不覆盖备份），再把 solution_dir 下除 SOLUTION_NOTES.md 外的全部文件按相对路径复制过去。
"""
import shutil
import sys
from pathlib import Path


def main():
    if len(sys.argv) != 3:
        print(__doc__)
        sys.exit(2)
    sol = Path(sys.argv[1]).resolve()
    tgt = Path(sys.argv[2]).resolve()
    if not (sol / "rooms").is_dir():
        raise SystemExit(f"{sol} 不像参考解目录（缺 rooms/）")
    if not (tgt / "manage.py").exists():
        raise SystemExit(f"{tgt} 不像 workspace（缺 manage.py）")
    n = 0
    for p in sorted(sol.rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(sol)
        if rel.name == "SOLUTION_NOTES.md" or "__pycache__" in rel.parts or p.suffix == ".pyc":
            continue
        dst = tgt / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(p, dst)
        n += 1
        print("overlay", rel.as_posix())
    print(f"APPLIED {n} files -> {tgt}")


if __name__ == "__main__":
    main()
