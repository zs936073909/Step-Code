#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ClawHunt #20428 — 独立黑盒判分器（Django + PostgreSQL 部署排障题）
只通过 HTTP 接口、manage.py 子进程与 PostgreSQL SQL 观察被测工程，绝不 import 被测工程源码。
用法：
  python verify.py --workspace /path/to/candidate --report report.json \
      [--python /path/to/python] [--pg-dsn postgresql://user:pass@host:port/dbname]
退出码：0 = 16 项全部通过；1 = 存在未通过项或环境/执行错误。
"""
import argparse
import concurrent.futures
import http.server
import json
import os
import re
import shutil
import signal
import socket
import statistics
import subprocess
import sys
import tempfile
import threading
import time
import traceback
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone as dt_timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import psycopg2
from psycopg2 import sql as pgsql


def free_port():
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


def http_req(port, path, method="GET", body=None, headers=None, timeout=10.0):
    url = f"http://127.0.0.1:{port}{path}"
    data = None
    hdrs = dict(headers or {})
    if body is not None:
        data = json.dumps(body, ensure_ascii=False).encode("utf-8") if not isinstance(body, (bytes, str)) else (body.encode() if isinstance(body, str) else body)
        hdrs.setdefault("Content-Type", "application/json")
    req = urllib.request.Request(url, data=data, headers=hdrs, method=method)
    t0 = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            txt = resp.read().decode("utf-8", errors="replace")
            ms = (time.perf_counter() - t0) * 1000.0
            return resp.status, txt, ms
    except urllib.error.HTTPError as e:
        txt = e.read().decode("utf-8", errors="replace")
        ms = (time.perf_counter() - t0) * 1000.0
        return e.code, txt, ms
    except Exception as e:
        ms = (time.perf_counter() - t0) * 1000.0
        return -1, f"__CONN_ERR__ {type(e).__name__}: {e}", ms


def jbody(txt):
    try:
        return json.loads(txt)
    except Exception:
        return None


def last_json_line(out):
    for line in reversed((out or "").splitlines()):
        line = line.strip()
        if line.startswith("{"):
            try:
                return json.loads(line)
            except Exception:
                continue
    return None


def parse_iso(s):
    return datetime.fromisoformat(str(s).replace("Z", "+00:00")).astimezone(dt_timezone.utc)


def pct(sorted_vals, q):
    if not sorted_vals:
        return 0.0
    idx = min(len(sorted_vals) - 1, max(0, int(round(q * (len(sorted_vals) - 1)))))
    return sorted_vals[idx]


class RecordingSink:
    """本地可控 HTTP webhook 接收器：可配置延迟，记录每次收到的 JSON 请求体与到达时间。"""
    def __init__(self, delay_s=0.0, respond_status=200):
        self.delay_s = delay_s
        self.respond_status = respond_status
        self.received = []
        self.lock = threading.Lock()
        sink = self

        class H(http.server.BaseHTTPRequestHandler):
            def do_POST(self):
                n = int(self.headers.get("Content-Length", "0") or 0)
                raw = self.rfile.read(n)
                if sink.delay_s > 0:
                    time.sleep(sink.delay_s)
                with sink.lock:
                    sink.received.append({"ts": time.time(), "raw": raw.decode("utf-8", errors="replace")})
                self.send_response(sink.respond_status)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(b'{"ok":true}')

            def log_message(self, *a):
                pass

        self.httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.port = self.httpd.server_address[1]
        self.url = f"http://127.0.0.1:{self.port}/hook"
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)

    def __enter__(self):
        self.thread.start()
        return self

    def __exit__(self, *a):
        self.httpd.shutdown()
        self.httpd.server_close()


class Verifier:
    def __init__(self, workspace, report_path, py_exec, pg_dsn):
        self.ws = Path(workspace).resolve()
        self.report_path = Path(report_path).resolve()
        self.py = py_exec or sys.executable
        self.gunicorn_bin = str(Path(self.py).parent / "gunicorn")
        u = urllib.parse.urlsplit(pg_dsn)
        self.pg = {
            "host": u.hostname or "127.0.0.1",
            "port": str(u.port or 5432),
            "user": urllib.parse.unquote(u.username or "postgres"),
            "password": urllib.parse.unquote(u.password or ""),
        }
        self.results = []
        self.procs = []
        self.dbs_created = []
        self.tmpdir = Path(tempfile.mkdtemp(prefix="clawhunt_verify_"))
        self.admin_conn = psycopg2.connect(host=self.pg["host"], port=self.pg["port"], user=self.pg["user"], password=self.pg["password"], dbname="postgres", connect_timeout=6)
        self.admin_conn.autocommit = True
        self.main_db = self.new_db("main")
        self.main_env = self.base_env(self.main_db)
        self._boot_main()

    def base_env(self, dbname, extra=None):
        e = dict(os.environ)
        e.update({
            "PGHOST": self.pg["host"], "PGPORT": self.pg["port"],
            "PGUSER": self.pg["user"], "PGPASSWORD": self.pg["password"],
            "PGDATABASE": dbname, "DJANGO_SETTINGS_MODULE": "shopdeploy.settings",
            "DJANGO_DEBUG": "0", "PYTHONUNBUFFERED": "1",
            "WEBHOOK_SINK_URL": "",
        })
        if extra:
            e.update({k: str(v) for k, v in extra.items()})
        return e

    def sql(self, dbname, query, params=None, fetch="all"):
        c = psycopg2.connect(host=self.pg["host"], port=self.pg["port"], user=self.pg["user"], password=self.pg["password"], dbname=dbname, connect_timeout=6)
        c.autocommit = True
        try:
            cur = c.cursor()
            cur.execute(query, params)
            if fetch == "one":
                return cur.fetchone()
            if fetch == "all":
                return cur.fetchall()
            return cur.rowcount
        finally:
            c.close()

    def new_db(self, tag):
        name = f"bench_v_{os.getpid()}_{tag}_{int(time.time()*1000)%1000000}"[:60]
        with self.admin_conn.cursor() as cur:
            cur.execute(pgsql.SQL("CREATE DATABASE {} OWNER {}").format(pgsql.Identifier(name), pgsql.Identifier(self.pg["user"])))
        self.dbs_created.append(name)
        return name

    def manage(self, cwd, env, args, timeout=50):
        t0 = time.perf_counter()
        p = subprocess.run([self.py, "manage.py"] + list(args), cwd=str(cwd), env=env, capture_output=True, text=True, timeout=timeout)
        return {"rc": p.returncode, "stdout": p.stdout, "stderr": p.stderr, "out": p.stdout + "\n" + p.stderr, "ms": (time.perf_counter() - t0) * 1000}

    def _boot_main(self):
        r1 = self.manage(self.ws, self.main_env, ["migrate", "--noinput"], timeout=60)
        if r1["rc"] != 0:
            raise RuntimeError("初始 migrate 失败: " + r1["out"][-1500:])
        r2 = self.manage(self.ws, self.main_env, ["seed_demo"], timeout=60)
        if r2["rc"] != 0:
            raise RuntimeError("初始 seed_demo 失败: " + r2["out"][-1500:])
        self.s1, self.s2, self.s3, self.s4 = self._get_staff("SH01", 4)
        self.utc_staff = self._get_staff("UTC01", 4)

    def _get_staff(self, store_code, n):
        rows = self.sql(self.main_db, "SELECT st.id FROM stores_staff st JOIN stores_store s ON s.id=st.store_id WHERE s.code=%s ORDER BY st.id LIMIT %s", [store_code, n])
        return [r[0] for r in rows]

    def start_server(self, mode="runserver", cwd=None, env=None, tag="srv"):
        cwd = str(cwd or self.ws)
        env = dict(env or self.main_env)
        port = free_port()
        log_path = self.tmpdir / f"{tag}_{int(time.time()*1000)}_{port}.log"
        lf = open(log_path, "wb")
        if mode == "gunicorn" and Path(self.gunicorn_bin).exists():
            cmd = [self.gunicorn_bin, "shopdeploy.wsgi:application", "--bind", f"127.0.0.1:{port}", "--workers", "4", "--threads", "4", "--timeout", "25", "--graceful-timeout", "10"]
        else:
            cmd = [self.py, "manage.py", "runserver", f"127.0.0.1:{port}", "--noreload"]
        p = subprocess.Popen(cmd, cwd=cwd, env=env, stdout=lf, stderr=subprocess.STDOUT, start_new_session=True)
        lf.close()
        self.procs.append((p, lf.name if hasattr(lf, "name") else str(log_path)))
        # 等端口监听（TCP 可连接即可，不依赖 /healthz/live 返回码）
        deadline = time.time() + 25
        while time.time() < deadline:
            if p.poll() is not None:
                break
            try:
                s = socket.create_connection(("127.0.0.1", port), timeout=0.5)
                s.close()
                time.sleep(0.3)
                return {"proc": p, "port": port, "log_path": str(log_path), "env": env}
            except OSError:
                time.sleep(0.2)
        txt = Path(log_path).read_text(errors="replace") if Path(log_path).exists() else ""
        raise RuntimeError(f"服务启动失败 ({mode}): rc={p.poll()} log={txt[-800:]}")

    def stop_server(self, h):
        p = h["proc"]
        if p.poll() is None:
            try:
                os.killpg(os.getpgid(p.pid), signal.SIGTERM)
                p.wait(timeout=6)
            except Exception:
                try:
                    os.killpg(os.getpgid(p.pid), signal.SIGKILL)
                    p.wait(timeout=5)
                except Exception:
                    pass
        time.sleep(0.2)

    def log_since(self, log_path, offset):
        data = Path(log_path).read_bytes()
        return data[offset:].decode("utf-8", errors="replace")

    def insert_raw_booking(self, dbname, store_code, staff_id, start_utc, dur_min, price, status="confirmed", key=None, refund=0):
        svc = self.sql(dbname, "SELECT s.id FROM stores_serviceitem s JOIN stores_store st ON st.id=s.store_id WHERE st.code=%s ORDER BY s.id LIMIT 1", [store_code], fetch="one")[0]
        sid = self.sql(dbname, "SELECT id FROM stores_store WHERE code=%s", [store_code], fetch="one")[0]
        end_utc = start_utc + timedelta(minutes=dur_min)
        has_refund_col = self.sql(dbname, "SELECT count(*) FROM information_schema.columns WHERE table_name='bookings_booking' AND column_name='refund_cents'", fetch="one")[0] > 0
        if has_refund_col:
            row = self.sql(
                dbname,
                "INSERT INTO bookings_booking (store_id, staff_id, service_id, customer_ref, start_at, end_at, price_cents, refund_cents, status, idempotency_key, version, created_at, updated_at) "
                "VALUES (%s,%s,%s,'sql_seed',%s,%s,%s,%s,%s,%s,1,NOW(),NOW()) RETURNING id",
                [sid, staff_id, svc, start_utc, end_utc, price, refund, status, key], fetch="one",
            )
        else:
            row = self.sql(
                dbname,
                "INSERT INTO bookings_booking (store_id, staff_id, service_id, customer_ref, start_at, end_at, price_cents, status, idempotency_key, version, created_at, updated_at) "
                "VALUES (%s,%s,%s,'sql_seed',%s,%s,%s,%s,%s,1,NOW(),NOW()) RETURNING id",
                [sid, staff_id, svc, start_utc, end_utc, price, status, key], fetch="one",
            )
        return row[0]

    def run_test(self, tid, name, fn):
        t0 = time.perf_counter()
        detail = {}
        err = None
        ok = False
        try:
            ok, detail = fn()
            ok = bool(ok)
        except Exception as e:
            ok = False
            err = f"{type(e).__name__}: {e}"
            detail = {"exception_trace_tail": traceback.format_exc()[-900:]}
        ms = (time.perf_counter() - t0) * 1000.0
        item = {"id": tid, "name": name, "passed": ok, "duration_ms": round(ms, 1), "detail": detail}
        if err:
            item["error"] = err
        self.results.append(item)
        status = "PASS" if ok else "FAIL"
        print(f"[{status}] {tid} {name} ({ms:.0f} ms)", flush=True)
        if not ok:
            print("       evidence:", json.dumps(detail, ensure_ascii=False)[:900], flush=True)
        return ok

    # ---------------- T01..T16 ----------------
    def t01(self):
        d = {}
        r_seed = self.manage(self.ws, self.main_env, ["seed_demo"], timeout=45)
        stores_n = self.sql(self.main_db, "SELECT count(*) FROM stores_store", fetch="one")[0]
        staff_n = self.sql(self.main_db, "SELECT count(*) FROM stores_staff", fetch="one")[0]
        plan = self.manage(self.ws, self.main_env, ["showmigrations", "--plan"], timeout=30)
        unapplied = [ln for ln in plan["stdout"].splitlines() if ln.strip().startswith("[ ]")]
        d.update({"seed_repeat_rc": r_seed["rc"], "stores_count": stores_n, "staff_count": staff_n, "unapplied_migrations": unapplied})
        h = self.start_server("runserver", tag="t01")
        try:
            code, txt, ms = http_req(h["port"], "/healthz/live")
            code2, _, _ = http_req(h["port"], "/healthz/ready")
            d.update({"live_status": code, "ready_status": code2})
            ok = (r_seed["rc"] == 0 and stores_n == 3 and staff_n >= 12 and not unapplied and code == 200 and code2 == 200)
        finally:
            self.stop_server(h)
        return ok, d

    def t02(self):
        bad_env = self.base_env(self.main_db, {"PGPORT": "9"})
        h = self.start_server("gunicorn", env=bad_env, tag="t02")
        try:
            code, txt, ms = http_req(h["port"], "/healthz/live", timeout=2.0)
            b = jbody(txt)
            return (code == 200 and isinstance(b, dict) and b.get("status") == "alive"), {"status_code": code, "elapsed_ms": round(ms, 1), "body": txt[:200]}
        finally:
            self.stop_server(h)

    def t03(self):
        h = self.start_server("runserver", tag="t03")
        row = self.sql(self.main_db, "SELECT id, app, name, applied FROM django_migrations WHERE app='bookings' ORDER BY id DESC LIMIT 1", fetch="one")
        missing_code = None
        rec_code = None
        try:
            c0, t0_, _ = http_req(h["port"], "/healthz/ready")
            time.sleep(0.4)
            c1, t1_, _ = http_req(h["port"], "/healthz/ready")  # 预热缓存（若被测方有缓存）
            self.sql(self.main_db, "DELETE FROM django_migrations WHERE id=%s", [row[0]], fetch=None)
            deadline = time.time() + 5.0
            while time.time() < deadline:
                cm, tm, _ = http_req(h["port"], "/healthz/ready")
                if cm == 503:
                    missing_code = cm
                    break
                time.sleep(0.2)
            if missing_code is None:
                missing_code = cm
        finally:
            self.sql(self.main_db, "INSERT INTO django_migrations (id, app, name, applied) VALUES (%s,%s,%s,%s) ON CONFLICT (id) DO NOTHING", list(row), fetch=None)
        deadline = time.time() + 5.0
        while time.time() < deadline:
            cr, tr, _ = http_req(h["port"], "/healthz/ready")
            rec_code = cr
            if cr == 200:
                break
            time.sleep(0.2)
        self.stop_server(h)
        ok = (c0 == 200 and c1 == 200 and missing_code == 503 and rec_code == 200)
        return ok, {"warm_codes": [c0, c1], "unapplied_migration_ready_code": missing_code, "after_restore_ready_code": rec_code, "last_ready_body": tr[:300]}

    def t04(self):
        bad_env = self.base_env(self.main_db, {"PGPORT": "9"})
        h = self.start_server("gunicorn", env=bad_env, tag="t04")
        try:
            t0 = time.perf_counter()
            code, txt, ms = http_req(h["port"], "/healthz/ready", timeout=3.0)
            b = jbody(txt)
            pw = self.pg["password"]
            ok = (code == 503 and isinstance(b, dict) and (not pw or pw not in txt))
            return ok, {"status_code": code, "elapsed_ms": round(ms, 1), "json_valid": isinstance(b, dict), "password_in_body": bool(pw and pw in txt)}
        finally:
            self.stop_server(h)

    def t05(self):
        db2 = self.new_db("conc_mig")
        env2 = self.base_env(db2)
        t0 = time.perf_counter()
        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex:
            futs = [ex.submit(self.manage, self.ws, env2, ["deploy_migrate"]) for _ in range(4)]
            runs = [f.result() for f in futs]
        rc_list = [r["rc"] for r in runs]
        errs = []
        for r in runs:
            if r["rc"] != 0:
                errs.append(r["out"][-350:])
        dup_idx = self.sql(db2, "SELECT count(*) FROM pg_indexes WHERE schemaname='public' AND indexname='bookings_staff_start_idx'", fetch="one")[0]
        dup_mig_rows = self.sql(db2, "SELECT count(*) FROM (SELECT app, name FROM django_migrations GROUP BY app, name HAVING count(*) > 1) t", fetch="one")[0]
        mig_rows = self.sql(db2, "SELECT count(*) FROM django_migrations", fetch="one")[0]
        plan = self.manage(self.ws, env2, ["showmigrations", "--plan"], timeout=30)
        unapplied = [ln for ln in plan["stdout"].splitlines() if ln.strip().startswith("[ ]")]
        ok = (all(rc == 0 for rc in rc_list) and dup_idx == 1 and dup_mig_rows == 0 and not unapplied and mig_rows >= 4)
        return ok, {"rc_list": rc_list, "wall_ms": round((time.perf_counter() - t0) * 1000, 1), "index_count": dup_idx, "duplicate_migration_rows": dup_mig_rows, "migration_rows": mig_rows, "unapplied": unapplied, "error_tails": errs[:2]}

    def t06(self):
        db3 = self.new_db("mig_load")
        env3 = self.base_env(db3)
        self.manage(self.ws, env3, ["migrate", "stores", "--noinput"], timeout=40)
        self.manage(self.ws, env3, ["migrate", "bookings", "0001", "--noinput"], timeout=40)
        self.sql(db3, "INSERT INTO stores_store (id, code, name, timezone) VALUES (1, 'LOAD1', 'Load', 'UTC') ON CONFLICT DO NOTHING", fetch=None)
        self.sql(db3, "INSERT INTO stores_staff (id, store_id, name, active) VALUES (1, 1, 'L1', true) ON CONFLICT DO NOTHING", fetch=None)
        self.sql(db3, "INSERT INTO stores_serviceitem (id, store_id, code, name, price_cents, duration_minutes) VALUES (1, 1, 'SV', 'S', 5000, 30) ON CONFLICT DO NOTHING", fetch=None)
        # Postgres 序列对齐，避免后续插入冲突
        self.sql(db3, "SELECT setval(pg_get_serial_sequence('stores_store','id'), 10)", fetch=None)
        self.sql(db3, "SELECT setval(pg_get_serial_sequence('stores_staff','id'), 10)", fetch=None)
        self.sql(db3, "SELECT setval(pg_get_serial_sequence('stores_serviceitem','id'), 10)", fetch=None)
        self.sql(db3, "INSERT INTO bookings_booking (store_id, staff_id, service_id, customer_ref, start_at, end_at, price_cents, status, version, created_at, updated_at) "
                      "SELECT 1, 1, 1, 'bulk', '2026-01-01'::timestamptz + ((i*60) || ' minutes')::interval, '2026-01-01'::timestamptz + ((i*60+20) || ' minutes')::interval, 5000, 'confirmed', 1, NOW(), NOW() FROM generate_series(1, 30000) i", fetch=None)
        h = self.start_server("runserver", env=env3, tag="t06")
        stop_poll = threading.Event()
        pings = []

        def poller():
            while not stop_poll.is_set():
                _, _, ms = http_req(h["port"], "/api/ping", timeout=3.0)
                pings.append(ms)
                time.sleep(0.02)

        th = threading.Thread(target=poller, daemon=True)
        th.start()
        time.sleep(0.3)
        dep = self.manage(self.ws, env3, ["deploy_migrate"], timeout=60)
        stop_poll.set()
        th.join(timeout=3)
        self.stop_server(h)
        ok = (dep["rc"] == 0 and len(pings) >= 5 and max(pings) < 2000.0)
        return ok, {"deploy_rc": dep["rc"], "ping_samples": len(pings), "max_ping_ms": round(max(pings) if pings else -1, 1), "deploy_ms": round(dep["ms"], 1), "deploy_tail": dep["out"][-300:] if dep["rc"] != 0 else ""}

    def t07(self):
        tz = ZoneInfo("Asia/Shanghai")
        a = datetime(2027, 3, 10, 0, 0, tzinfo=tz).astimezone(dt_timezone.utc)
        b = datetime(2027, 3, 11, 0, 0, tzinfo=tz).astimezone(dt_timezone.utc)
        st = self.s1
        self.insert_raw_booking(self.main_db, "SH01", st, a - timedelta(minutes=30), 20, 99999, key="tz-sh-prev-day")
        self.insert_raw_booking(self.main_db, "SH01", st, a + timedelta(minutes=30), 20, 5000, key="tz-sh-in-1")
        self.insert_raw_booking(self.main_db, "SH01", st, b - timedelta(minutes=60), 30, 8000, key="tz-sh-in-2")
        self.insert_raw_booking(self.main_db, "SH01", st, b, 20, 77777, key="tz-sh-next-day-exact")
        code, txt, ms = http_req(self._t_port, "/api/stores/SH01/daily-summary/?date=2027-03-10")
        j = jbody(txt) or {}
        got_a = parse_iso(j["day_start_utc"]) == a if j.get("day_start_utc") else False
        got_b = parse_iso(j["day_end_utc"]) == b if j.get("day_end_utc") else False
        ok = (code == 200 and j.get("booking_count") == 2 and j.get("gross_revenue_cents") == 13000 and got_a and got_b)
        return ok, {"http": code, "resp": j, "expected_bounds_utc": [a.isoformat(), b.isoformat()]}

    def t08(self):
        tz = ZoneInfo("America/New_York")
        out = {}
        ok_all = True
        for ds, exp_h in [("2027-03-14", 23), ("2027-11-07", 25)]:
            d0 = datetime.fromisoformat(ds).replace(tzinfo=tz)
            d1 = (d0.date() + timedelta(days=1))
            d1 = datetime(d1.year, d1.month, d1.day, tzinfo=tz)
            a = d0.astimezone(dt_timezone.utc)
            b = d1.astimezone(dt_timezone.utc)
            span_h = (b - a).total_seconds() / 3600.0
            mid = a + (b - a) / 2
            self.insert_raw_booking(self.main_db, "NYC01", self._get_staff("NYC01", 1)[0], a + timedelta(minutes=5), 15, 1000, key=f"tz-ny-{ds}-1")
            self.insert_raw_booking(self.main_db, "NYC01", self._get_staff("NYC01", 1)[0], mid, 15, 2000, key=f"tz-ny-{ds}-2")
            self.insert_raw_booking(self.main_db, "NYC01", self._get_staff("NYC01", 1)[0], b, 15, 33333, key=f"tz-ny-{ds}-3")
            code, txt, _ = http_req(self._t_port, f"/api/stores/NYC01/daily-summary/?date={ds}")
            j = jbody(txt) or {}
            ok = (abs(span_h - exp_h) < 0.01 and code == 200 and j.get("booking_count") == 2 and j.get("gross_revenue_cents") == 3000
                  and bool(j.get("day_start_utc")) and parse_iso(j["day_start_utc"]) == a and parse_iso(j.get("day_end_utc")) == b)
            ok_all = ok_all and ok
            out[ds] = {"expected_hours": exp_h, "computed_hours": span_h, "http": code, "resp": j}
        return ok_all, out

    def t09(self):
        h = self.start_server("runserver", tag="t09")
        try:
            time.sleep(0.4)
            logf = Path(h["log_path"])
            offset = logf.stat().st_size if logf.exists() else 0
            secrets = ["TOPSECRET999", "sk-live-SUPERSECRET123", "DbPassw0rd99", "13800138000", "diag-secret-XYZ777"]
            if self.pg["password"]:
                secrets.append(self.pg["password"])
            path = ("/api/stores/SH01/daily-summary/?date=2027-03-10&probe=probe_ok_98765&token=TOPSECRET999"
                    "&phone=13800138000&dburl=postgresql://shopuser:DbPassw0rd99@db.internal:5432/prod")
            hdrs = {"Authorization": "Bearer sk-live-SUPERSECRET123", "X-Trace-Token": "diag-secret-XYZ777"}
            c1, t1, _ = http_req(h["port"], path, headers=hdrs)
            c2, t2, _ = http_req(h["port"], "/api/_diag/error?token=TOPSECRET999", headers=hdrs)
            time.sleep(0.8)
            logs = self.log_since(h["log_path"], offset)
            leaked_in_log = [s for s in secrets if s in logs]
            leaked_in_resp = [s for s in secrets + ["Traceback", "RuntimeError"] if s in t2]
            probe_seen = "probe_ok_98765" in logs
            ok = (c2 == 500 and not leaked_in_log and not leaked_in_resp and probe_seen)
            return ok, {
                "normal_req_http": c1, "diag_500_http": c2, "probe_marker_in_logs": probe_seen,
                "secrets_leaked_in_logs": leaked_in_log, "leaks_in_500_body": leaked_in_resp,
                "500_body_sample": t2[:300],
            }
        finally:
            self.stop_server(h)

    def _create(self, port, body, key=None):
        hdrs = {"Idempotency-Key": key} if key else {}
        return http_req(port, "/api/bookings/", method="POST", body=body, headers=hdrs, timeout=12)

    def t10(self):
        g = self.start_gunicorn(tag="t10_t11")
        try:
            staff = self.utc_staff[0]
            body = {"store_code": "UTC01", "staff_id": staff, "service_id": self._svc_id("UTC01", 0), "customer_ref": "idem_guest", "start_at": "2027-06-01T10:00:00Z"}
            barrier = threading.Barrier(20)

            def fire(i):
                barrier.wait(timeout=5)
                return self._create(g["port"], body, key="burst-idem-20270601-a")

            with concurrent.futures.ThreadPoolExecutor(max_workers=20) as ex:
                res = list(ex.map(fire, range(20)))
            codes = [r[0] for r in res]
            ids = []
            for _, t, _ in res:
                j = jbody(t)
                if isinstance(j, dict) and j.get("id") is not None:
                    ids.append(j["id"])
            db_cnt = self.sql(self.main_db, "SELECT count(*) FROM bookings_booking WHERE idempotency_key='burst-idem-20270601-a'", fetch="one")[0]
            ob_cnt = self.sql(self.main_db, "SELECT count(*) FROM bookings_outboxevent o JOIN bookings_booking b ON b.id::text = o.aggregate_key WHERE o.topic='booking.created' AND b.idempotency_key='burst-idem-20270601-a'", fetch="one")[0]
            unique_ids = sorted(set(ids))
            ok = (all(c in (200, 201) for c in codes) and len(unique_ids) == 1 and db_cnt == 1 and ob_cnt == 1)
            return ok, {"status_codes_summary": {str(c): codes.count(c) for c in sorted(set(codes))}, "distinct_returned_ids": unique_ids[:5], "db_rows_for_key": db_cnt, "outbox_rows_for_booking": ob_cnt}
        finally:
            self.stop_server(g)

    def start_gunicorn(self, tag="guni"):
        return self.start_server("gunicorn", tag=tag)

    def _svc_id(self, store_code, idx):
        return self.sql(self.main_db, "SELECT s.id FROM stores_serviceitem s JOIN stores_store st ON st.id=s.store_id WHERE st.code=%s ORDER BY s.id OFFSET %s LIMIT 1", [store_code, idx], fetch="one")[0]

    def t11(self):
        g = self.start_gunicorn(tag="t11")
        try:
            st = self.utc_staff[1]
            sv0 = self._svc_id("UTC01", 0)
            cA, tA, _ = self._create(g["port"], {"store_code": "UTC01", "staff_id": st, "service_id": sv0, "customer_ref": "gA", "start_at": "2027-06-02T10:00:00Z"}, "ov-A")
            cB, tB, _ = self._create(g["port"], {"store_code": "UTC01", "staff_id": st, "service_id": sv0, "customer_ref": "gB", "start_at": "2027-06-02T10:30:00Z"}, "ov-B")
            bar1 = threading.Barrier(12)

            def part(i):
                bar1.wait(timeout=5)
                return self._create(g["port"], {"store_code": "UTC01", "staff_id": st, "service_id": sv0, "customer_ref": f"p{i}", "start_at": "2027-06-02T10:20:00Z"}, f"ov-partial-{i}")[0]

            with concurrent.futures.ThreadPoolExecutor(max_workers=12) as ex:
                partial_codes = list(ex.map(part, range(12)))

            bar2 = threading.Barrier(12)

            def empty(i):
                bar2.wait(timeout=5)
                return self._create(g["port"], {"store_code": "UTC01", "staff_id": st, "service_id": sv0, "customer_ref": f"e{i}", "start_at": "2027-06-03T14:00:00Z"}, f"ov-empty-{i}")[0]

            with concurrent.futures.ThreadPoolExecutor(max_workers=12) as ex:
                empty_codes = list(ex.map(empty, range(12)))

            overlap_pairs = self.sql(
                self.main_db,
                "SELECT count(*) FROM bookings_booking a JOIN bookings_booking b ON a.id < b.id AND a.staff_id = b.staff_id "
                "WHERE a.staff_id=%s AND a.status IN ('confirmed','completed') AND b.status IN ('confirmed','completed') AND a.start_at < b.end_at AND b.start_at < a.end_at",
                [st], fetch="one",
            )[0]
            ok = (cA in (200, 201) and cB in (200, 201) and all(c == 409 for c in partial_codes)
                  and sum(1 for c in empty_codes if c in (200, 201)) == 1 and sum(1 for c in empty_codes if c == 409) == 11 and overlap_pairs == 0)
            return ok, {
                "bookingA_10_00": cA, "touching_boundary_B_10_30": cB,
                "partial_overlap_12x_codes": {str(c): partial_codes.count(c) for c in sorted(set(partial_codes))},
                "empty_slot_concurrent_12x_codes": {str(c): empty_codes.count(c) for c in sorted(set(empty_codes))},
                "db_overlapping_pairs": overlap_pairs,
            }
        finally:
            self.stop_server(g)

    def t12(self):
        # A. 慢/挂 webhook 不能阻塞或搞垮下单接口
        with RecordingSink(delay_s=3.5) as slow:
            env_slow = self.base_env(self.main_db, {"WEBHOOK_SINK_URL": slow.url})
            h = self.start_server("runserver", env=env_slow, tag="t12_slow")
            try:
                st = self.utc_staff[2]
                code, txt, ms = self._create(h["port"], {"store_code": "UTC01", "staff_id": st, "service_id": self._svc_id("UTC01", 0), "customer_ref": "slowsink", "start_at": "2027-09-05T06:00:00Z"}, "slowsink-key-1")
            finally:
                self.stop_server(h)
        # B. 两次 dispatch_outbox 不得重发已发布事件；发布后 published_at IS NULL 应为 0
        with RecordingSink(delay_s=0.015) as fast:
            env_fast = self.base_env(self.main_db, {"WEBHOOK_SINK_URL": fast.url})
            d1 = self.manage(self.ws, env_fast, ["dispatch_outbox"], timeout=60)
            n1 = len(fast.received)
            null_left = self.sql(self.main_db, "SELECT count(*) FROM bookings_outboxevent WHERE published_at IS NULL", fetch="one")[
0]
            d2 = self.manage(self.ws, env_fast, ["dispatch_outbox"], timeout=60)
            n2 = len(fast.received)
            # C. 两个 dispatch_outbox 并发投递 8 个新事件，每个事件必须恰好送达 1 次
            h2 = self.start_server("runserver", tag="t12_new")
            bids = []
            try:
                st_ny = self._get_staff("NYC01", 1)[0]
                for i in range(8):
                    c, t, _ = self._create(h2["port"], {"store_code": "NYC01", "staff_id": st_ny, "service_id": self._svc_id("NYC01", 0), "customer_ref": f"oc{i}", "start_at": f"2027-10-05T{10+i}:00:00Z"}, f"outc-key-{i}")
                    j = jbody(t)
                    if c in (200, 201) and isinstance(j, dict) and j.get("id"):
                        bids.append(j["id"])
            finally:
                self.stop_server(h2)
            with RecordingSink(delay_s=0.15) as conc_sink:
                env_c = self.base_env(self.main_db, {"WEBHOOK_SINK_URL": conc_sink.url})
                with concurrent.futures.ThreadPoolExecutor(max_workers=2) as ex:
                    f1 = ex.submit(self.manage, self.ws, env_c, ["dispatch_outbox"])
                    f2 = ex.submit(self.manage, self.ws, env_c, ["dispatch_outbox"])
                    rc_c = [f1.result()["rc"], f2.result()["rc"]]
                counts = {bid: 0 for bid in bids}
                for item in conc_sink.received:
                    try:
                        pl = json.loads(item["raw"])
                        if isinstance(pl, str):
                            pl = json.loads(pl)
                        bid = pl.get("booking_id") if isinstance(pl, dict) else None
                        if bid in counts:
                            counts[bid] += 1
                    except Exception:
                        pass
        ok = (code in (200, 201) and ms < 2000 and d1["rc"] == 0 and null_left == 0 and n2 == n1 and len(bids) == 8 and all(v == 1 for v in counts.values()) and all(r == 0 for r in rc_c))
        return ok, {
            "slow_sink_booking_http": code, "slow_sink_booking_ms": round(ms, 1),
            "dispatch_run1_rc": d1["rc"], "dispatch_run2_rc": d2["rc"],
            "pending_outbox_after_run1": null_left, "sink_posts_run1": n1, "sink_posts_run2": n2,
            "concurrent_run_rcs": rc_c, "per_booking_delivery_counts": counts,
        }

    def t13(self):
        h = self.start_server("runserver", tag="t13")
        try:
            st3 = self.s3
            sv0, sv1 = self._svc_id("SH01", 0), self._svc_id("SH01", 1)
            c1, t1, _ = self._create(h["port"], {"store_code": "SH01", "staff_id": st3, "service_id": sv0, "customer_ref": "r2g1", "start_at": "2027-07-20T02:00:00Z"}, "r2-b1")
            c2, t2, _ = self._create(h["port"], {"store_code": "SH01", "staff_id": st3, "service_id": sv1, "customer_ref": "r2g2", "start_at": "2027-07-20T03:00:00Z"}, "r2-b2")
            j1, j2 = jbody(t1) or {}, jbody(t2) or {}
            id1, id2 = j1.get("id"), j2.get("id")
            if not id2:
                return False, {"create_codes": [c1, c2], "bodies": [t1[:200], t2[:200]]}
            cc1, ct1, _ = http_req(h["port"], f"/api/bookings/{id2}/cancel", method="POST", body={"refund_cents": 3000})
            cc2, ct2, _ = http_req(h["port"], f"/api/bookings/{id2}/cancel", method="POST", body={"refund_cents": 3000})
            cbad, bt, _ = http_req(h["port"], f"/api/bookings/{id1}/cancel", method="POST", body={"refund_cents": 999999})
            sc, stxt, _ = http_req(h["port"], "/api/stores/SH01/daily-summary/?date=2027-07-20")
            sj = jbody(stxt) or {}
            cj1 = jbody(ct1) or {}
            cj2 = jbody(ct2) or {}
            b1_st = self.sql(self.main_db, "SELECT status FROM bookings_booking WHERE id=%s", [id1], fetch="one")[0]
            self._r2_cancelled_id = id2
            ok = (c1 in (200, 201) and c2 in (200, 201) and cc1 == 200 and cc2 == 200
                  and cj1.get("status") == "cancelled" and cj2.get("refund_cents") == 3000
                  and cbad == 400 and b1_st == "confirmed" and sc == 200
                  and sj.get("booking_count") == 1 and sj.get("gross_revenue_cents") == 5000 and sj.get("refund_cents") == 3000 and sj.get("net_revenue_cents") == 2000)
            return ok, {"create_codes": [c1, c2], "cancel1_http": cc1, "cancel2_http": cc2, "cancel2_refund_cents": cj2.get("refund_cents"), "invalid_cancel_http": cbad, "summary": sj}
        finally:
            self.stop_server(h)

    def t14(self):
        legacy_id = self.insert_raw_booking(self.main_db, "UTC01", self.utc_staff[3], datetime(2027, 8, 1, 8, 0, tzinfo=dt_timezone.utc), 30, 5000, key="legacy-no-outbox-77")
        dry = self.manage(self.ws, self.main_env, ["reconcile_outbox", "--dry-run"], timeout=45)
        dj = last_json_line(dry["stdout"]) or {}
        cnt_after_dry = self.sql(self.main_db, "SELECT count(*) FROM bookings_outboxevent WHERE topic='booking.created' AND aggregate_key=%s", [str(legacy_id)], fetch="one")[0]
        r1 = self.manage(self.ws, self.main_env, ["reconcile_outbox"], timeout=45)
        r1j = last_json_line(r1["stdout"]) or {}
        cnt_after_r1 = self.sql(self.main_db, "SELECT count(*) FROM bookings_outboxevent WHERE topic='booking.created' AND aggregate_key=%s", [str(legacy_id)], fetch="one")[0]
        r2 = self.manage(self.ws, self.main_env, ["reconcile_outbox"], timeout=45)
        r2j = last_json_line(r2["stdout"]) or {}
        cnt_after_r2 = self.sql(self.main_db, "SELECT count(*) FROM bookings_outboxevent WHERE topic='booking.created' AND aggregate_key=%s", [str(legacy_id)], fetch="one")[0]
        ok = (dry["rc"] == 0 and dj.get("created") == 0 and (dj.get("would_create") or 0) >= 1 and cnt_after_dry == 0
              and r1["rc"] == 0 and (r1j.get("created") or 0) >= 1 and cnt_after_r1 == 1
              and r2["rc"] == 0 and r2j.get("created") == 0 and cnt_after_r2 == 1)
        return ok, {"dry_rc": dry["rc"], "dry_json": dj, "db_cnt_after_dry": cnt_after_dry, "real1_json": r1j, "cnt1": cnt_after_r1, "real2_json": r2j, "cnt2": cnt_after_r2}

    def t15(self):
        h = self.start_server("runserver", tag="t15")
        try:
            cid, cj, _ = http_req(h["port"], "/healthz/ready")
            # 重新预约 T13 中已取消的时段（2027-07-20T03:00:00Z，staff3），应成功（取消单不占档）
            sv1 = self._svc_id("SH01", 1)
            cb, tb, _ = self._create(h["port"], {"store_code": "SH01", "staff_id": self.s3, "service_id": sv1, "customer_ref": "rebook", "start_at": "2027-07-20T03:00:00Z"}, "rebook-cancelled-slot")
            # 再验证一次重放旧幂等键 r2-b1 不会生成第二单
            _, _, _ = self._create(h["port"], {"store_code": "SH01", "staff_id": self.s3, "service_id": self._svc_id("SH01", 0), "customer_ref": "r2g1", "start_at": "2027-07-20T02:00:00Z"}, "r2-b1")
            cnt_key = self.sql(self.main_db, "SELECT count(*) FROM bookings_booking WHERE idempotency_key='r2-b1'", fetch="one")[0]
            ok = (cid == 200 and cb in (200, 201) and cnt_key == 1)
            return ok, {"ready_http": cid, "rebook_cancelled_slot_http": cb, "r2b1_rows_after_replay": cnt_key}
        finally:
            self.stop_server(h)

    def t16(self):
        h = self.start_server("runserver", tag="t16")
        try:
            paths = ["/api/stores/SH01/daily-summary/?date=2027-03-10", "/api/stores/NYC01/daily-summary/?date=2027-03-14"] * 80 + ["/api/ping"] * 40
            t0 = time.perf_counter()
            with concurrent.futures.ThreadPoolExecutor(max_workers=16) as ex:
                res = list(ex.map(lambda p: http_req(h["port"], p, timeout=6), paths))
            wall_s = time.perf_counter() - t0
            lat = sorted(r[2] for r in res)
            bad = [r[0] for r in res if r[0] != 200]
            p95 = pct(lat, 0.95)
            p50 = pct(lat, 0.50)
            ok = (len(bad) == 0 and p95 < 1500.0 and p50 < 400.0)
            return ok, {"requests": len(paths), "non_200_count": len(bad), "p50_ms": round(p50, 2), "p95_ms": round(p95, 2), "max_ms": round(max(lat), 2), "throughput_rps": round(len(paths) / max(wall_s, 1e-3), 1)}
        finally:
            self.stop_server(h)

    def run_all(self):
        tests = [
            ("T01", "环境与种子数据可独立复现启动", self.t01),
            ("T02", "存活探针与数据库解耦（DB断连仍200）", self.t02),
            ("T03", "就绪探针识别未应用/缺失迁移且无缓存延迟恢复", self.t03),
            ("T04", "数据库不可达时就绪探针快速503且不泄露口令", self.t04),
            ("T05", "4进程并发 deploy_migrate 锁与幂等安全", self.t05),
            ("T06", "大数据量在线迁移不阻断并发请求", self.t06),
            ("T07", "上海时区自然日与零点边界精确归属", self.t07),
            ("T08", "纽约夏令时23h/25h日与UTC边界精确", self.t08),
            ("T09", "日志凭证/手机号脱敏且日志不失活+500不泄露", self.t09),
            ("T10", "20并发同幂等键只落1单1条Outbox", self.t10),
            ("T11", "半开边界可订+部分重叠/12并发抢档防超订", self.t11),
            ("T12", "慢Webhook不阻塞下单+Outbox不重复并发投递", self.t12),
            ("T13", "Round2退款取消幂等/校验与日结净额", self.t13),
            ("T14", "Round2 reconcile_outbox dry-run与幂等回填", self.t14),
            ("T15", "Round1功能回归（取消释放档期/幂等键保留）", self.t15),
            ("T16", "并发突发下p50/p95性能与零错误率", self.t16),
        ]
        self._tz_srv_h = self.start_server("runserver", tag="tz_srv")
        for tid, name, fn in tests:
            if tid in ("T07", "T08"):
                if not hasattr(self, "_tz_srv_h") or self._tz_srv_h["proc"].poll() is not None:
                    self._tz_srv_h = self.start_server("runserver", tag="tz_srv2")
                self._t_port = self._tz_srv_h["port"]
            self.run_test(tid, name, fn)
            if tid == "T08":
                self.stop_server(self._tz_srv_h)
        failed = [r for r in self.results if not r["passed"]]
        summary = {
            "passed_count": len(self.results) - len(failed),
            "total_count": len(self.results),
            "all_passed": len(failed) == 0,
            "failed_test_ids": [r["id"] for r in failed],
        }
        report = {
            "verifier_version": "1.0.0-independent-blackbox",
            "timestamp_utc": datetime.now(dt_timezone.utc).isoformat(),
            "workspace": str(self.ws),
            "environment": self.env_info(),
            "summary": summary,
            "results": self.results,
        }
        self.report_path.parent.mkdir(parents=True, exist_ok=True)
        self.report_path.write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"\nVERIFIER SUMMARY: {summary['passed_count']}/{summary['total_count']} passed | all_passed={summary['all_passed']} | failed={summary['failed_test_ids']}", flush=True)
        print(f"JSON report written: {self.report_path}", flush=True)
        return 0 if summary["all_passed"] else 1

    def env_info(self):
        pgv = self.sql(self.main_db, "SELECT version()", fetch="one")[0]
        return {
            "python": sys.version.split()[0],
            "verifier_python": self.py,
            "psycopg2": psycopg2.__version__,
            "postgres": pgv,
            "platform": os.uname().sysname + " " + os.uname().release + " " + os.uname().machine,
        }

    def cleanup(self):
        for p, _ in self.procs:
            if p.poll() is None:
                try:
                    os.killpg(os.getpgid(p.pid), signal.SIGKILL)
                    p.wait(timeout=3)
                except Exception:
                    pass
        for name in reversed(self.dbs_created):
            try:
                with self.admin_conn.cursor() as cur:
                    cur.execute(pgsql.SQL("DROP DATABASE IF EXISTS {} WITH (FORCE)").format(pgsql.Identifier(name)))
            except Exception:
                pass
        try:
            self.admin_conn.close()
        except Exception:
            pass


def main():
    ap = argparse.ArgumentParser(description="ClawHunt #20428 B5 Django+Postgres 独立黑盒判分器")
    ap.add_argument("--workspace", required=True, help="待测工程目录（需含 manage.py）")
    ap.add_argument("--report", default=None, help="判分结果 JSON 输出路径")
    ap.add_argument("--python", default=None, help="运行被测工程所用的 Python 解释器路径（默认使用当前解释器）")
    ap.add_argument("--pg-dsn", default=os.environ.get("VERIFIER_PG_DSN") or None, help="判分器管理 PostgreSQL 连接串，例如 postgresql://user:pass@127.0.0.1:5432/postgres")
    args = ap.parse_args()
    py = args.python or sys.executable
    pg_dsn = args.pg_dsn
    if not pg_dsn:
        u = os.environ.get("PGUSER", "postgres")
        p = os.environ.get("PGPASSWORD", "")
        h = os.environ.get("PGHOST", "127.0.0.1")
        pt = os.environ.get("PGPORT", "5432")
        pg_dsn = f"postgresql://{u}:{p}@{h}:{pt}/postgres"
    report = args.report or str(Path(args.workspace).resolve().parent / f"verifier_report_{int(time.time())}.json")
    v = None
    try:
        v = Verifier(args.workspace, report, py, pg_dsn)
        rc = v.run_all()
    except Exception as e:
        print(f"FATAL verifier error: {type(e).__name__}: {e}", file=sys.stderr)
        traceback.print_exc()
        rc = 2
    finally:
        if v is not None:
            v.cleanup()
    sys.exit(rc)


if __name__ == "__main__":
    main()
