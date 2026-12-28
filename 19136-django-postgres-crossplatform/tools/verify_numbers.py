#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""种子数据「数字对账」：独立按 seed_demo 的公式重算期望值，与数据库实测逐项比对。

用法：python tools/verify_numbers.py --workspace <含参考解 A 或初始 workspace 的目录> --python /tmp/benchvenv/bin/python \
        --pg-dsn postgresql://...   （脚本自己建/删临时库并 migrate + seed 两次）
"""
import argparse, hashlib, json, re, subprocess, sys, time
from pathlib import Path
import psycopg2

SEED = 20261227
SITES = [("SH-01", "人民广场店", "上海", 8, 22), ("HZ-01", "西湖文化广场店", "杭州", 9, 23), ("SZ-01", "科技园店（24小时）", "深圳", 0, 24)]
ZONES = ["quiet", "discussion", "window"]
ZONE_PRICE = {"quiet": 1500, "discussion": 1200, "window": 1800}
NAMES = ["王同学", "李同学", "陈同学", "赵同学", "周同学", "吴同学", "郑同学", "冯同学"]


def h(*parts):
    return int(hashlib.sha256("|".join(map(str, parts)).encode()).hexdigest()[:8], 16)


def expected():
    """按 seed_demo 的公开规则独立重算 36 座位 + 8 预约的期望值。"""
    seats, resv = [], []
    for i, (code, name, city, oh, ch) in enumerate(SITES):
        for n in range(1, 13):
            zone = ZONES[(n + i) % 3]
            seats.append({"site": code, "code": f"{'ABC'[n % 3]}-{n:02d}", "zone": zone, "power": n % 2 == 1,
                          "price": ZONE_PRICE[zone] + i * 100, "open": oh, "close": ch})
    for k in range(8):
        s = seats[(k * 5) % 36]
        start_h = min(max(s["open"] + 1 + (h(SEED, k) % 3), s["open"]), s["close"] - 2)
        resv.append({"seat": s["code"], "site": s["site"], "start": f"2026-12-27 {start_h:02d}:00", "dur": 1 + (k % 2),
                     "ref": f"R-SEED{k:04X}", "name": NAMES[k], "phone": f"1380000{k:04d}",
                     "status": "cancelled" if k in (2, 6) else "booked"})
    return seats, resv


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workspace", required=True)
    ap.add_argument("--python", default=sys.executable)
    ap.add_argument("--pg-dsn", required=True)
    ap.add_argument("--out", default="")
    a = ap.parse_args()
    m = re.match(r"postgresql://([^:]+):([^@]+)@([^:/]+):(\d+)/postgres", a.pg_dsn)
    user, pw, host, port = m.groups()
    tmpdb = f"bench19136_num_{int(time.time()) % 100000}"
    admin = psycopg2.connect(host=host, port=port, user=user, password=pw, dbname="postgres"); admin.autocommit = True
    admin.cursor().execute(f'CREATE DATABASE "{tmpdb}"')
    env = {"PATH": "/usr/bin:/bin", "PGHOST": host, "PGPORT": port, "PGUSER": user, "PGPASSWORD": pw, "PGDATABASE": tmpdb,
           "DJANGO_SETTINGS_MODULE": "studyhub.settings", "PYTHONUNBUFFERED": "1", "PYTHONDONTWRITEBYTECODE": "1"}
    ws = Path(a.workspace).resolve()
    for cmd in ("migrate --noinput", "seed_demo --seed 20261227", "seed_demo --seed 20261227"):
        r = subprocess.run([a.python, "manage.py"] + cmd.split(), cwd=str(ws), env=env, capture_output=True, text=True, timeout=180)
        assert r.returncode == 0, (cmd, r.stderr[-600:])
        if cmd.startswith("seed"):
            assert r.stdout.strip().endswith("SEED OK: 20261227 sites=3 seats=36 reservations=8"), r.stdout[-300:]
    conn = psycopg2.connect(host=host, port=port, user=user, password=pw, dbname=tmpdb); cur = conn.cursor()
    seats, resv = expected()
    cur.execute("SELECT si.code, s.code, s.zone, s.has_power, s.hourly_price_cents, s.active FROM rooms_seat s JOIN rooms_site si ON si.id=s.site_id ORDER BY si.code, s.code, s.id")
    db_seats = cur.fetchall()
    exp_seats = [(x["site"], x["code"], x["zone"], x["power"], x["price"], True) for x in sorted(seats, key=lambda x: (x["site"], x["code"]))]
    cur.execute("SELECT si.code, si.name, si.city, si.open_hour, si.close_hour FROM rooms_site si ORDER BY si.code")
    db_sites = cur.fetchall()
    cur.execute("""SELECT r.reference, si.code || '/' || s.code, to_char(r.start_at AT TIME ZONE 'Asia/Shanghai', 'YYYY-MM-DD HH24:MI'),
                          (EXTRACT(EPOCH FROM (r.end_at - r.start_at))/3600)::int, r.status, r.customer_name, r.phone, r.source
                   FROM rooms_reservation r JOIN rooms_seat s ON s.id=r.seat_id JOIN rooms_site si ON si.id=s.site_id ORDER BY r.reference""")
    db_resv = cur.fetchall()
    checks = {}
    checks["sites"] = (len(db_sites), 3)
    checks["seats"] = (len(db_seats), 36)
    checks["seats_match_formula"] = (db_seats == exp_seats, True)
    checks["reservations"] = (len(db_resv), 8)
    checks["refs"] = ([r[0] for r in db_resv], [r["ref"] for r in resv])
    checks["slots_match_formula"] = ([(r[1], r[2], r[3]) for r in db_resv], [(f"{r['site']}/{r['seat']}", r["start"], r["dur"]) for r in resv])
    checks["status_mix"] = ([(r[0], r[4]) for r in db_resv], [(r["ref"], r["status"]) for r in resv])
    checks["names_phones"] = ([(r[5], r[6]) for r in db_resv], [(r["name"], r["phone"]) for r in resv])
    checks["sources_all_pc"] = (sorted(set(r[7] for r in db_resv)), ["pc"])
    tot_cents = sum(s["price"] for s in seats)
    checks["sum_hourly_price_cents"] = (sum(r[4] for r in db_seats), tot_cents)
    cur.execute("SELECT zone, count(*), sum(hourly_price_cents), sum(has_power::int) FROM rooms_seat GROUP BY zone ORDER BY zone")
    by_zone = {z: {"seats": c, "sum_cents": int(s), "with_power": int(p)} for z, c, s, p in cur.fetchall()}
    cur.execute("SELECT si.code, count(*), sum(s.hourly_price_cents) FROM rooms_seat s JOIN rooms_site si ON si.id=s.site_id GROUP BY si.code ORDER BY si.code")
    by_site = {c: {"seats": n, "sum_cents": int(s)} for c, n, s in cur.fetchall()}
    checks["zone_counts"] = ({z: v["seats"] for z, v in by_zone.items()} == {"quiet": 12, "discussion": 12, "window": 12}, True)
    checks["same_day_2026_12_27"] = (sum(1 for r in db_resv if r[2].startswith("2026-12-27")), 8)
    ok = all(str(a1) == str(b1) for a1, b1 in checks.values())
    out = {"seed": SEED, "all_match": ok, "checks": {k: {"actual": str(v[0]), "expected": str(v[1]), "ok": str(v[0]) == str(v[1])} for k, v in checks.items()},
           "numbers": {"sites": 3, "seats": 36, "seats_per_site": 12, "reservations": 8, "booked": 6, "cancelled": 2,
                       "zones": by_zone, "sites_breakdown": by_site, "sum_hourly_price_cents": tot_cents,
                       "avg_price_yuan": round(tot_cents / 3600.0, 2)}}
    print(json.dumps(out, ensure_ascii=False, indent=1))
    if a.out:
        Path(a.out).write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    cur.close(); conn.close()
    admin.cursor().execute(f'DROP DATABASE IF EXISTS "{tmpdb}" WITH (FORCE)')
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
