import json
import os
import urllib.request
import uuid
from datetime import datetime, time as dtime, timedelta, timezone as dt_timezone
from django.db import transaction
from django.db.models import Q, Sum
from django.http import JsonResponse
from django.utils.dateparse import parse_datetime
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods
from stores.models import Store, Staff, ServiceItem
from bookings.models import Booking, OutboxEvent


@csrf_exempt
def ping(request):
    return JsonResponse({"pong": True})


def daily_summary(request, code):
    store = Store.objects.filter(code__iexact=code).first()
    if not store:
        return JsonResponse({"error": "store_not_found"}, status=404)
    try:
        y, m, d = [int(x) for x in request.GET.get("date", "").split("-")]
        day = datetime(y, m, d).date()
    except Exception:
        return JsonResponse({"error": "invalid_date"}, status=400)
    # 缺陷：用 UTC 零点作为门店“自然日”边界，未按门店本地时区换算
    start_utc = datetime.combine(day, dtime.min, tzinfo=dt_timezone.utc)
    end_utc = start_utc + timedelta(days=1)
    qs = Booking.objects.filter(store=store, status__in=("confirmed", "completed"), start_at__gte=start_utc, start_at__lt=end_utc)
    agg = qs.aggregate(total=Sum("price_cents"))
    return JsonResponse({
        "store_code": store.code,
        "date": day.isoformat(),
        "booking_count": qs.count(),
        "gross_revenue_cents": agg["total"] or 0,
        "day_start_utc": start_utc.isoformat(),
        "day_end_utc": end_utc.isoformat(),
    })


@csrf_exempt
@require_http_methods(["POST"])
def create_booking(request):
    try:
        body = json.loads(request.body.decode("utf-8") or "{}")
        store = Store.objects.get(code__iexact=body.get("store_code", ""))
        staff = Staff.objects.get(id=int(body.get("staff_id")), store=store)
        svc = ServiceItem.objects.get(id=int(body.get("service_id")), store=store)
        start_at = parse_datetime(str(body.get("start_at", "")))
        if start_at is None:
            raise ValueError("bad start_at")
        if start_at.tzinfo is None:
            start_at = start_at.replace(tzinfo=dt_timezone.utc)
    except Exception:
        return JsonResponse({"error": "invalid_payload"}, status=400)

    end_at = start_at + timedelta(minutes=svc.duration_minutes)
    # 缺陷1：只做“完全包含”判断（start<=s and end>=e），漏掉部分重叠与并发 TOCTOU
    overlap = Booking.objects.filter(staff=staff, status__in=("confirmed", "completed"), start_at__lte=start_at, end_at__gte=end_at).exists()
    if overlap:
        return JsonResponse({"error": "slot_conflict"}, status=409)

    # 缺陷2：忽略 Idempotency-Key 请求头
    booking = Booking.objects.create(
        store=store, staff=staff, service=svc, customer_ref=str(body.get("customer_ref", "guest"))[:64],
        start_at=start_at, end_at=end_at, price_cents=svc.price_cents,
        status="confirmed", idempotency_key=None,
    )
    OutboxEvent.objects.create(
        topic="booking.created", aggregate_key=str(booking.id),
        dedupe_key=f"booking.created:{booking.id}:{uuid.uuid4().hex[:8]}",
        payload={"booking_id": booking.id, "store_code": store.code, "price_cents": booking.price_cents},
    )
    # 缺陷3：在请求主链路里同步调用外部 webhook，下游慢/挂直接拖死接口
    sink = os.environ.get("WEBHOOK_SINK_URL", "")
    if sink:
        try:
            req = urllib.request.Request(sink, data=json.dumps({"booking_id": booking.id}).encode(), headers={"Content-Type": "application/json"})
            urllib.request.urlopen(req, timeout=6).read()
        except Exception as exc:
            return JsonResponse({"error": "webhook_delivery_failed", "detail": str(exc)}, status=500)
    return JsonResponse({
        "id": booking.id, "status": booking.status, "price_cents": booking.price_cents,
        "start_at": booking.start_at.isoformat(), "end_at": booking.end_at.isoformat(),
    }, status=201)


@csrf_exempt
@require_http_methods(["POST"])
def cancel_booking(request, pk):
    return JsonResponse({"error": "cancel_not_implemented"}, status=501)


@csrf_exempt
def diag_error(request):
    # 模拟下游部署探针异常：错误信息里携带 DSN 与入参
    dsn = f"postgresql://{os.environ.get('PGUSER')}:{os.environ.get('PGPASSWORD')}@{os.environ.get('PGHOST')}:{os.environ.get('PGPORT')}/db"
    raise RuntimeError(f"downstream connect failed dsn={dsn} query={request.get_full_path()}")
