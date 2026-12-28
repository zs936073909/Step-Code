#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""变异体拦截回归：对参考解 A 注入 3 组缺陷（各 1–2 处），断言判分器能把它们抓出来。

用法：
  python tools/run_mutation_suite.py --root . --python /path/venv/bin/python \
      --pg-dsn postgresql://user:pass@127.0.0.1:5432/postgres --out evidence/mutation_results.json
每组：复制 02_initial_workspace → 覆盖 03_reference_solution_a → 打补丁 → 跑 04_verifier/verify.py，
要求 (1) 退出码 1（非全过、非环境崩）(2) 预期用例 id 全部出现在 failed_ids。
"""
import argparse, json, shutil, subprocess, sys, tempfile, time
from pathlib import Path

MUTATIONS = [
    {
        "id": "M1", "title": "去掉并发防线（删除排他约束迁移，双写重叠不再被拦）",
        "deletes": ["rooms/migrations/0002_reservation_excl_resv_seat_booked_overlap.py"],
        "edits": [], "expect_fail": ["B01", "B02"],
        "root_cause": "并发一致性：20 线程同单 / 12 线程交叠区间出现 >1 个 201，DB 行数 >1",
    },
    {
        "id": "M2", "title": "H5 端契约漂移（默认 page_size 10→20；zone_label 静音区→安静区）",
        "deletes": [],
        "edits": [
            ("rooms/adapters.py", 'ZONE_LABELS = {"quiet": "静音区", "discussion": "讨论区", "window": "窗边区"}',
             'ZONE_LABELS = {"quiet": "安静区", "discussion": "讨论区", "window": "窗边区"}'),
            ("rooms/views.py", 'DEFAULT_SIZE = {"pc": 20, "h5": 10, "miniapp": 20}',
             'DEFAULT_SIZE = {"pc": 20, "h5": 20, "miniapp": 20}'),
        ],
        "expect_fail": ["A02", "A03", "A07"],
        "root_cause": "H5 分页默认值与字段映射：Mobile UA 首屏 20 条、zone_label 与约定不符",
    },
    {
        "id": "M3", "title": "小程序端时间与游标退化（ISO 输出改为 UTC Z；非法 cursor 静默返回首页）",
        "deletes": [],
        "edits": [
            ("rooms/adapters.py", 'def iso8(dt):\n    return timezone.localtime(dt).strftime("%Y-%m-%dT%H:%M:%S+08:00")',
             'def iso8(dt):\n    from datetime import timezone as _tz\n    return dt.astimezone(_tz.utc).strftime("%Y-%m-%dT%H:%M:%SZ")'),
            ("rooms/adapters.py", '        raise ApiError("invalid_cursor", 400, "游标无效")', '        return ("", "", 0)'),
            ("rooms/adapters.py", '        raise ApiError("invalid_cursor", 400, "游标结构无效")', '        return ("", "", 0)'),
        ],
        "expect_fail": ["A10", "A11", "A12", "D04"],
        "root_cause": "小程序时区契约与游标健壮性：+08:00 偏移丢失、伪造游标被当成首页",
    },
]


def run(cmd, **kw):
    return subprocess.run(cmd, capture_output=True, text=True, **kw)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=str(Path(__file__).resolve().parent.parent))
    ap.add_argument("--python", default=sys.executable)
    ap.add_argument("--pg-dsn", default="")
    ap.add_argument("--out", default="")
    ap.add_argument("--only", default="")
    a = ap.parse_args()
    root = Path(a.root).resolve()
    work = Path(tempfile.mkdtemp(prefix="mut19136_"))
    results = []
    all_ok = True
    for m in MUTATIONS:
        if a.only and m["id"] not in a.only.split(","):
            continue
        ws = work / m["id"]
        shutil.copytree(root / "02_initial_workspace", ws)
        r = run([sys.executable, str(root / "tools" / "apply_solution.py"), str(root / "03_reference_solution_a"), str(ws)])
        if r.returncode != 0:
            raise SystemExit("apply_solution failed: " + r.stderr[-400:])
        for rel, old, new in m["edits"]:
            p = ws / rel
            s = p.read_text(encoding="utf-8")
            if old not in s:
                raise SystemExit(f"{m['id']} 补丁锚点未找到于 {rel}: {old[:60]!r}")
            p.write_text(s.replace(old, new, 1), encoding="utf-8")
        for rel in m.get("deletes", []):
            (ws / rel).unlink(missing_ok=True)
        rep = work / f"{m['id']}_report.json"
        t0 = time.time()
        rr = run([a.python, str(root / "04_verifier" / "verify.py"), "--workspace", str(ws), "--report", str(rep),
                  "--python", a.python, "--pg-dsn", a.pg_dsn], timeout=420)
        data = json.loads(rep.read_text(encoding="utf-8")) if rep.exists() else {}
        failed = data.get("failed_ids", [])
        hit = [t for t in m["expect_fail"] if t in failed]
        caught = (rr.returncode == 1 and len(hit) == len(m["expect_fail"]) and data.get("passed", 99) < data.get("total", 0))
        all_ok = all_ok and caught
        row = {"id": m["id"], "title": m["title"], "root_cause": m["root_cause"], "patch": {"edits": [e[0] for e in m["edits"]], "deletes": m.get("deletes", [])},
               "expected_fail": m["expect_fail"], "actual_fail": failed, "expected_hit": hit,
               "passed": data.get("passed"), "total": data.get("total"), "verifier_exit": rr.returncode,
               "caught": caught, "seconds": round(time.time() - t0, 1)}
        results.append(row)
        print(f"[{'CAUGHT' if caught else 'MISSED'}] {m['id']} {m['title']} :: pass {data.get('passed')}/{data.get('total')} fail={failed}")
    out = {"generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "base_solution": "03_reference_solution_a",
           "total_mutants": len(results), "caught": sum(1 for r in results if r["caught"]), "all_caught": all_ok, "results": results}
    if a.out:
        Path(a.out).write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
        print("→", a.out)
    print(f"MUTATION SUMMARY: {out['caught']}/{out['total_mutants']} caught")
    shutil.rmtree(work, ignore_errors=True)
    sys.exit(0 if all_ok else 1)


if __name__ == "__main__":
    main()
