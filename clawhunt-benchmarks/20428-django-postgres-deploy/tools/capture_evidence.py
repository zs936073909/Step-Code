#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""一键复现完整验证矩阵并落盘原始 JSON、stdout/stderr 日志与汇总（调用 render_report.py 统一汇总）。"""
import json
import os
import platform
import subprocess
import sys
from pathlib import Path

PACK = Path(__file__).resolve().parent.parent
EV = PACK / "evidence"


def run_suite(py, ws, name, pg_dsn):
    rep = EV / f"{name}.json"
    log = EV / f"{name}.log"
    cmd = [py, str(PACK / "04_verifier/verify.py"), "--workspace", str(ws), "--report", str(rep), "--python", py, "--pg-dsn", pg_dsn]
    with open(log, "w", encoding="utf-8") as lf:
        p = subprocess.run(cmd, stdout=lf, stderr=subprocess.STDOUT)
    data = json.loads(rep.read_text(encoding="utf-8")) if rep.exists() else {"summary": {"all_passed": False, "passed_count": 0, "total_count": 16, "failed_test_ids": ["HARNESS_ERROR"]}}
    return p.returncode, data


def main():
    EV.mkdir(parents=True, exist_ok=True)
    py = sys.executable
    pg_dsn = os.environ.get("VERIFIER_PG_DSN") or "postgresql://postgres:postgres@127.0.0.1:5432/postgres"

    r_a, a = run_suite(py, PACK / "03_reference_solution_a", "verifier_solution_a", pg_dsn)
    print("A done", r_a, a.get("summary"), flush=True)
    r_b, b = run_suite(py, PACK / "03_reference_solution_b", "verifier_solution_b", pg_dsn)
    print("B done", r_b, b.get("summary"), flush=True)
    r_i, ini = run_suite(py, PACK / "02_initial_workspace", "initial_workspace_fails", pg_dsn)
    print("Initial done", r_i, ini.get("summary"), flush=True)

    mut_cmd = [py, str(PACK / "tools/run_mutation_suite.py"), "--python", py, "--pg-dsn", pg_dsn, "--evidence-dir", str(EV / "mutations")]
    mut_p = subprocess.run(mut_cmd, capture_output=True, text=True)
    (EV / "mutations_run.log").write_text(mut_p.stdout + "\n" + mut_p.stderr, encoding="utf-8")

    pg_ver = ""
    try:
        import psycopg2
        c = psycopg2.connect(pg_dsn)
        cur = c.cursor(); cur.execute("SELECT version()"); pg_ver = cur.fetchone()[0]; c.close()
    except Exception as e:
        pg_ver = str(e)

    (EV / "environment.txt").write_text(
        f"OS: {platform.platform()}\nMachine: {platform.machine()}\nPython (harness): {platform.python_version()} ({py})\n"
        f"PostgreSQL: {pg_ver}\nVerifier PG DSN (without credentials): {pg_dsn.split('@')[-1]}\n"
        "Note: local disposable synthetic test password is 'synthetic_local_pw_001' (non-secret, intentionally leaked by unfixed initial app in T09 evidence).\n",
        encoding="utf-8",
    )

    # 统一由 render_report.py 根据落盘真实 JSON 生成汇总矩阵/JSON/HTML/SVG，避免重复逻辑不一致
    rr = subprocess.run([py, str(PACK / "tools/render_report.py")], capture_output=True, text=True)
    print(rr.stdout, rr.stderr, flush=True)
    summary_json = json.loads((EV / "evidence_summary.json").read_text(encoding="utf-8"))
    sys.exit(0 if summary_json["overall_success"] else 1)


if __name__ == "__main__":
    main()
