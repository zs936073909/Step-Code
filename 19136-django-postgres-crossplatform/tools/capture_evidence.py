#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""一键复跑证据：初始 workspace / 参考解 A / 参考解 B 各跑一遍判分器，报告落到 evidence/。

用法：python tools/capture_evidence.py --python /tmp/benchvenv/bin/python \
        --pg-dsn postgresql://postgres:bench_local_pw_2026@127.0.0.1:5432/postgres
"""
import argparse, json, shutil, subprocess, sys, tempfile
from pathlib import Path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--python", default=sys.executable)
    ap.add_argument("--pg-dsn", required=True)
    a = ap.parse_args()
    root = Path(__file__).resolve().parent.parent
    ev = root / "evidence"
    ev.mkdir(exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix="ev19136_"))
    plan = [("initial", None, "verify_initial.json"), ("solution_a", "03_reference_solution_a", "verify_solution_a.json"),
            ("solution_b", "03_reference_solution_b", "verify_solution_b.json")]
    summary = {}
    for name, sol, out in plan:
        ws = work / name
        shutil.copytree(root / "02_initial_workspace", ws)
        if sol:
            r = subprocess.run([sys.executable, str(root / "tools" / "apply_solution.py"), str(root / sol), str(ws)], capture_output=True, text=True)
            assert r.returncode == 0, r.stderr[-400:]
        rep = ev / out
        subprocess.run([a.python, str(root / "04_verifier" / "verify.py"), "--workspace", str(ws), "--report", str(rep),
                        "--python", a.python, "--pg-dsn", a.pg_dsn], capture_output=True, text=True, timeout=420)
        d = json.loads(rep.read_text(encoding="utf-8"))
        summary[name] = {"passed": d.get("passed"), "total": d.get("total"), "failed_ids": d.get("failed_ids", []), "exit_code": d.get("exit_code")}
        print(f"{name}: {d.get('passed')}/{d.get('total')} failed={d.get('failed_ids')}")
    (ev / "run_summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    main()
