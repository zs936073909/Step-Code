#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ClawHunt #19136 —— 独立黑盒判分器（Django + PostgreSQL · 跨端适配题）

只通过 HTTP 接口、manage.py 子进程与 PostgreSQL 直连（造数/对账）观察被测工程，
绝不 import 被测工程源码。32 个用例分四组：
  A 契约与适配矩阵（18）· B 并发一致性（4）· C PC 端回归（6）· D H5 页面与扩展（4）

用法：
  python verify.py --workspace /path/to/candidate --report report.json \
      [--python /path/to/venv/bin/python] [--pg-dsn postgresql://user:pass@host:port/postgres]
退出码：0 = 32/32 通过；1 = 有未通过；2 = 判分环境自身错误。
"""
import argparse, base64, concurrent.futures, json, os, re, shutil, signal, socket, subprocess, sys, threading, time, traceback, urllib.parse
from datetime import datetime, timedelta, timezone as dt_tz
import http.client as httpclient
from pathlib import Path
from zoneinfo import ZoneInfo

import psycopg2
from psycopg2 import sql as pgsql

TZ = ZoneInfo("Asia/Shanghai")
SEED = 20261227
ZONE_LABELS = {"quiet": "静音区", "discussion": "讨论区", "window": "窗边区"}
PC_SEAT_KEYS = {"id", "code", "site_code", "site_name", "zone", "has_power", "hourly_price_yuan", "active"}
H5_SEAT_KEYS = {"id", "code", "site_name", "zone_label", "price_yuan", "available_now"}
H5_PAGE_KEYS = {"number", "size", "total", "has_next"}
MA_SEAT_KEYS = {"id", "code", "siteName", "siteCode", "zone", "zoneLabel", "hasPower", "priceCents", "active"}
PC_RESV_KEYS = {"id", "seat_id", "seat_code", "customer_name", "phone", "status", "start_at", "end_at"}
H5_RESV_KEYS = {"id", "seat_id", "seat_code", "customer_name", "status", "start_at", "end_at"}
MA_RESV_KEYS = {"id", "seatId", "seatCode", "customerName", "status", "startAt", "endAt", "reference"}
ISO8 = r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\+08:00$"
PC_TIME = r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}$"
REF_RE = r"^R-[0-9A-Z]{8}$"

H_UA_DESKTOP = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/120.0 Safari/537.36"}
H_UA_MOBILE = {"User-Agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 Mobile/15E148"}
H_PC = {"X-Client-Platform": "pc"}
H_H5 = {"X-Client-Platform": "h5"}
H_MA = {"X-Client-Platform": "miniapp"}


def free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


class Ctx:
    env = None
    port = None
    dsn = None
    py = sys.executable
    ws = None

    @classmethod
    def conn(cls):
        return psycopg2.connect(cls.dsn)

    @classmethod
    def q(cls, sql, args=None):
        c = cls.conn()
        try:
            c.autocommit = True
            cur = c.cursor()
            cur.execute(sql, args)
            if cur.description:
                return cur.fetchall()
            return []
        finally:
            c.close()


def http(method, path, body=None, headers=None, timeout=20, raw=None):
    h = {"Connection": "close"}
    if headers:
        h.update(headers)
    data = raw
    if body is not None:
        data = json.dumps(body, ensure_ascii=False).encode("utf-8")
        h.setdefault("Content-Type", "application/json")
    if isinstance(data, str):
        data = data.encode("utf-8")
    c = httpclient.HTTPConnection("127.0.0.1", Ctx.port, timeout=timeout)
    try:
        c.request(method, path, body=data, headers=h)
        r = c.getresponse()
        text = r.read().decode("utf-8", "replace")
        hdrs = {k.lower(): v for k, v in r.getheaders()}
        try:
            js = json.loads(text)
        except Exception:
            js = None
        return r.status, hdrs, js, text
    finally:
        c.close()


def err_code(js):
    if isinstance(js, dict):
        e = js.get("error")
        if isinstance(e, dict):
            return e.get("code")
        if isinstance(e, str):
            return e
    return None


def expected_seat_order():
    return Ctx.q("""SELECT s.id, s.code, si.code, si.name, s.zone, s.has_power, s.hourly_price_cents
                    FROM rooms_seat s JOIN rooms_site si ON si.id = s.site_id
                    WHERE s.active ORDER BY si.code, s.code, s.id""")
# ---------------------------------------------------------------- tests A
def t_A01():
    st, _, js, _ = http("GET", "/api/v1/seats/", headers=H_UA_DESKTOP)
    assert st == 200, f"status {st}"
    assert set(js.keys()) == {"count", "page", "page_size", "results"}, f"envelope keys {sorted(js.keys())}"
    assert js["count"] == 36 and js["page"] == 1 and js["page_size"] == 20, f"meta {js['count']}/{js['page']}/{js['page_size']} len={len(js['results'])}"
    r0 = js["results"][0]
    assert set(r0.keys()) == PC_SEAT_KEYS, f"item keys {sorted(r0.keys())}"
    exp = expected_seat_order()
    got = [(x["site_code"], x["code"]) for x in js["results"]]
    assert got == [(e[2], e[1]) for e in exp[:20]], "PC 列表排序应为 (site_code, code, id)"
    q = [x for x in js["results"] if x["zone"] == "quiet"][0]
    assert re.match(r"^\d+\.\d{2}$", q["hourly_price_yuan"]) and q["hourly_price_yuan"] == f"{q['hourly_price_yuan']}", "price format"
    return f"count=36 page_size=20 keys ok order ok sample_price={q['hourly_price_yuan']}"


def t_A02():
    st, _, js, _ = http("GET", "/api/v1/seats/", headers=H_UA_MOBILE)
    assert st == 200, f"status {st}"
    assert isinstance(js, dict) and "items" in js and "page" in js, f"Mobile UA 未路由到 h5 信封: {sorted(js.keys()) if isinstance(js, dict) else type(js)}"
    assert set(js["page"].keys()) == H5_PAGE_KEYS, f"page keys {sorted(js['page'].keys())}"
    assert js["page"] == {"number": 1, "size": 10, "total": 36, "has_next": True}, f"page={js['page']}"
    assert len(js["items"]) == 10, f"len {len(js['items'])}"
    assert set(js["items"][0].keys()) == H5_SEAT_KEYS, f"h5 item keys {sorted(js['items'][0].keys())}"
    return "Mobile UA → h5 信封 size=10 keys ok"


def t_A03():
    st, _, js, _ = http("GET", "/api/v1/seats/", headers={"X-Client-Platform": " H5 "})
    assert st == 200 and "items" in js, f"header ' H5 ' 未识别 status={st} {str(js)[:120]}"
    assert js["page"]["size"] == 10 and len(js["items"]) == 10, f"default size {js['page']}"
    st, _, js, _ = http("GET", "/api/v1/seats/?page_size=50&page=1", headers=H_H5)
    assert st == 200 and len(js["items"]) == 36 and js["page"]["has_next"] is False and js["page"]["size"] == 50, f"size=50 -> {js.get('page')} n={len(js.get('items', []))}"
    st, _, js, _ = http("GET", "/api/v1/seats/?page=4&page_size=10", headers=H_H5)
    assert st == 200 and len(js["items"]) == 6 and js["page"] == {"number": 4, "size": 10, "total": 36, "has_next": False}, f"page=4 -> {js.get('page')} n={len(js.get('items', []))}"
    st, _, js, _ = http("GET", "/api/v1/seats/?page=9&page_size=10", headers=H_H5)
    assert st == 200 and js["items"] == [] and js["page"]["has_next"] is False and js["page"]["number"] == 9, f"page=9 -> {js.get('page')} n={len(js.get('items', []))}"
    return "header 大小写/空格归一、默认 size=10、size=50 全量、末页 6 条 has_next=False、越界页空列表 ok"

def t_A04():
    st, _, js, _ = http("GET", "/api/v1/seats/", headers={"X-Client-Platform": "MiniApp"})
    assert st == 200, f"status {st}"
    assert js.get("code") == 0 and set(js.keys()) == {"code", "data"}, f"顶层 {sorted(js.keys())}"
    d = js["data"]
    assert set(d.keys()) == {"list", "nextCursor", "total"}, f"data keys {sorted(d.keys())}"
    assert d["total"] == 36 and len(d["list"]) == 20 and d["nextCursor"], f"total={d['total']} len={len(d['list'])} nextCursor={d['nextCursor']}"
    it = d["list"][0]
    assert set(it.keys()) == MA_SEAT_KEYS, f"miniapp item keys {sorted(it.keys())}"
    assert isinstance(it["priceCents"], int) and isinstance(it["hasPower"], bool), "priceCents int / hasPower bool"
    exp = expected_seat_order()
    for got, e in zip(d["list"], exp[:20]):
        assert got["id"] == e[0] and got["code"] == e[1] and got["siteCode"] == e[2] and got["siteName"] == e[3], "miniapp 排序/字段值与库不一致"
        assert got["zone"] == e[4] and got["zoneLabel"] == ZONE_LABELS[e[4]] and got["priceCents"] == e[6], f"zone/price mismatch {got}"
    return "code=0 data{list,nextCursor,total} camelCase priceCents int zoneLabel ok"

def t_A05():
    st, _, js, _ = http("GET", "/api/v1/seats/", headers={"X-Client-Platform": "tv"})
    assert st == 400 and err_code(js) == "unsupported_platform", f"seats: status={st} code={err_code(js)}"
    st2, _, js2, _ = http("GET", "/api/v1/reservations/", headers={"X-Client-Platform": "smart-fridge"})
    assert st2 == 400 and err_code(js2) == "unsupported_platform", f"reservations: status={st2} code={err_code(js2)}"
    return "未知平台头 → 400 unsupported_platform（seats 与 reservations 均生效）"

def t_A06():
    st, _, js, _ = http("GET", "/api/v1/seats/?page_size=51", headers=H_H5)
    assert st == 400 and err_code(js) == "invalid_page_size", f"size=51 -> {st} {err_code(js)}"
    st, _, js, _ = http("GET", "/api/v1/seats/?page_size=0", headers=H_H5)
    assert st == 400 and err_code(js) == "invalid_page_size", f"size=0 -> {st} {err_code(js)}"
    st, _, js, _ = http("GET", "/api/v1/seats/?page=0", headers=H_H5)
    assert st == 400 and err_code(js) == "invalid_page", f"page=0 -> {st} {err_code(js)}"
    st, _, js, _ = http("GET", "/api/v1/seats/?page=abc", headers=H_H5)
    assert st == 400 and err_code(js) == "invalid_page", f"page=abc -> {st} {err_code(js)}"
    st, _, js, _ = http("GET", "/api/v1/seats/?page=2&page_size=10", headers=H_H5)
    assert st == 200 and js["page"] == {"number": 2, "size": 10, "total": 36, "has_next": True} and len(js["items"]) == 10, f"page=2 -> {js.get('page')}"
    return "h5 分页越界 400 invalid_page_size/invalid_page；page=2 元数据正确"

def t_A07():
    st, _, js, _ = http("GET", "/api/v1/seats/?page_size=50", headers=H_H5)
    assert st == 200 and len(js["items"]) == 36, f"status={st} n={len(js.get('items', []))}"
    exp = expected_seat_order()
    for got, e in zip(js["items"], exp):
        assert got["id"] == e[0] and got["code"] == e[1] and got["site_name"] == e[3], "h5 排序/字段值"
        assert got["zone_label"] == ZONE_LABELS[e[4]], f"zone_label {got['zone_label']} != {ZONE_LABELS[e[4]]}"
        assert got["price_yuan"] == f"{e[6] / 100:.2f}", f"price_yuan {got['price_yuan']} != {e[6] / 100:.2f}"
    return "36 座位 zone_label 三种映射与 price_yuan 两位小数全部正确、排序一致"

def expected_available_now():
    now = datetime.now(TZ)
    rows = Ctx.q("""SELECT s.id, si.open_hour, si.close_hour,
                      EXISTS (SELECT 1 FROM rooms_reservation r WHERE r.seat_id = s.id AND r.status='booked'
                              AND r.start_at <= %s AND r.end_at > %s) AS covered
                    FROM rooms_seat s JOIN rooms_site si ON si.id = s.site_id WHERE s.active""", (now, now))
    out = {}
    for sid, oh, ch, covered in rows:
        day = now.replace(hour=0, minute=0, second=0, microsecond=0)
        o = day + timedelta(hours=oh)
        c = day + timedelta(hours=ch)
        out[sid] = (o <= now < c) and not covered
    return out, now

def t_A08():
    # 在 24 小时门店 SZ-01 取一个座位，下一条覆盖当前整点的预约（Linux 任意时刻都落在 0–24 内）
    seats = Ctx.q("""SELECT s.id FROM rooms_seat s JOIN rooms_site si ON si.id=s.site_id
                     WHERE si.code='SZ-01' ORDER BY s.code, s.id""")
    now = datetime.now(TZ)
    hour_start = now.replace(minute=0, second=0, microsecond=0)
    free = None
    for sid, in seats:
        cov = Ctx.q("""SELECT count(*) FROM rooms_reservation WHERE seat_id=%s AND status='booked'
                       AND start_at < %s AND end_at > %s""", (sid, hour_start + timedelta(hours=1), hour_start))[0][0]
        if cov == 0:
            free = sid
            break
    assert free is not None, "SZ-01 所有座位当前整点均被占用，无法构造可用性样本"
    st, _, js, _ = http("POST", "/api/v1/reservations/", body={
        "seat_id": free, "customer_name": "可用性探针", "phone": "13900001234",
        "start_at": hour_start.strftime("%Y-%m-%dT%H:%M"), "end_at": (hour_start + timedelta(hours=1)).strftime("%Y-%m-%dT%H:%M")}, headers=H_PC)
    assert st == 201, f"构造覆盖当前时刻的预约失败 status={st} {str(js)[:160]}"
    exp, now2 = expected_available_now()
    exp[free] = False
    st, _, js, _ = http("GET", "/api/v1/seats/?page_size=50", headers=H_H5)
    assert st == 200 and len(js["items"]) == 36
    bad = [(x["id"], x["available_now"], exp.get(x["id"])) for x in js["items"] if x["available_now"] != exp.get(x["id"])]
    assert not bad, f"available_now 与期望不符 {bad[:5]}"
    assert any(x["available_now"] for x in js["items"]), "至少应有座位 available_now=true"
    assert sum(1 for x in js["items"] if not x["available_now"]) >= 1
    closed = sum(1 for k, v in exp.items() if not v)
    return f"now={now2:%H:%M} 36 座位 available_now 全量对账一致（当前不可用 {closed} 个）"

def walk_miniapp(limit, max_pages=40):
    ids, cursor, pages = [], None, 0
    while True:
        pages += 1
        assert pages <= max_pages, "游标分页未收敛"
        path = f"/api/v1/seats/?limit={limit}" + (f"&cursor={urllib.parse.quote(cursor, safe='')}" if cursor else "")
        st, _, js, _ = http("GET", path, headers=H_MA)
        assert st == 200 and js.get("code") == 0, f"page {pages}: status={st} body={str(js)[:160]}"
        d = js["data"]
        page_ids = [x["id"] for x in d["list"]]
        ids += page_ids
        if not page_ids or d["nextCursor"] in (None, ""):
            break
        assert d["nextCursor"] != cursor, "nextCursor 未前进"
        cursor = d["nextCursor"]
    return ids, pages

def t_A09():
    exp = [e[0] for e in expected_seat_order()]
    ids, pages = walk_miniapp(7)
    assert len(ids) == len(set(ids)), f"游标分页出现重复 id（{len(ids)} 条，去重后 {len(set(ids))}）"
    assert ids == exp, f"游标分页顺序/集合不符：got {len(ids)} 条，期望 {len(exp)} 条；首差 {next(((i, a, b) for i, (a, b) in enumerate(zip(ids, exp)) if a != b), None)}"
    st, _, js, _ = http("GET", "/api/v1/seats/", headers=H_MA)
    assert st == 200 and len(js["data"]["list"]) == 20 and js["data"]["nextCursor"], "默认 limit 应为 20"
    return f"limit=7 → {pages} 页，36 个 id 无重无漏且顺序 = (site_code, code, id)；默认 limit=20"

def t_A10():
    for bad in ("!!!not-a-cursor!!!", "eyJub3BlIjoxfQ=="):
        st, _, js, _ = http("GET", f"/api/v1/seats/?limit=7&cursor={urllib.parse.quote(bad, safe='')}", headers=H_MA)
        assert st == 400 and err_code(js) == "invalid_cursor", f"cursor={bad!r} -> status={st} code={err_code(js)}"
    st, _, js, _ = http("GET", "/api/v1/seats/?limit=51", headers=H_MA)
    assert st == 400 and err_code(js) == "invalid_page_size", f"limit=51 -> {st} {err_code(js)}"
    st, _, js, _ = http("GET", "/api/v1/seats/?limit=0", headers=H_MA)
    assert st == 400 and err_code(js) == "invalid_page_size", f"limit=0 -> {st} {err_code(js)}"
    return "非法/伪造 cursor → 400 invalid_cursor；limit 越界 → 400 invalid_page_size"

def t_A11():
    st, _, js, _ = http("GET", "/api/v1/reservations/?date=2026-12-27", headers=H_MA)
    assert st == 200 and js.get("code") == 0, f"miniapp status={st} body={str(js)[:160]}"
    lst = js["data"]["list"]
    assert len(lst) == 8 and js["data"]["total"] == 8, f"len={len(lst)} total={js['data'].get('total')}"
    for it in lst:
        assert set(it.keys()) == MA_RESV_KEYS, f"miniapp 预约字段 {sorted(it.keys())}"
        assert re.match(ISO8, it["startAt"]) and re.match(ISO8, it["endAt"]), f"时间需 ISO8601 +08:00: {it['startAt']} / {it['endAt']}"
        assert re.match(REF_RE, it["reference"]), f"reference 格式 {it['reference']}"
    db = Ctx.q("SELECT id, start_at FROM rooms_reservation WHERE reference='R-SEED0000'")[0]
    exp_local = db[1].astimezone(TZ).strftime("%Y-%m-%dT%H:%M:%S+08:00")
    got = [x for x in lst if x["id"] == db[0]][0]
    assert got["startAt"] == exp_local, f"startAt {got['startAt']} != 库里应为 {exp_local}"
    st, _, js2, _ = http("GET", "/api/v1/reservations/?date=2026-12-27", headers=H_H5)
    assert st == 200 and len(js2["items"]) == 8, f"h5 list status={st} n={len(js2.get('items', []))}"
    for it in js2["items"]:
        assert set(it.keys()) == H5_RESV_KEYS, f"h5 预约字段应去掉 phone: {sorted(it.keys())}"
        assert re.match(ISO8, it["start_at"]) and re.match(ISO8, it["end_at"]), f"h5 时间格式 {it['start_at']}"
    return "miniapp 8 条预约 camelCase/ISO+08:00/reference 正确；h5 精简投影（无 phone）"

def t_A12():
    seats = Ctx.q("""SELECT s.id, s.code FROM rooms_seat s JOIN rooms_site si ON si.id=s.site_id
                     WHERE si.code='SZ-01' ORDER BY s.code, s.id""")
    sid, scode = seats[-1]
    body = {"seatId": sid, "customerName": "跨端测试同学", "phone": "13912345678",
            "startAt": "2026-12-29T09:00:00+08:00", "endAt": "2026-12-29T11:00:00+08:00"}
    st, _, js, _ = http("POST", "/api/v1/reservations/", body=body, headers=H_MA)
    assert st == 201 and js.get("code") == 0, f"status={st} body={str(js)[:200]}"
    rv = js["data"]["reservation"]
    assert set(rv.keys()) == MA_RESV_KEYS, f"reservation keys {sorted(rv.keys())}"
    assert rv["seatId"] == sid and rv["seatCode"] == scode and rv["status"] == "booked", f"{rv}"
    assert rv["startAt"] == "2026-12-29T09:00:00+08:00" and rv["endAt"] == "2026-12-29T11:00:00+08:00", f"times {rv['startAt']} / {rv['endAt']}"
    assert re.match(REF_RE, rv["reference"]), f"reference {rv['reference']}"
    row = Ctx.q("SELECT start_at AT TIME ZONE 'UTC', end_at AT TIME ZONE 'UTC', source, status FROM rooms_reservation WHERE id=%s", (rv["id"],))[0]
    assert row[0].hour == 1 and row[1].hour == 3 and row[0].day == 29, f"入库 UTC 时间 {row[:2]} 应为 01:00Z–03:00Z"
    assert row[2] == "miniapp" and row[3] == "booked", f"source={row[2]} status={row[3]}"
    st, _, js2, _ = http("GET", "/api/v1/reservations/?date=2026-12-29", headers=H_MA)
    assert st == 200 and any(x["id"] == rv["id"] for x in js2["data"]["list"]), "新建预约未出现在 miniapp 当日列表"
    return f"miniapp camelCase 入参 → 201，入库 UTC 01:00–03:00Z source=miniapp，列表可见 ref={rv['reference']}"

def _first_seat(site_code, idx=0):
    rows = Ctx.q("""SELECT s.id FROM rooms_seat s JOIN rooms_site si ON si.id=s.site_id WHERE si.code=%s ORDER BY s.code, s.id""", (site_code,))
    return rows[idx][0]

def t_A13():
    sid = _first_seat("SZ-01", 5)
    st, _, js, _ = http("POST", "/api/v1/reservations/", body={"seat_id": sid, "customer_name": "边界", "phone": "13800001111", "start_at": "2026-12-29T14:00", "end_at": "2026-12-29T14:00"}, headers=H_H5)
    assert st == 400 and err_code(js) == "invalid_range", f"h5 end==start -> {st} {err_code(js)}"
    st, _, js, _ = http("POST", "/api/v1/reservations/", body={"seatId": sid, "customerName": "边界", "phone": "13800001111", "startAt": "2026-12-29T15:00:00+08:00", "endAt": "2026-12-29T14:00:00+08:00"}, headers=H_MA)
    assert st == 400 and err_code(js) == "invalid_range", f"miniapp end<start -> {st} {err_code(js)}"
    row = Ctx.q("SELECT count(*) FROM rooms_reservation WHERE seat_id=%s AND start_at >= '2026-12-29T00:00:00+08:00'", (sid,))[0][0]
    assert row == 0, f"非法请求不应入库，实际 {row} 行"
    return "h5 / miniapp end≤start → 400 invalid_range 且未入库"

