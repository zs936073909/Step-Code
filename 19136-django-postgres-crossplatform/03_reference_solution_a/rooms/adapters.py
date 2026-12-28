"""参考解 A —— 跨端适配层（方案：中间件无关的请求级协商 + 三套 presenter 函数 + base64 keyset 游标）。"""
import base64
import json
import re
from datetime import datetime, time as dtime, timedelta

from django.http import JsonResponse
from django.utils import timezone
from django.utils.dateparse import parse_datetime

from .models import Reservation, Seat, Site

PLATFORMS = ("pc", "h5", "miniapp")
ZONE_LABELS = {"quiet": "静音区", "discussion": "讨论区", "window": "窗边区"}
PHONE_RE = re.compile(r"^1[3-9]\d{9}$")


class ApiError(Exception):
    def __init__(self, code, status=400, message=None):
        super().__init__(code)
        self.code = code
        self.status = status
        self.message = message or code


def error_response(err):
    return JsonResponse({"error": {"code": err.code, "message": err.message}}, status=err.status)


def resolve_platform(request):
    """X-Client-Platform 优先（去空格、大小写不敏感，必须是三端之一）；
    缺省按 User-Agent 是否含 Mobile 回退 h5/pc；未知取值一律 400。"""
    header = request.META.get("HTTP_X_CLIENT_PLATFORM")
    if header is not None and header.strip() != "":
        p = header.strip().lower()
        if p not in PLATFORMS:
            raise ApiError("unsupported_platform", 400, f"不支持的客户端平台: {header.strip()}")
        return p
    ua = request.META.get("HTTP_USER_AGENT", "")
    return "h5" if "mobile" in ua.lower() else "pc"


def api_view(fn):
    """给 API 视图注入 request.platform，并统一把 ApiError 渲染为 {"error": {"code", "message"}}。"""
    from functools import wraps

    @wraps(fn)
    def inner(request, *args, **kwargs):
        try:
            request.platform = resolve_platform(request)
            return fn(request, *args, **kwargs)
        except ApiError as err:
            return error_response(err)

    return inner


def yuan(cents):
    return f"{cents / 100:.2f}"


def iso8(dt):
    return timezone.localtime(dt).strftime("%Y-%m-%dT%H:%M:%S+08:00")


def pc_time(dt):
    return timezone.localtime(dt).strftime("%Y-%m-%d %H:%M")


# ---------------------------------------------------------------- presenters
def seat_view(s, platform, available=None):
    if platform == "pc":
        return {
            "id": s.id, "code": s.code, "site_code": s.site.code, "site_name": s.site.name,
            "zone": s.zone, "has_power": s.has_power,
            "hourly_price_yuan": yuan(s.hourly_price_cents), "active": s.active,
        }
    label = ZONE_LABELS[s.zone]
    if platform == "h5":
        return {
            "id": s.id, "code": s.code, "site_name": s.site.name, "zone_label": label,
            "price_yuan": yuan(s.hourly_price_cents), "available_now": bool(available),
        }
    return {
        "id": s.id, "code": s.code, "siteName": s.site.name, "siteCode": s.site.code,
        "zone": s.zone, "zoneLabel": label, "hasPower": s.has_power,
        "priceCents": s.hourly_price_cents, "active": s.active,
    }


def reservation_view(r, platform):
    if platform == "pc":
        return {
            "id": r.id, "seat_id": r.seat_id, "seat_code": r.seat.code, "customer_name": r.customer_name,
            "phone": r.phone, "status": r.status, "start_at": pc_time(r.start_at), "end_at": pc_time(r.end_at),
        }
    if platform == "h5":
        return {
            "id": r.id, "seat_id": r.seat_id, "seat_code": r.seat.code, "customer_name": r.customer_name,
            "status": r.status, "start_at": iso8(r.start_at), "end_at": iso8(r.end_at),
        }
    return {
        "id": r.id, "seatId": r.seat_id, "seatCode": r.seat.code, "customerName": r.customer_name,
        "status": r.status, "startAt": iso8(r.start_at), "endAt": iso8(r.end_at), "reference": r.reference,
    }


# ---------------------------------------------------------------- cursor (base64 keyset)
def encode_cursor(seat):
    raw = json.dumps([seat.site.code, seat.code, seat.id], separators=(",", ":")).encode()
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")


def decode_cursor(token):
    try:
        pad = "=" * (-len(token) % 4)
        raw = base64.urlsafe_b64decode(token + pad)
        val = json.loads(raw.decode())
    except Exception:
        raise ApiError("invalid_cursor", 400, "游标无效")
    if not (isinstance(val, list) and len(val) == 3 and isinstance(val[0], str) and isinstance(val[1], str)
            and isinstance(val[2], int) and not isinstance(val[2], bool)):
        raise ApiError("invalid_cursor", 400, "游标结构无效")
    return val


# ---------------------------------------------------------------- time helpers
def parse_client_dt(value, platform):
    if not isinstance(value, str) or not value.strip():
        raise ApiError("invalid_datetime", 400, "时间缺失或格式错误")
    s = value.strip()
    dt = parse_datetime(s)
    if dt is None:
        try:
            dt = datetime.strptime(s, "%Y-%m-%d %H:%M")
        except ValueError:
            raise ApiError("invalid_datetime", 400, f"无法解析时间: {s}")
    if timezone.is_naive(dt):
        if platform == "miniapp":
            raise ApiError("invalid_datetime", 400, "小程序端时间必须携带时区偏移")
        dt = timezone.make_aware(dt, timezone.get_current_timezone())
    return dt


def validate_slot(seat, start_at, end_at):
    if end_at <= start_at:
        raise ApiError("invalid_range", 400, "结束时间必须晚于开始时间")
    ls, le = timezone.localtime(start_at), timezone.localtime(end_at)
    if ls.minute or ls.second or ls.microsecond or le.minute or le.second or le.microsecond:
        raise ApiError("invalid_slot", 400, "预约须按整点起止")
    deltas = (end_at - start_at).total_seconds()
    hours = deltas / 3600.0
    if hours != int(hours) or not (1 <= int(hours) <= 4):
        raise ApiError("invalid_slot", 400, "单次预约时长须为 1–4 个整小时")
    day_start = ls.replace(hour=0, minute=0, second=0, microsecond=0)
    open_at = day_start + timedelta(hours=seat.site.open_hour)
    close_at = day_start + timedelta(hours=seat.site.close_hour)
    if start_at < open_at or end_at > close_at:
        raise ApiError("outside_opening_hours", 400, "预约时段不在门店营业时间内")
    return int(hours)


def site_open_now(site, local_now):
    day_start = local_now.replace(hour=0, minute=0, second=0, microsecond=0)
    return day_start + timedelta(hours=site.open_hour) <= local_now < day_start + timedelta(hours=site.close_hour)


def busy_seat_ids(now):
    return set(
        Reservation.objects.filter(status=Reservation.STATUS_BOOKED, start_at__lte=now, end_at__gt=now)
        .values_list("seat_id", flat=True)
    )


def conflict_exists(seat_id, start_at, end_at, exclude_pk=None):
    qs = Reservation.objects.filter(
        seat_id=seat_id, status=Reservation.STATUS_BOOKED, start_at__lt=end_at, end_at__gt=start_at
    )
    if exclude_pk is not None:
        qs = qs.exclude(pk=exclude_pk)
    return qs.exists()
