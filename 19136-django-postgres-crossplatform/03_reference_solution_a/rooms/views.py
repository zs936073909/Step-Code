"""参考解 A —— 三端适配视图层。

平台协商：adapters.resolve_platform（X-Client-Platform 头 > User-Agent 回退）。
- pc      ：保持现网数字分页信封与字段不变（回归）
- h5      ：精简投影 + 数字分页（默认 10，上限 50）+ available_now
- miniapp ：camelCase + code/data 信封 + keyset 游标分页（默认 20，上限 50）
并发：services.create_reservation 依赖数据库排他约束，冲突统一 409 seat_conflict。
"""
from django.db import connection
from django.db.models import F, Q
from django.http import JsonResponse
from django.shortcuts import render
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt

from . import adapters as ad
from .adapters import ApiError, api_view
from .models import Reservation, Seat, Site
from .services import cancel_reservation, create_reservation

DEFAULT_SIZE = {"pc": 20, "h5": 10, "miniapp": 20}
MAX_SIZE = {"pc": 100, "h5": 50, "miniapp": 50}


def _int_param(request, name, default, code):
    raw = request.GET.get(name)
    if raw is None or raw == "":
        return default
    try:
        return int(raw)
    except (TypeError, ValueError):
        raise ApiError(code, 400, f"参数 {name} 须为整数")


def healthz(request):
    with connection.cursor() as cur:
        cur.execute("SELECT 1")
        cur.fetchone()
    return JsonResponse({"status": "ok", "db": "ok"})


def dashboard(request):
    return render(request, "rooms/pc_dashboard.html", {"sites": Site.objects.all()})


def mobile_page(request):
    """/m/ —— 移动 H5 页面（响应式三档断点，脚本带 X-Client-Platform: h5 拉取 /api/v1/seats/）。"""
    return render(request, "rooms/h5_list.html", {"sites": Site.objects.all()})


@csrf_exempt
@api_view
def seats_collection(request):
    p = request.platform
    if p == "miniapp":
        return _seats_miniapp(request)
    return _seats_paged(request, p)


def _seats_paged(request, platform):
    default = DEFAULT_SIZE[platform]
    page = _int_param(request, "page", 1, "invalid_page")
    size = _int_param(request, "page_size", default, "invalid_page_size")
    if page < 1:
        raise ApiError("invalid_page", 400, "page 须 ≥ 1")
    if size < 1 or size > MAX_SIZE[platform]:
        raise ApiError("invalid_page_size", 400, f"page_size 须在 1–{MAX_SIZE[platform]} 之间")
    qs = Seat.objects.filter(active=True).select_related("site").order_by("site__code", "code", "id")
    total = qs.count()
    rows = list(qs[(page - 1) * size: page * size])
    if platform == "pc":
        return JsonResponse({"count": total, "page": page, "page_size": size,
                             "results": [ad.seat_view(s, "pc") for s in rows]})
    now = timezone.now()
    local_now = timezone.localtime(now)
    busy = ad.busy_seat_ids(now)
    items = []
    for s in rows:
        avail = ad.site_open_now(s.site, local_now) and s.id not in busy
        items.append(ad.seat_view(s, "h5", available=avail))
    has_next = page * size < total
    return JsonResponse({"items": items, "page": {"number": page, "size": size, "total": total, "has_next": has_next}})


def _seats_miniapp(request):
    limit = _int_param(request, "limit", DEFAULT_SIZE["miniapp"], "invalid_page_size")
    if limit < 1 or limit > MAX_SIZE["miniapp"]:
        raise ApiError("invalid_page_size", 400, "limit 须在 1–50 之间")
    qs = Seat.objects.filter(active=True).select_related("site").order_by("site__code", "code", "id")
    cursor = request.GET.get("cursor")
    if cursor:
        c_site, c_code, c_id = ad.decode_cursor(cursor)
        qs = qs.filter(
            Q(site__code__gt=c_site)
            | Q(site__code=c_site, code__gt=c_code)
            | Q(site__code=c_site, code=c_code, id__gt=c_id)
        )
    total = Seat.objects.filter(active=True).count()
    rows = list(qs[: limit + 1])
    has_more = len(rows) > limit
    rows = rows[:limit]
    next_cursor = ad.encode_cursor(rows[-1]) if has_more and rows else None
    return JsonResponse({"code": 0, "data": {"list": [ad.seat_view(s, "miniapp") for s in rows],
                                             "nextCursor": next_cursor, "total": total}})


@csrf_exempt
@api_view
def reservations_collection(request):
    if request.method == "GET":
        return _reservations_list(request)
    if request.method == "POST":
        return _reservations_create(request)
    return JsonResponse({"error": {"code": "method_not_allowed", "message": "method not allowed"}}, status=405)


def _reservations_list(request):
    p = request.platform
    qs = Reservation.objects.select_related("seat").order_by("start_at", "id")
    seat_raw = request.GET.get("seat_id")
    if seat_raw not in (None, ""):
        try:
            qs = qs.filter(seat_id=int(seat_raw))
        except ValueError:
            raise ApiError("invalid_seat_id", 400, "seat_id 须为整数")
    date_s = request.GET.get("date")
    if date_s:
        from datetime import datetime, time as dtime
        try:
            d = datetime.strptime(date_s, "%Y-%m-%d").date()
        except ValueError:
            raise ApiError("invalid_date", 400, "date 须为 YYYY-MM-DD")
        tz = timezone.get_current_timezone()
        day_start = timezone.make_aware(datetime.combine(d, dtime(0, 0)), tz)
        qs = qs.filter(start_at__gte=day_start, start_at__lt=day_start + timezone.timedelta(days=1))
    rows = list(qs)
    if p == "pc":
        return JsonResponse({"count": len(rows), "results": [ad.reservation_view(r, "pc") for r in rows]})
    items = [ad.reservation_view(r, p) for r in rows]
    if p == "h5":
        return JsonResponse({"items": items, "total": len(items)})
    return JsonResponse({"code": 0, "data": {"list": items, "total": len(items)}})


def _reservations_create(request):
    import json
    p = request.platform
    try:
        body = json.loads(request.body.decode("utf-8"))
        if not isinstance(body, dict):
            raise ValueError
    except (ValueError, UnicodeDecodeError):
        raise ApiError("invalid_json", 400, "请求体须为 JSON 对象")

    if p == "miniapp":
        seat_id, name, phone = body.get("seatId"), body.get("customerName"), body.get("phone")
        start_raw, end_raw = body.get("startAt"), body.get("endAt")
    else:
        seat_id, name, phone = body.get("seat_id"), body.get("customer_name"), body.get("phone")
        start_raw, end_raw = body.get("start_at"), body.get("end_at")

    start_at = ad.parse_client_dt(start_raw, p)
    end_at = ad.parse_client_dt(end_raw, p)
    _check_slot_rules(start_at, end_at)          # invalid_range / invalid_slot（与座位无关）
    nm = name.strip() if isinstance(name, str) else ""
    if not isinstance(phone, str) or not ad.PHONE_RE.match(phone.strip()):
        raise ApiError("invalid_phone", 400, "手机号格式不正确")
    if not nm or len(nm) > 40:
        raise ApiError("invalid_customer_name", 400, "姓名不能为空且不超过 40 字")
    try:
        seat_pk = int(seat_id)
    except (TypeError, ValueError):
        raise ApiError("seat_not_found", 404, "座位不存在")
    seat = Seat.objects.filter(pk=seat_pk, active=True).select_related("site").first()
    if seat is None:
        raise ApiError("seat_not_found", 404, "座位不存在")
    _check_opening(seat, start_at, end_at)       # outside_opening_hours（依赖门店营业时间）
    r = create_reservation(seat, start_at, end_at, nm, phone.strip(), p)

    if p == "pc":
        return JsonResponse(ad.reservation_view(r, "pc"), status=201)
    if p == "h5":
        return JsonResponse({"id": r.id, "reference": r.reference, "seat_id": r.seat_id,
                             "start_at": ad.iso8(r.start_at), "end_at": ad.iso8(r.end_at), "status": r.status}, status=201)
    return JsonResponse({"code": 0, "data": {"reservation": ad.reservation_view(r, "miniapp")}}, status=201)


def _check_slot_rules(start_at, end_at):
    if end_at <= start_at:
        raise ApiError("invalid_range", 400, "结束时间必须晚于开始时间")
    ls, le = timezone.localtime(start_at), timezone.localtime(end_at)
    if ls.minute or ls.second or ls.microsecond or le.minute or le.second or le.microsecond:
        raise ApiError("invalid_slot", 400, "预约须按整点起止")
    hours = (end_at - start_at).total_seconds() / 3600.0
    if hours != int(hours) or not (1 <= int(hours) <= 4):
        raise ApiError("invalid_slot", 400, "单次预约时长须为 1–4 个整小时")


def _check_opening(seat, start_at, end_at):
    from datetime import timedelta
    ls = timezone.localtime(start_at)
    day_start = ls.replace(hour=0, minute=0, second=0, microsecond=0)
    if start_at < day_start + timedelta(hours=seat.site.open_hour) or end_at > day_start + timedelta(hours=seat.site.close_hour):
        raise ApiError("outside_opening_hours", 400, "预约时段不在门店营业时间内")


@csrf_exempt
@api_view
def reservation_cancel(request, pk):
    if request.method != "POST":
        return JsonResponse({"error": {"code": "method_not_allowed", "message": "method not allowed"}}, status=405)
    r = cancel_reservation(pk)
    if request.platform == "miniapp":
        return JsonResponse({"code": 0, "data": {"reservation": ad.reservation_view(r, "miniapp")}})
    return JsonResponse({"id": r.id, "status": r.status})
