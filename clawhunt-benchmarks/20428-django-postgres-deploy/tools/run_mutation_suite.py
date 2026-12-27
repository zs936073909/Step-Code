#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
变异测试工具：从参考解 A 生成 4 个「局部错误但看似合理」的变异体，逐一运行独立黑盒判分器。
验证 AC4：不完整实现与规避实现必须被 verifier 拦截（非零退出码），且精确命中其破坏点的测试项失败。
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

MUTANTS = [
    {"key": "M1_cached_readiness", "desc": "就绪探针引入 60s 模块级缓存且只查 SELECT 1（不核对迁移状态）", "expected_failed_ids": ["T03"]},
    {"key": "M2_utc_day_bounds", "desc": "日结报表用 UTC 零点替代门店本地时区零点（跨时区与 DST 全错）", "expected_failed_ids": ["T07"]},
    {"key": "M3_partial_redaction", "desc": "日志只脱敏 Bearer Token，遗漏 URL 密码、password/token 键值与手机号", "expected_failed_ids": ["T09"]},
    {"key": "M4_no_overlap_constraint", "desc": "迁移中去掉员工档期排他约束（仅靠非原子应用层检查防超订）", "expected_failed_ids": ["T11"]},
]


def _sub_once(text, old, new):
    assert old in text, f"patch anchor not found: {old[:70]}"
    return text.replace(old, new, 1)


def build_mutant(src_a: Path, out_dir: Path, key: str):
    shutil.copytree(src_a, out_dir, ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "verifier_report*"))
    if key == "M1_cached_readiness":
        hp = out_dir / "shopdeploy/health.py"
        s = hp.read_text(encoding="utf-8")
        s = s.replace("import logging\n", "import logging\nimport time\n_CACHE = {'ts': 0.0, 'payload': None}\n", 1)
        new_fn = '''def ready(request):
    now = time.time()
    if _CACHE['payload'] is not None and now - _CACHE['ts'] < 60.0:
        return JsonResponse(_CACHE['payload'], status=200)
    try:
        with connection.cursor() as cur:
            cur.execute("SELECT 1")
        payload = {"status": "ready", "checks": {"database": True, "migrations": True}}
        _CACHE['ts'], _CACHE['payload'] = now, payload
        return JsonResponse(payload, status=200)
    except Exception:
        payload = {"status": "unready", "checks": {"database": False, "migrations": False}}
        return JsonResponse(payload, status=503)
'''
        hp.write_text(s[:s.index("def ready(request):")] + new_fn, encoding="utf-8")
    elif key == "M2_utc_day_bounds":
        sp = out_dir / "bookings/services.py"
        sp.write_text(_sub_once(sp.read_text(encoding="utf-8"), "tz = ZoneInfo(store.timezone)", "tz = dt_timezone.utc"), encoding="utf-8")
    elif key == "M3_partial_redaction":
        lp = out_dir / "bookings/logging_filter.py"
        s = lp.read_text(encoding="utf-8")
        start = s.index("RULES = [")
        end = s.index("]\n", start) + 2
        new_rules = 'RULES = [\n    (re.compile(r"(?i)(bearer\\s+)[A-Za-z0-9._\\-+/=]{3,}"), r"\\1***REDACTED***"),\n]\n'
        lp.write_text(s[:start] + new_rules + s[end:], encoding="utf-8")
    elif key == "M4_no_overlap_constraint":
        mp = out_dir / "bookings/migrations/0003_refund_and_overlap_v1.py"
        s = mp.read_text(encoding="utf-8")
        idx = s.index("        migrations.AddConstraint(")
        end = s.index("        ),\n", idx) + len("        ),\n")
        mp.write_text(s[:idx] + s[end:], encoding="utf-8")
        mp_model = out_dir / "bookings/models.py"
        ms = mp_model.read_text(encoding="utf-8")
        ms = ms.replace("from django.contrib.postgres.constraints import ExclusionConstraint\n", "")
        cstart = ms.index("    class Meta:\n        constraints = [")
        cend = ms.index("        ]\n", cstart) + len("        ]\n")
        mp_model.write_text(ms[:cstart] + ms[cend:], encoding="utf-8")
    else:
        raise ValueError(key)
    import ast
    for pyf in out_dir.rglob("*.py"):
        ast.parse(pyf.read_text(encoding="utf-8"))
    return out_dir


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pack-root", default=str(Path(__file__).resolve().parent.parent))
    ap.add_argument("--python", default=sys.executable)
    ap.add_argument("--pg-dsn", default=os.environ.get("VERIFIER_PG_DSN"))
    ap.add_argument("--evidence-dir", default=None)
    args = ap.parse_args()
    pack = Path(args.pack_root).resolve()
    ev = Path(args.evidence_dir or (pack / "evidence" / "mutations"))
    ev.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="clawhunt_mutants_"))
    out_rows = []
    for m in MUTANTS:
        wdir = build_mutant(pack / "03_reference_solution_a", tmp / m["key"], m["key"])
        rep = ev / f"{m['key']}.json"
        log = ev / f"{m['key']}.log"
        cmd = [args.python, str(pack / "04_verifier/verify.py"), "--workspace", str(wdir), "--report", str(rep), "--python", args.python]
        if args.pg_dsn:
            cmd += ["--pg-dsn", args.pg_dsn]
        with open(log, "w", encoding="utf-8") as lf:
            p = subprocess.run(cmd, stdout=lf, stderr=subprocess.STDOUT)
        data = json.loads(rep.read_text(encoding="utf-8")) if rep.exists() else {}
        failed_ids = (data.get("summary") or {}).get("failed_test_ids", [])
        rejected = (p.returncode != 0 and not (data.get("summary") or {}).get("all_passed", False))
        targeted_hit = all(t in failed_ids for t in m["expected_failed_ids"])
        row = {"mutant_key": m["key"], "description": m["desc"], "exit_code": p.returncode, "failed_test_ids": failed_ids, "expected_failed_ids": m["expected_failed_ids"], "rejected_by_verifier": rejected, "targeted_test_hit": targeted_hit}
        out_rows.append(row)
        print(f"[{m['key']}] exit={p.returncode} rejected={rejected} targeted_hit={targeted_hit} failed={failed_ids}", flush=True)
        shutil.rmtree(wdir, ignore_errors=True)
    shutil.rmtree(tmp, ignore_errors=True)
    all_ok = all(r["rejected_by_verifier"] and r["targeted_test_hit"] for r in out_rows)
    summary = {"all_mutants_rejected_and_targeted_hit": all_ok, "count": len(out_rows), "results": out_rows}
    (ev / "mutations_results.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    sys.exit(0 if all_ok else 1)


if __name__ == "__main__":
    main()
