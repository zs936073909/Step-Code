"""「拾光自习室」预约平台 —— 现网 PC Web 端接口（单端版本）。

现网只有 PC 浏览器一个客户端：接口返回数字分页信封，金额以「元」字符串表示，
时间以门店本地时间 "YYYY-MM-DD HH:MM" 文本表示。移动端与小程序适配尚未开始。
"""
import json
import uuid
from datetime import datetime, time as dtime

from django.db import connection
from django.db import models
from django.http import HttpResponse, JsonResponse
from django.shortcuts import render
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt

from .models import Reservation, Seat, Site

LOCAL_TZ = timezone.get_current_timezone()


def _parse_int(value, default):
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _money_yuan(cents):
    return f"{cents / 100:.2f}"


def _fmt_local(dt):
    return timezone.localtime(dt).strftime("%Y-%m-%d %H:%M")


def healthz(request):
    with connection.cursor() as cur:
        cur.execute("SELECT 1")
        cur.fetchone()
    return JsonResponse({"status": "ok", "db": "ok"})


def dashboard(request):
    """PC 端门店座位看板（固定三栏表格布局，仅面向桌面浏览器）。"""
    return render(request, "rooms/pc_dashboard.html", {"sites": Site.objects.all()})


def seats_list(request):
    page = _parse_int(request.GET.get("page", "1"), 1)
    page_size = _parse_int(request.GET.get("page_size", "20"), 20)
    if page < 1 or page_size < 1 or page_size > 100:
        return JsonResponse({"detail": "invalid pagination"}, status=400)
    qs = Seat.objects.filter(active=True).select_related("site").order_by("site__code", "code", "id")
    total = qs.count()
    start = (page - 1) * page_size
    rows = qs[start:start + page_size]
    results = [{
        "id": s.id,
        "code": s.code,
        "site_code": s.site.code,
        "site_name": s.site.name,
        "zone": s.zone,
        "has_power": s.has_power,
        "hourly_price_yuan": _money_yuan(s.hourly_price_cents),
        "active": s.active,
    } for s in rows]
    return JsonResponse({"count": total, "page": page, "page_size": page_size, "results": results})


def _reservation_pc_dict(r):
    return {
        "id": r.id,
        "seat_id": r.seat_id,
        "seat_code": r.seat.code,
        "customer_name": r.customer_name,
        "phone": r.phone,
        "status": r.status,
        "start_at": _fmt_local(r.start_at),
        "end_at": _fmt_local(r.end_at),
    }


def reservations_list(request):
    qs = Reservation.objects.select_related("seat").order_by("start_at", "id")
    seat_id = request.GET.get("seat_id")
    if seat_id:
        qs = qs.filter(seat_id=_parse_int(seat_id, -1))
    date_s = request.GET.get("date")
    if date_s:
        try:
            d = datetime.strptime(date_s, "%Y-%m-%d").date()
        except ValueError:
            return JsonResponse({"detail": "invalid date"}, status=400)
        day_start = timezone.make_aware(datetime.combine(d, dtime(0, 0)), LOCAL_TZ)
        qs = qs.filter(start_at__gte=day_start, start_at__lt=day_start + timezone.timedelta(days=1))
    rows = [_reservation_pc_dict(r) for r in qs]
    return JsonResponse({"count": len(rows), "results": rows})


def _parse_legacy_dt(value):
    """PC 端历史格式：'YYYY-MM-DD HH:MM' 或 'YYYY-MM-DDTHH:MM'，按门店本地时间解释。"""
    if not isinstance(value, str):
        return None
    for fmt in ("%Y-%m-%d %H:%M", "%Y-%m-%dT%H:%M"):
        try:
            return timezone.make_aware(datetime.strptime(value, fmt), LOCAL_TZ)
        except ValueError:
            continue
    return None


@csrf_exempt
def reservations_collection(request):
    """GET 查询预约列表；POST 新建预约。"""
    if request.method == "GET":
        return reservations_list(request)
    if request.method == "POST":
        return reservations_create(request)
    return JsonResponse({"detail": "method not allowed"}, status=405)


def reservations_create(request):
    try:
        body = json.loads(request.body.decode("utf-8"))
        if not isinstance(body, dict):
            raise ValueError
    except (ValueError, UnicodeDecodeError):
        return JsonResponse({"detail": "invalid json"}, status=400)
    seat_id = _parse_int(body.get("seat_id"), -1)
    seat = Seat.objects.filter(pk=seat_id, active=True).select_related("site").first()
    if seat is None:
        return JsonResponse({"detail": "seat not found"}, status=404)
    start_at = _parse_legacy_dt(body.get("start_at"))
    end_at = _parse_legacy_dt(body.get("end_at"))
    if not start_at or not end_at:
        return JsonResponse({"detail": "invalid datetime"}, status=400)
    if end_at <= start_at:
        return JsonResponse({"detail": "invalid range"}, status=400)
    name = (body.get("customer_name") or "").strip()
    phone = (body.get("phone") or "").strip()
    if not name or not phone:
        return JsonResponse({"detail": "missing customer info"}, status=400)
    # 现网实现：先查后插，无数据库约束，也无事务锁（高并发下存在重复预订窗口）
    overlap = Reservation.objects.filter(
        seat_id=seat.id, status=Reservation.STATUS_BOOKED, start_at__lt=end_at, end_at__gt=start_at
    ).exists()
    if overlap:
        return JsonResponse({"detail": "seat already booked"}, status=409)
    ref = "R-" + uuid.uuid4().hex[:8].upper()
    r = Reservation.objects.create(
        seat=seat, customer_name=name, phone=phone, start_at=start_at, end_at=end_at,
        status=Reservation.STATUS_BOOKED, source="pc", reference=ref,
    )
    return JsonResponse(_reservation_pc_dict(r), status=201)


@csrf_exempt
def reservation_cancel(request, pk):
    if request.method != "POST":
        return JsonResponse({"detail": "method not allowed"}, status=405)
    r = Reservation.objects.filter(pk=pk).first()
    if r is None:
        return JsonResponse({"detail": "not found"}, status=404)
    r.status = Reservation.STATUS_CANCELLED
    r.save(update_fields=["status"])
    return JsonResponse({"id": r.id, "status": r.status})
