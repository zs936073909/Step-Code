"""参考解 B —— 面向对象的 API 网关（与参考解 A 结构完全独立）。

设计差异：
- 平台协商：`PlatformNegotiator` 类（请求进入网关即归一化平台令牌，非法令牌抛 `ClientError`）。
- 序列化：`PcPresenter / H5Presenter / MiniPresenter` 三个类，按平台多态输出。
- 错误：`ClientError(code, status)` + `error_payload()`。
- 游标：HMAC-SHA256 签名的 opaque token（`base64url("site|code|id").sig16`），防伪造、无状态。
- 并发：不建数据库约束，而是在 `SeatBooker.book()` 里 `SELECT … FOR UPDATE` 锁住座位行 + 冲突查询后再插入（行锁串行化）。
- 校验：`ReservationValidator` 逐步检查，返回规范化 (name, phone, start_at, end_at)。
"""
import base64
import hashlib
import hmac
import json
import re
import secrets
from datetime import datetime, time, timedelta

from django.db import transaction
from django.http import JsonResponse
from django.utils import timezone
from django.utils.dateparse import parse_date, parse_datetime

from .models import Reservation, Seat

CURSOR_SECRET = b"studyhub.miniapp.cursor.v1"
PHONE_RE = re.compile(r"^1[3-9]\d{9}$")
LABEL = {"quiet": "静音区", "discussion": "讨论区", "window": "窗边区"}
ALLOWED = ("pc", "h5", "miniapp")
SIZE_CAP = {"pc": 100, "h5": 50, "miniapp": 50}
SIZE_DEFAULT = {"pc": 20, "h5": 10, "miniapp": 20}


class ClientError(Exception):
    def __init__(self, code, status=400, message=None):
        super().__init__(code)
        self.code, self.status, self.message = code, status, message or code


class PlatformNegotiator:
    """X-Client-Platform 头（去空白 + 小写）> UA 'Mobile' 嗅探 > pc。"""

    HEADER = "HTTP_X_CLIENT_PLATFORM"

    @classmethod
    def negotiate(cls, request):
        raw = request.META.get(cls.HEADER)
        if raw is not None and raw.strip():
            token = raw.strip().lower()
            if token not in ALLOWED:
                raise ClientError("unsupported_platform", 400, "未知的 X-Client-Platform")
            return token
        return "h5" if "mobile" in request.META.get("HTTP_USER_AGENT", "").lower() else "pc"


def _yuan(cents):
    return f"{cents / 100:.2f}"


def _iso(dt):
    return timezone.localtime(dt).strftime("%Y-%m-%dT%H:%M:%S+08:00")


def _local_text(dt):
    return timezone.localtime(dt).strftime("%Y-%m-%d %H:%M")


class _BasePresenter:
    def seat(self, s, busy, now_local):
        raise NotImplementedError

    def reservation(self, r):
        raise NotImplementedError


class PcPresenter(_BasePresenter):
    def seat(self, s, busy, now_local):
        return {"id": s.id, "code": s.code, "site_code": s.site.code, "site_name": s.site.name,
                "zone": s.zone, "has_power": s.has_power,
                "hourly_price_yuan": _yuan(s.hourly_price_cents), "active": s.active}

    def reservation(self, r):
        return {"id": r.id, "seat_id": r.seat_id, "seat_code": r.seat.code, "customer_name": r.customer_name,
                "phone": r.phone, "status": r.status, "start_at": _local_text(r.start_at), "end_at": _local_text(r.end_at)}


class H5Presenter(_BasePresenter):
    def seat(self, s, busy, now_local):
        day = now_local.replace(hour=0, minute=0, second=0, microsecond=0)
        opened = day + timedelta(hours=s.site.open_hour) <= now_local < day + timedelta(hours=s.site.close_hour)
        return {"id": s.id, "code": s.code, "site_name": s.site.name, "zone_label": LABEL[s.zone],
                "price_yuan": _yuan(s.hourly_price_cents), "available_now": bool(opened and s.id not in busy)}

    def reservation(self, r):
        return {"id": r.id, "seat_id": r.seat_id, "seat_code": r.seat.code, "customer_name": r.customer_name,
                "status": r.status, "start_at": _iso(r.start_at), "end_at": _iso(r.end_at)}


class MiniPresenter(_BasePresenter):
    def seat(self, s, busy, now_local):
        return {"id": s.id, "code": s.code, "siteName": s.site.name, "siteCode": s.site.code, "zone": s.zone,
                "zoneLabel": LABEL[s.zone], "hasPower": s.has_power, "priceCents": s.hourly_price_cents,
                "active": s.active}

    def reservation(self, r):
        return {"id": r.id, "seatId": r.seat_id, "seatCode": r.seat.code, "customerName": r.customer_name,
                "status": r.status, "startAt": _iso(r.start_at), "endAt": _iso(r.end_at), "reference": r.reference}


PRESENTERS = {"pc": PcPresenter(), "h5": H5Presenter(), "miniapp": MiniPresenter()}


class CursorCodec:
    """opaque 游标：base64url(site|code|id) + '.' + HMAC-SHA256 截断 16 字节十六进制。"""

    @staticmethod
    def _sig(body):
        return hmac.new(CURSOR_SECRET, body.encode(), hashlib.sha256).hexdigest()[:32]

    @classmethod
    def pack(cls, seat):
        body = base64.urlsafe_b64encode(f"{seat.site.code}|{seat.code}|{seat.id}".encode()).decode().rstrip("=")
        return f"{body}.{cls._sig(body)}"

    @classmethod
    def unpack(cls, token):
        try:
            body, sig = token.split(".", 1)
            if not hmac.compare_digest(sig, cls._sig(body)):
                raise ValueError("bad sig")
            site_code, code, pk = base64.urlsafe_b64decode(body + "=" * (-len(body) % 4)).decode().split("|")
            return site_code, code, int(pk)
        except Exception:
            raise ClientError("invalid_cursor", 400, "cursor 非法")


class ReservationValidator:
    """按固定顺序校验：JSON → 时间解析 → 区间 → 整点/时长 → 手机号 → 姓名 → 座位 → 营业时间。"""

    def __init__(self, platform):
        self.platform = platform

    def parse_body(self, request):
        try:
            body = json.loads(request.body.decode("utf-8"))
        except Exception:
            raise ClientError("invalid_json", 400, "请求体不是合法 JSON")
        if not isinstance(body, dict):
            raise ClientError("invalid_json", 400, "请求体须为 JSON 对象")
        if self.platform == "miniapp":
            return body.get("seatId"), body.get("customerName"), body.get("phone"), body.get("startAt"), body.get("endAt")
        return body.get("seat_id"), body.get("customer_name"), body.get("phone"), body.get("start_at"), body.get("end_at")

    def _dt(self, raw):
        if not isinstance(raw, str) or not raw.strip():
            raise ClientError("invalid_datetime", 400, "时间字段缺失")
        text = raw.strip()
        dt = parse_datetime(text)
        if dt is None:
            try:
                dt = datetime.strptime(text, "%Y-%m-%d %H:%M")
            except ValueError:
                raise ClientError("invalid_datetime", 400, "时间格式无法识别")
        if timezone.is_naive(dt):
            if self.platform == "miniapp":
                raise ClientError("invalid_datetime", 400, "小程序端必须显式携带时区偏移")
            dt = timezone.make_aware(dt, timezone.get_current_timezone())
        return dt

    def check(self, request):
        seat_raw, name_raw, phone_raw, start_raw, end_raw = self.parse_body(request)
        start_at, end_at = self._dt(start_raw), self._dt(end_raw)
        if end_at <= start_at:
            raise ClientError("invalid_range", 400, "结束须晚于开始")
        ls, le = timezone.localtime(start_at), timezone.localtime(end_at)
        if any([ls.minute, ls.second, ls.microsecond, le.minute, le.second, le.microsecond]):
            raise ClientError("invalid_slot", 400, "仅支持整点预约")
        span_h = (end_at - start_at).total_seconds() / 3600.0
        if span_h != int(span_h) or not 1 <= int(span_h) <= 4:
            raise ClientError("invalid_slot", 400, "单次 1–4 个整小时")
        if not isinstance(phone_raw, str) or not PHONE_RE.match(phone_raw.strip()):
            raise ClientError("invalid_phone", 400, "手机号不合法")
        name = name_raw.strip() if isinstance(name_raw, str) else ""
        if not name or len(name) > 40:
            raise ClientError("invalid_customer_name", 400, "姓名不能为空且 ≤ 40 字")
        try:
            seat = Seat.objects.select_related("site").get(pk=int(seat_raw), active=True)
        except (Seat.DoesNotExist, TypeError, ValueError):
            raise ClientError("seat_not_found", 404, "座位不存在")
        day = ls.replace(hour=0, minute=0, second=0, microsecond=0)
        if start_at < day + timedelta(hours=seat.site.open_hour) or end_at > day + timedelta(hours=seat.site.close_hour):
            raise ClientError("outside_opening_hours", 400, "超出营业时间")
        return seat, name, phone_raw.strip(), start_at, end_at


class SeatBooker:
    @staticmethod
    def book(seat, start_at, end_at, name, phone, platform):
        """行锁串行化：锁 seat 行 → 在锁内查冲突 → 插入。无数据库排他约束也能保证并发唯一成功。"""
        try:
            with transaction.atomic():
                Seat.objects.select_for_update().filter(pk=seat.pk).first()
                clash = Reservation.objects.filter(
                    seat_id=seat.pk, status=Reservation.STATUS_BOOKED,
                    start_at__lt=end_at, end_at__gt=start_at).exists()
                if clash:
                    raise ClientError("seat_conflict", 409, "该时段已被预约")
                reference = "R-" + secrets.token_hex(4).upper()
                return Reservation.objects.create(
                    seat=seat, customer_name=name, phone=phone, start_at=start_at, end_at=end_at,
                    status=Reservation.STATUS_BOOKED, source=platform, reference=reference)
        except ClientError:
            raise

    @staticmethod
    def cancel(pk):
        with transaction.atomic():
            r = Reservation.objects.select_for_update().select_related("seat").filter(pk=pk).first()
            if r is None:
                raise ClientError("not_found", 404, "预约不存在")
            if r.status != Reservation.STATUS_CANCELLED:
                r.status = Reservation.STATUS_CANCELLED
                r.save(update_fields=["status"])
            return r


def ok(payload, status=200):
    return JsonResponse(payload, status=status)


def fail(err, platform=None):
    body = {"error": {"code": err.code, "message": err.message}}
    return JsonResponse(body, status=err.status)
