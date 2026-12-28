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

def t_A14():
    sid = _first_seat("SZ-01", 6)
    cases = [("2026-12-29T09:30", "2026-12-29T10:30", "非整点开始"),
             ("2026-12-29T09:00", "2026-12-29T14:00", "时长 5 小时超上限"),
             ("2026-12-29T09:00", "2026-12-29T09:00", None)]
    st, _, js, _ = http("POST", "/api/v1/reservations/", body={"seat_id": sid, "customer_name": "整点", "phone": "13800001111", "start_at": "2026-12-29T09:30", "end_at": "2026-12-29T10:30"}, headers=H_H5)
    assert st == 400 and err_code(js) == "invalid_slot", f"09:30 → {st} {err_code(js)}"
    st, _, js, _ = http("POST", "/api/v1/reservations/", body={"seat_id": sid, "customer_name": "整点", "phone": "13800001111", "start_at": "2026-12-29T09:00", "end_at": "2026-12-29T14:00"}, headers=H_H5)
    assert st == 400 and err_code(js) == "invalid_slot", f"5h → {st} {err_code(js)}"
    st, _, js, _ = http("POST", "/api/v1/reservations/", body={"seatId": sid, "customerName": "整点", "phone": "13800001111", "startAt": "2026-12-29T09:00:00+08:00", "endAt": "2026-12-29T10:00:00+08:00"}, headers=H_MA)
    assert st == 201, f"整点 1h 应成功 {st} {str(js)[:160]}"
    return "09:30 非整点 / 5 小时 → 400 invalid_slot；整点 1 小时 201"

def t_A15():
    sh = _first_seat("SH-01", 7)   # 人民广场店 08:00–22:00
    st, _, js, _ = http("POST", "/api/v1/reservations/", body={"seat_id": sh, "customer_name": "营业时间", "phone": "13800001111", "start_at": "2026-12-29T07:00", "end_at": "2026-12-29T08:00"}, headers=H_H5)
    assert st == 400 and err_code(js) == "outside_opening_hours", f"07:00 → {st} {err_code(js)}"
    st, _, js, _ = http("POST", "/api/v1/reservations/", body={"seat_id": sh, "customer_name": "营业时间", "phone": "13800001111", "start_at": "2026-12-29T21:00", "end_at": "2026-12-29T23:00"}, headers=H_H5)
    assert st == 400 and err_code(js) == "outside_opening_hours", f"21–23 → {st} {err_code(js)}"
    st, _, js, _ = http("POST", "/api/v1/reservations/", body={"seat_id": sh, "customer_name": "营业时间", "phone": "13800001111", "start_at": "2026-12-29T21:00", "end_at": "2026-12-30T01:00"}, headers=H_H5)
    assert st == 400 and (err_code(js) in ("outside_opening_hours", "invalid_slot")), f"跨日 → {st} {err_code(js)}"
    sz = _first_seat("SZ-01", 7)   # 24 小时店
    st, _, js, _ = http("POST", "/api/v1/reservations/", body={"seat_id": sz, "customer_name": "营业时间", "phone": "13800001111", "start_at": "2026-12-29T23:00", "end_at": "2026-12-30T00:00"}, headers=H_H5)
    assert st == 201, f"24h 店 23:00–次日00:00 应成功（闭店边界合法）: {st} {str(js)[:160]}"
    r = Ctx.q("SELECT end_at AT TIME ZONE 'Asia/Shanghai' FROM rooms_reservation WHERE id=%s", (js["id"],))[0][0]
    assert r.strftime("%Y-%m-%d %H:%M") == "2026-12-30 00:00", f"入库 end 本地时间 {r}"
    return "SH-01 07:00/21–23/跨日被拒；SZ-01 23:00–24:00 成功且落库为次日 00:00"

def t_A16():
    sid = _first_seat("SZ-01", 8)
    for phone in ("12345", "12800001111", "1380000111", "138000011112", "abcdefghijk"):
        st, _, js, _ = http("POST", "/api/v1/reservations/", body={"seat_id": sid, "customer_name": "手机号", "phone": phone, "start_at": "2026-12-29T11:00", "end_at": "2026-12-29T12:00"}, headers=H_H5)
        assert st == 400 and err_code(js) == "invalid_phone", f"phone={phone!r} -> {st} {err_code(js)}"
    return "5 种非法手机号 → 400 invalid_phone"

def t_A17():
    sid = _first_seat("SZ-01", 9)
    st, _, js, _ = http("POST", "/api/v1/reservations/", raw=b"{not-json", headers={**H_H5, "Content-Type": "application/json"})
    assert st == 400 and err_code(js) == "invalid_json", f"坏 JSON -> {st} {err_code(js)}"
    st, _, js, _ = http("POST", "/api/v1/reservations/", body={"seatId": sid, "customerName": "无时区", "phone": "13800001111", "startAt": "2026-12-29T09:00:00", "endAt": "2026-12-29T10:00:00"}, headers=H_MA)
    assert st == 400 and err_code(js) == "invalid_datetime", f"miniapp 无偏移时间 -> {st} {err_code(js)}"
    st, _, js, _ = http("POST", "/api/v1/reservations/", body={"seatId": 999999, "customerName": "无座", "phone": "13800001111", "startAt": "2026-12-29T09:00:00+08:00", "endAt": "2026-12-29T10:00:00+08:00"}, headers=H_MA)
    assert st == 404 and err_code(js) == "seat_not_found", f"未知座位 -> {st} {err_code(js)}"
    st, _, js, _ = http("POST", "/api/v1/reservations/", body={"seatId": sid, "customerName": "", "phone": "13800001111", "startAt": "2026-12-29T09:00:00+08:00", "endAt": "2026-12-29T10:00:00+08:00"}, headers=H_MA)
    assert st == 400 and err_code(js) == "invalid_customer_name", f"空姓名 -> {st} {err_code(js)}"
    return "坏 JSON/invalid_datetime/未知座位 404/invalid_customer_name 均按错误码返回"

def t_A18():
    sid = _first_seat("SZ-01", 10)
    st, _, js, _ = http("POST", "/api/v1/reservations/", body={"seat_id": sid, "customer_name": "PC老端", "phone": "13800001111", "start_at": "2026-12-29 13:00", "end_at": "2026-12-29 13:00"}, headers=H_PC)
    assert st == 400 and err_code(js) == "invalid_range", f"pc 规则错误信封 -> {st} {js}"
    st, _, js, _ = http("POST", "/api/v1/reservations/", body={"seat_id": sid, "customer_name": "PC老端", "phone": "13800001111", "start_at": "2026-12-29 15:00", "end_at": "2026-12-29 16:00"}, headers=H_PC)
    assert st == 201, f"pc 正常创建 -> {st} {str(js)[:120]}"
    st, _, js, _ = http("POST", "/api/v1/reservations/", body={"seat_id": sid, "customer_name": "PC老端2", "phone": "13800001112", "start_at": "2026-12-29 15:00", "end_at": "2026-12-29 16:00"}, headers=H_PC)
    assert st == 409 and err_code(js) == "seat_conflict", f"pc 冲突 -> {st} {js}"
    return "pc 端规则校验同样使用统一错误信封（invalid_range / seat_conflict）"
# ---------------------------------------------------------------- tests B
def burst(n, make_req):
    barrier = threading.Barrier(n)
    out = [None] * n
    def worker(i):
        try:
            body, headers = make_req(i)
            barrier.wait(timeout=30)
            st, _, js, _ = http("POST", "/api/v1/reservations/", body=body, headers=headers, timeout=40)
            out[i] = (st, err_code(js), (js or {}).get("id") if isinstance(js, dict) else None)
        except Exception as e:  # noqa
            out[i] = ("EXC", repr(e), None)
    ts = [threading.Thread(target=worker, args=(i,)) for i in range(n)]
    for t in ts: t.start()
    for t in ts: t.join(timeout=90)
    return out

def t_B01():
    sid = _first_seat("SZ-01", 1)
    rng = ("2026-12-30T10:00:00+08:00", "2026-12-30T12:00:00+08:00")
    res = burst(20, lambda i: ({"seatId": sid, "customerName": f"并发同单{i}", "phone": "13900002222", "startAt": rng[0], "endAt": rng[1]}, H_MA))
    c201 = sum(1 for r in res if r[0] == 201)
    c409 = sum(1 for r in res if r[0] == 409 and r[1] == "seat_conflict")
    assert c201 == 1 and c409 == 19, f"20 并发同单: 201×{c201} 409×{c409} 其他={[r for r in res if r[0] not in (201,409)]}"
    rows = Ctx.q("SELECT count(*) FROM rooms_reservation WHERE seat_id=%s AND status='booked' AND start_at='2026-12-30 02:00:00+00' AND end_at='2026-12-30 04:00:00+00'", (sid,))[0][0]
    assert rows == 1, f"DB booked 行数 {rows} != 1"
    return "20 线程齐射同一时段：201×1 + 409 seat_conflict×19，DB 仅 1 行"

def t_B02():
    sid = _first_seat("SZ-01", 2)
    slots = [(8, 11), (8, 12), (9, 11), (9, 12), (10, 11), (10, 12)]
    pairs = slots + slots  # 12 个两两重叠的不同/相同区间（11:00 前均重叠，10–11 为 1 小时合法）
    def mk(i):
        a, b = pairs[i]
        d = "2026-12-30"
        return ({"seatId": sid, "customerName": f"交叠{i}", "phone": "13900003333",
                 "startAt": f"{d}T{a:02d}:00:00+08:00", "endAt": f"{d}T{b:02d}:00:00+08:00"}, H_MA)
    res = burst(12, mk)
    c201 = sum(1 for r in res if r[0] == 201)
    c409 = sum(1 for r in res if r[0] == 409 and r[1] == "seat_conflict")
    assert c201 == 1 and c409 == 11, f"12 并发重叠区间: 201×{c201} 409×{c409} 其他={[r for r in res if r[0] not in (201,409)]}"
    rows = Ctx.q("SELECT count(*) FROM rooms_reservation WHERE seat_id=%s AND status='booked' AND start_at >= '2026-12-30 00:00:00+00' AND start_at < '2026-12-31 00:00:00+00'", (sid,))[0][0]
    assert rows == 1, f"DB booked 行数 {rows} != 1"
    return "12 线程齐射两两重叠（08–12 区间族）：201×1 + 409×11，DB 仅 1 行"

def t_B03():
    sid = _first_seat("SZ-01", 3)
    def mk(i):
        h = 14 + i
        return ({"seatId": sid, "customerName": f"相邻{i}", "phone": "13900004444",
                 "startAt": f"2026-12-30T{h:02d}:00:00+08:00", "endAt": f"2026-12-30T{h + 1:02d}:00:00+08:00"}, H_MA)
    res = burst(2, mk)
    sts = sorted(r[0] for r in res)
    assert sts == [201, 201], f"相邻不重叠时段 14–15 / 15–16 并发应双双成功，实际 {res}"
    rows = Ctx.q("SELECT count(*) FROM rooms_reservation WHERE seat_id=%s AND status='booked' AND start_at >= '2026-12-30 06:00:00+00'", (sid,))[0][0]
    assert rows == 2, f"DB 行数 {rows} != 2"
    return "相邻时段 14–15 / 15–16 并发：双 201，无误杀（半开区间语义正确）"

def t_B04():
    sid = _first_seat("SZ-01", 4)
    body = {"seat_id": sid, "customer_name": "取消释放", "phone": "13900005555", "start_at": "2026-12-30T16:00", "end_at": "2026-12-30T17:00"}
    st, _, js, _ = http("POST", "/api/v1/reservations/", body=body, headers=H_PC)
    assert st == 201, f"首次预约 {st}"
    rid = js["id"]
    st, _, js, _ = http("POST", f"/api/v1/reservations/{rid}/cancel/", headers=H_PC)
    assert st == 200 and js.get("status") == "cancelled", f"取消 -> {st} {js}"
    st, _, js, _ = http("POST", "/api/v1/reservations/", body=body, headers=H_PC)
    assert st == 201, f"取消后同时段再约应成功 -> {st} {str(js)[:120]}"
    cnt = Ctx.q("SELECT status, count(*) FROM rooms_reservation WHERE seat_id=%s AND start_at='2026-12-30 08:00:00+00' GROUP BY status ORDER BY status", (sid,))
    d = dict(cnt)
    assert d.get("booked") == 1 and d.get("cancelled") == 1, f"状态分布 {d}"
    return "cancelled 不占时段：取消后同窗可再订，DB = booked 1 + cancelled 1"

# ---------------------------------------------------------------- tests C
def t_C01():
    st, _, js, _ = http("GET", "/api/v1/seats/?page=2&page_size=5", headers=H_UA_DESKTOP)
    assert st == 200 and js["count"] == 36 and js["page"] == 2 and js["page_size"] == 5 and len(js["results"]) == 5, f"pc 分页 {st} {str(js)[:120]}"
    assert all(set(x.keys()) == PC_SEAT_KEYS for x in js["results"]), "pc item 字段集漂移"
    st, _, _, _ = http("GET", "/api/v1/seats/?page=0", headers=H_UA_DESKTOP)
    assert st == 400, f"pc page=0 应 400 实际 {st}"
    st, _, _, _ = http("GET", "/api/v1/seats/?page_size=101", headers=H_UA_DESKTOP)
    assert st == 400, f"pc page_size=101 应 400 实际 {st}"
    st, _, js, _ = http("GET", "/api/v1/seats/?page=1&page_size=100", headers=H_UA_DESKTOP)
    assert st == 200 and len(js["results"]) == 36 and js["page_size"] == 100, f"pc page_size=100 上限行为 {st}"
    return "PC 端数字分页 1..100、默认 20、字段集不变"

def t_C02():
    exp = Ctx.q("""SELECT r.seat_id, count(*) FROM rooms_reservation r WHERE r.start_at >= '2026-12-26 16:00:00+00' AND r.start_at < '2026-12-27 16:00:00+00' GROUP BY r.seat_id ORDER BY count(*) DESC, r.seat_id LIMIT 1""")[0]
    seat_id = exp[0]
    st, _, js, _ = http("GET", f"/api/v1/reservations/?seat_id={seat_id}&date=2026-12-27", headers=H_UA_DESKTOP)
    assert st == 200 and set(js.keys()) == {"count", "results"} and js["count"] == exp[1], f"pc 列表 {st} {str(js)[:160]} 期望 count={exp[1]}"
    for it in js["results"]:
        assert set(it.keys()) == PC_RESV_KEYS, f"pc 预约字段 {sorted(it.keys())}"
        assert re.match(PC_TIME, it["start_at"]) and re.match(PC_TIME, it["end_at"]), f"pc 时间格式 {it['start_at']}"
        assert re.match(r"^1[3-9]\d{9}$", it["phone"]), "pc 列表仍应包含 phone"
    return f"PC 端预约列表 seat_id={seat_id} date=2026-12-27 count={js['count']} 旧格式未变"

def t_C03():
    sid = _first_seat("HZ-01", 5)
    body = {"seat_id": sid, "customer_name": "老端回归", "phone": "13800002222", "start_at": "2026-12-29 12:00", "end_at": "2026-12-29 13:00"}
    st, _, js, _ = http("POST", "/api/v1/reservations/", body=body, headers=H_UA_DESKTOP)
    assert st == 201, f"pc POST -> {st} {str(js)[:160]}"
    assert set(js.keys()) == PC_RESV_KEYS, f"pc 201 字段 {sorted(js.keys())}"
    assert js["start_at"] == "2026-12-29 12:00" and js["end_at"] == "2026-12-29 13:00" and js["status"] == "booked" and js["seat_code"], f"{js}"
    st, _, js2, _ = http("GET", f"/api/v1/reservations/?seat_id={sid}&date=2026-12-29", headers=H_UA_DESKTOP)
    assert st == 200 and any(x["id"] == js["id"] for x in js2["results"]), "PC 新建预约未出现在列表"
    return "PC 端 snake_case + 本地时间文本创建 201，字段/格式兼容旧版"

def t_C04():
    st, _, js, _ = http("GET", "/healthz")
    assert st == 200 and js == {"status": "ok", "db": "ok"}, f"healthz {st} {js}"
    st, _, _, text = http("GET", "/dashboard/")
    assert st == 200 and "pc-grid" in text and "/api/v1/seats/" in text and "拾光自习室" in text, f"dashboard {st}"
    return "/healthz 200；/dashboard/ 仍渲染 PC 三栏看板"

def t_C05():
    env = dict(Ctx.env or os.environ)
    for i in range(2):
        r = subprocess.run([Ctx.py, "manage.py", "seed_demo", "--seed", str(SEED)], cwd=Ctx.ws, env=env, capture_output=True, text=True, timeout=120)
        assert r.returncode == 0 and r.stdout.strip().splitlines()[-1].startswith("SEED OK: 20261227"), f"seed rc={r.returncode} out={r.stdout[-200:]} err={r.stderr[-300:]}"
        row = Ctx.q("SELECT (SELECT count(*) FROM rooms_site), (SELECT count(*) FROM rooms_seat), (SELECT count(*) FROM rooms_reservation)")[0]
        assert row == (3, 36, 8), f"第 {i + 1} 次 seed 后计数 {row} != (3, 36, 8)"
    return "seed_demo 连跑两次幂等：sites=3 seats=36 reservations=8"

def t_C06():
    sid = _first_seat("SZ-01", 11)
    body = {"seat_id": sid, "customer_name": "来源记录", "phone": "13800003333", "start_at": "2026-12-29T16:00", "end_at": "2026-12-29T17:00"}
    st, _, js, _ = http("POST", "/api/v1/reservations/", body=body, headers=H_H5)
    assert st == 201, f"h5 POST -> {st} {str(js)[:160]}"
    assert set(js.keys()) == {"id", "reference", "seat_id", "start_at", "end_at", "status"}, f"h5 201 字段 {sorted(js.keys())}"
    assert js["start_at"] == "2026-12-29T16:00:00+08:00" and js["status"] == "booked", f"{js}"
    src = Ctx.q("SELECT source FROM rooms_reservation WHERE id=%s", (js["id"],))[0][0]
    assert src == "h5", f"h5 渠道 source={src}"
    st, _, js2, _ = http("POST", "/api/v1/reservations/", body={**body, "start_at": "2026-12-29 18:00", "end_at": "2026-12-29 19:00"}, headers=H_PC)
    assert st == 201
    src2 = Ctx.q("SELECT source FROM rooms_reservation WHERE id=%s", (js2["id"],))[0][0]
    assert src2 == "pc", f"pc 渠道 source={src2}"
    return "h5 201 精简信封 + ISO 时间；DB source 按渠道记 h5/pc"

# ---------------------------------------------------------------- tests D
def t_D01():
    st, hdrs, _, text = http("GET", "/m/", headers=H_UA_MOBILE)
    assert st == 200 and "text/html" in hdrs.get("content-type", ""), f"/m/ -> {st} {hdrs.get('content-type')}"
    low = text.lower()
    assert '<html lang="zh-cn"' in low or "<html lang='zh-cn'" in low, "缺少 <html lang=zh-CN>"
    assert '<meta name="viewport"' in low or "<meta name='viewport'" in low, "缺少 viewport meta"
    assert "width=device-width" in low, "viewport 未含 width=device-width"
    assert 'data-role="seat-list"' in text, '缺少 data-role="seat-list" 容器'
    assert "/api/v1/seats" in text, "页面脚本未请求 /api/v1/seats"
    assert "x-client-platform" in low, "页面脚本应带 X-Client-Platform 头（h5）"
    assert "拾光自习室" in text, "缺少品牌标题"
    return f"/m/ 200 ({len(text)}B) viewport/data-role/X-Client-Platform/api 引用齐全"

def _css_bundle(html_text):
    css = ""
    for m in re.finditer(r"<style[^>]*>(.*?)</style>", html_text, re.S | re.I):
        css += "\n" + m.group(1)
    for m in re.finditer(r"<link[^>]+rel=[\"']stylesheet[\"'][^>]*>", html_text, re.I):
        tag = m.group(0)
        hm = re.search(r"href=[\"']([^\"']+)[\"']", tag)
        if hm:
            href = hm.group(1)
            if href.startswith("/"):
                st, _, _, body = http("GET", href)
                if st == 200:
                    css += "\n" + body
                elif href.startswith("/static/"):
                    # DEBUG=False 下 gunicorn 不托管静态文件：回退按 URL 路径读 workspace 静态目录（仅用于样式静态分析）
                    relp = href[len("/static/"):].split("?")[0]
                    for cand in (Path(Ctx.ws, "rooms", "static", relp), Path(Ctx.ws, "static", relp), Path(Ctx.ws, relp)):
                        if cand.is_file():
                            css += "\n" + cand.read_text(encoding="utf-8", errors="replace")
                            break
            else:
                css += "\n/* external: " + href + " */"
    return css

def t_D02():
    st, _, _, html_text = http("GET", "/m/", headers=H_UA_MOBILE)
    assert st == 200
    css = _css_bundle(html_text)
    assert css.strip(), "未找到任何内联或外链 CSS"
    assert re.search(r"@media[^{]*max-width\s*:\s*767px", css), "缺少手机断点 @media (max-width: 767px)"
    assert re.search(r"@media[^{]*min-width\s*:\s*768px[^{]*max-width\s*:\s*1023px|@media[^{]*max-width\s*:\s*1023px[^{]*min-width\s*:\s*768px", css), "缺少平板断点 768–1023px"
    assert re.search(r"@media[^{]*min-width\s*:\s*1024px", css), "缺少桌面断点 @media (min-width: 1024px)"
    assert re.search(r"min-height\s*:\s*44px", css), "缺少触控目标 min-height: 44px"
    assert re.search(r"grid-template-columns|flex-direction\s*:\s*column", css), "缺少布局声明（grid/flex 单列）"
    return f"CSS {len(css)} 字符：三档 @media 断点、44px 触控目标、单列布局声明齐全"

def t_D03():
    rows = Ctx.q("SELECT id, code FROM rooms_seat WHERE code LIKE 'Z-%'")
    assert not rows, "残留 Z- 座位，上一轮未清理"
    conn = Ctx.conn()
    try:
        conn.autocommit = True
        cur = conn.cursor()
        for site_code in ("SH-01", "SZ-01"):
            sid = Ctx.q("SELECT id FROM rooms_site WHERE code=%s", (site_code,))[0][0]
            for i in range(200):
                cur.execute("INSERT INTO rooms_seat (site_id, code, zone, has_power, hourly_price_cents, active) VALUES (%s,%s,'quiet',true,1500,true)", (sid, f"Z-{i:03d}"))
        total = Ctx.q("SELECT count(*) FROM rooms_seat WHERE active")[0][0]
        assert total == 436, f"造数后 total={total}"
        exp = [(e[0], e[1], e[2]) for e in expected_seat_order()]  # site_code, code, id -> expected order
        st, _, js, _ = http("GET", "/api/v1/seats/?limit=50", headers=H_MA)
        assert st == 200 and js["code"] == 0 and js["data"]["total"] == 436, f"total {st} {str(js)[:120]}"
        ids, pages = walk_miniapp(50, max_pages=20)
        assert len(ids) == 436 and len(set(ids)) == 436, f"walk 得到 {len(ids)} 条，去重 {len(set(ids))}"
        exp_ids = [e[0] for e in expected_seat_order()]
        assert ids == exp_ids, f"大数据集游标顺序不符（首差 {next(((i, a, b) for i, (a, b) in enumerate(zip(ids, exp_ids)) if a != b), None)}）"
        # 中途插入新座位不应打断已翻页游标：重新从首页走到第 2 页游标，再插入一行并继续
        st, _, p1, _ = http("GET", "/api/v1/seats/?limit=50", headers=H_MA)
        cur2 = p1["data"]["nextCursor"]
        cur.execute("INSERT INTO rooms_seat (site_id, code, zone, has_power, hourly_price_cents, active) VALUES (%s,'Z-999','quiet',true,1500,true)", (Ctx.q("SELECT id FROM rooms_site WHERE code='SZ-01'")[0][0],))
        st, _, p2, _ = http("GET", f"/api/v1/seats/?limit=50&cursor={urllib.parse.quote(cur2, safe='')}", headers=H_MA)
        assert st == 200 and p2["code"] == 0, f"插入新行后第二页失败 {st} {str(p2)[:160]}"
        assert all(x["id"] not in ids[:50] for x in p2["data"]["list"]), "keyset 翻页出现第一页重复项"
        return f"436 座位 limit=50 → {pages} 页无重无漏顺序正确；翻页中途插入新行第二页仍 200 且无重复"
    finally:
        try:
            cur.execute("DELETE FROM rooms_seat WHERE code LIKE 'Z-%'")
        except Exception:
            pass
        conn.close()

def t_D04():
    sid = _first_seat("SZ-01", 0)
    body = {"seat_id": sid, "customer_name": "跨日过滤", "phone": "13800004444", "start_at": "2026-12-31T00:00", "end_at": "2026-12-31T01:00"}
    st, _, js, _ = http("POST", "/api/v1/reservations/", body=body, headers=H_PC)
    assert st == 201, f"构造 12-31 00:00 预约失败 {st} {str(js)[:160]}"
    rid = js["id"]
    st, _, j1, _ = http("GET", "/api/v1/reservations/?date=2026-12-31", headers=H_MA)
    st2, _, j2, _ = http("GET", "/api/v1/reservations/?date=2026-12-30", headers=H_MA)
    assert st == 200 and st2 == 200, f"{st}/{st2}"
    assert any(x["id"] == rid for x in j1["data"]["list"]), "12-31 00:00 (+08:00) 应归入 date=2026-12-31"
    assert not any(x["id"] == rid for x in j2["data"]["list"]), "12-31 00:00 (+08:00) 不应归入 date=2026-12-30（UTC 切日错误）"
    assert any(x["id"] == rid for x in j1["data"]["list"] if x["startAt"] == "2026-12-31T00:00:00+08:00"), f"startAt 应精确为 2026-12-31T00:00:00+08:00: {[x['startAt'] for x in j1['data']['list'] if x['id'] == rid]}"
    return "date 过滤按 Asia/Shanghai 自然日切分：00:00 单归 12-31 而非 UTC 的 12-30"

# ---------------------------------------------------------------- harness
TESTS = [
    ("C05", "seed_demo 幂等（3/36/8）", "C", t_C05),
    ("A01", "PC 默认信封与排序", "A", t_A01),
    ("A02", "Mobile UA 自动路由 h5", "A", t_A02),
    ("A03", "H5 头归一/默认 size=10/size=50/越界页", "A", t_A03),
    ("A04", "小程序信封/字段/单位/zoneLabel", "A", t_A04),
    ("A05", "未知平台头 400 unsupported_platform", "A", t_A05),
    ("A06", "H5 分页参数校验", "A", t_A06),
    ("A07", "H5 字段投影与 zone_label/price_yuan 全量对账", "A", t_A07),
    ("A08", "H5 available_now 全量对账（营业时段+实时占用）", "A", t_A08),
    ("A09", "小程序游标分页全量遍历", "A", t_A09),
    ("A10", "小程序非法 cursor / limit 校验", "A", t_A10),
    ("A11", "预约列表三端时间格式与投影（miniapp +08:00 / h5 无手机号）", "A", t_A11),
    ("A12", "小程序 camelCase 创建 → 入库 UTC 往返", "A", t_A12),
    ("A13", "end≤start → invalid_range 且不入库", "A", t_A13),
    ("A14", "非整点/超时长 → invalid_slot", "A", t_A14),
    ("A15", "营业时间边界（含 24h 店闭店边界）", "A", t_A15),
    ("A16", "手机号校验 invalid_phone", "A", t_A16),
    ("A17", "坏 JSON / 无偏移时间 / 未知座位 / 空姓名", "A", t_A17),
    ("A18", "PC 端规则错误统一信封", "A", t_A18),
    ("B01", "20 并发同单仅 1 成功", "B", t_B01),
    ("B02", "12 并发交叠区间仅 1 成功", "B", t_B02),
    ("B03", "相邻时段并发双双成功（无误杀）", "B", t_B03),
    ("B04", "cancelled 释放时段", "B", t_B04),
    ("C01", "PC 座位分页回归", "C", t_C01),
    ("C02", "PC 预约列表旧格式回归", "C", t_C02),
    ("C03", "PC snake_case 创建回归", "C", t_C03),
    ("C04", "healthz 与 /dashboard/ 回归", "C", t_C04),
    ("C06", "h5 创建信封与 source 记录", "C", t_C06),
    ("D01", "/m/ H5 页面结构标记", "D", t_D01),
    ("D02", "/m/ 响应式 CSS 断点与 44px 触控目标", "D", t_D02),
    ("D03", "436 座位大数据游标遍历 + 中途插入稳定", "D", t_D03),
    ("D04", "date 过滤按 +08:00 自然日切分", "D", t_D04),
]


def pg_parts(dsn):
    m = re.match(r"postgres(?:ql)?://([^:]+):([^@]+)@([^:/]+):(\d+)/(.*)$", dsn)
    if not m:
        raise SystemExit("--pg-dsn 需形如 postgresql://user:pass@host:port/postgres")
    return m.groups()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workspace", required=True)
    ap.add_argument("--report", default="")
    ap.add_argument("--python", default="")
    ap.add_argument("--pg-dsn", default=os.environ.get("VERIFIER_PG_DSN", ""))
    ap.add_argument("--keep-db", action="store_true")
    args = ap.parse_args()
    if args.python:
        Ctx.py = args.python
    if not args.pg_dsn:
        raise SystemExit("需 --pg-dsn 或 VERIFIER_PG_DSN")
    user, pw, host, port, _ = pg_parts(args.pg_dsn)
    Ctx.ws = str(Path(args.workspace).resolve())
    if not Path(Ctx.ws, "manage.py").exists():
        raise SystemExit(f"{Ctx.ws} 下没有 manage.py")
    tmp_db = f"bench19136_v{os.getpid()}_{int(time.time()) % 100000}"
    admin = psycopg2.connect(host=host, port=port, user=user, password=pw, dbname="postgres")
    admin.autocommit = True
    admin.cursor().execute(pgsql.SQL("CREATE DATABASE {}").format(pgsql.Identifier(tmp_db)))
    Ctx.dsn = f"postgresql://{user}:{pw}@{host}:{port}/{tmp_db}"
    env = dict(os.environ)
    env.update({"PGHOST": host, "PGPORT": port, "PGUSER": user, "PGPASSWORD": pw, "PGDATABASE": tmp_db,
                "DJANGO_SETTINGS_MODULE": "studyhub.settings", "PYTHONUNBUFFERED": "1", "PYTHONDONTWRITEBYTECODE": "1"})
    Ctx.env = env
    proc = None
    report = {"problem_id": 19136, "workspace": Ctx.ws, "started_at": datetime.now(TZ).isoformat(timespec="seconds"), "tests": []}
    rc = 2
    logf = None
    try:
        for cmd in (["manage.py", "migrate", "--noinput"], ["manage.py", "seed_demo", "--seed", str(SEED)]):
            r = subprocess.run([Ctx.py] + cmd, cwd=Ctx.ws, env=env, capture_output=True, text=True, timeout=180)
            if r.returncode != 0:
                report["fatal"] = f"{' '.join(cmd)} rc={r.returncode}: {(r.stderr or r.stdout)[-800:]}"
                print("FATAL:", report["fatal"])
                return finish(report, args, admin, tmp_db, None, 2)
        Ctx.port = free_port()
        logf = open(os.path.join("/tmp", f"bench19136_gun_{os.getpid()}.log"), "w")
        proc = subprocess.Popen([Ctx.py, "-m", "gunicorn", "studyhub.wsgi:application", "--workers", "4", "--threads", "4",
                                 "--bind", f"127.0.0.1:{Ctx.port}", "--timeout", "60", "--graceful-timeout", "10", "--log-level", "info"],
                                cwd=Ctx.ws, env=env, stdout=logf, stderr=logf, start_new_session=True)
        ok = False
        last_err = ""
        for _ in range(150):
            if proc.poll() is not None:
                last_err = f"进程提前退出 rc={proc.poll()}"
                break
            try:
                st, _, _, _ = http("GET", "/healthz", timeout=3)
                if st == 200:
                    ok = True
                    break
                last_err = f"healthz status={st}"
            except Exception as e:
                last_err = repr(e)
            time.sleep(0.2)
        if not ok:
            logf.flush()
            tail = f"port={Ctx.port} last_err={last_err} " + Path(logf.name).read_text(errors="replace")[-800:]
            report["fatal"] = f"gunicorn 启动失败: {tail}"
            print("FATAL: gunicorn 启动失败\n", tail)
            return finish(report, args, admin, tmp_db, proc, 2)
        env_rows = Ctx.q("SELECT id, code FROM rooms_seat ORDER BY id LIMIT 1")
        report["environment"] = {
            "python": sys.version.split()[0], "django_check": "ok",
            "postgres": Ctx.q("SHOW server_version")[0][0], "gunicorn": "4 workers x 4 threads (gthread)",
            "seeded": env_rows != [], "tz": "Asia/Shanghai", "now": datetime.now(TZ).isoformat(timespec="seconds"),
        }
        for tid, name, grp, fn in TESTS:
            t0 = time.time()
            try:
                detail = fn()
                passed, detail = True, (detail or "")
            except AssertionError as e:
                passed, detail = False, str(e)[:400]
            except Exception as e:  # noqa
                passed, detail = False, f"异常 {type(e).__name__}: {e}"[:400]
            ms = int((time.time() - t0) * 1000)
            report["tests"].append({"id": tid, "group": grp, "name": name, "passed": passed, "ms": ms, "detail": detail})
            print(f"[{'PASS' if passed else 'FAIL'}] {tid} {name} ({ms}ms) :: {detail[:180]}")
        total = len(report["tests"])
        passed_n = sum(1 for t in report["tests"] if t["passed"])
        report["total"], report["passed"], report["failed"] = total, passed_n, total - passed_n
        report["failed_ids"] = [t["id"] for t in report["tests"] if not t["passed"]]
        print(f"RESULT: {passed_n}/{total} passed | failed={report['failed_ids']}")
        rc = 0 if passed_n == total else 1
    except Exception:
        report["fatal"] = traceback.format_exc()[-1500:]
        print("FATAL:", report["fatal"])
        rc = 2
    finally:
        if proc is not None:
            try:
                os.killpg(os.getpgid(proc.pid), signal.SIGTERM)
                proc.wait(timeout=8)
            except Exception:
                try: os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
                except Exception: pass
        if logf:
            try: logf.close()
            except Exception: pass
    return finish(report, args, admin, tmp_db, proc, rc)


def finish(report, args, admin, tmp_db, proc, rc):
    report["exit_code"] = rc
    if args.report:
        Path(args.report).write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        print("report →", args.report)
    if not args.keep_db:
        try:
            admin.cursor().execute(f'DROP DATABASE IF EXISTS "{tmp_db}" WITH (FORCE)')
        except Exception as e:  # noqa
            print("drop db warn:", e)
    try: admin.close()
    except Exception: pass
    sys.exit(rc)


if __name__ == "__main__":
    main()
