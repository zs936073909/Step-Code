import json
from datetime import timezone as dt_timezone
from django.http import JsonResponse
from django.utils.dateparse import parse_datetime
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods
from stores.models import Store, Staff, ServiceItem
from bookings import services


def _booking_json(b, code=201):
    return JsonResponse({
        "id": b.id, "status": b.status, "price_cents": b.price_cents,
        "refund_cents": b.refund_cents,
        "start_at": b.start_at.isoformat(), "end_at": b.end_at.isoformat(),
        "version": b.version,
    }, status=code)


@csrf_exempt
def ping(request):
    return JsonResponse({"pong": True})


def daily_summary(request, code):
    store = Store.objects.filter(code__iexact=code).first()
    if not store:
        return JsonResponse({"error": "store_not_found"}, status=404)
    try:
        from datetime import date
        day = date.fromisoformat(request.GET.get("date", ""))
    except Exception:
        return JsonResponse({"error": "invalid_date"}, status=400)
    return JsonResponse(services.compute_daily_summary(store, day))


@csrf_exempt
@require_http_methods(["POST"])
def create_booking(request):
    try:
        body = json.loads(request.body.decode("utf-8") or "{}")
        store = Store.objects.get(code__iexact=str(body.get("store_code", "")))
        staff = Staff.objects.get(id=int(body.get("staff_id")), store=store, active=True)
        svc = ServiceItem.objects.get(id=int(body.get("service_id")), store=store)
        start_at = parse_datetime(str(body.get("start_at", "")))
        if start_at is None:
            raise ValueError("bad start_at")
        if start_at.tzinfo is None:
            start_at = start_at.replace(tzinfo=dt_timezone.utc)
        customer_ref = str(body.get("customer_ref", "guest"))
        if not customer_ref:
            raise ValueError("empty customer_ref")
    except Exception:
        return JsonResponse({"error": "invalid_payload"}, status=400)

    b, created, reason = services.create_booking_atomic(store, staff, svc, customer_ref, start_at, request.headers.get("Idempotency-Key"))
    if b is None:
        return JsonResponse({"error": "slot_conflict"}, status=409)
    return _booking_json(b, 201 if created else 200)


@csrf_exempt
@require_http_methods(["POST"])
def cancel_booking(request, pk):
    try:
        body = json.loads(request.body.decode("utf-8") or "{}")
        refund = int(body.get("refund_cents", 0))
        if refund < 0:
            raise ValueError("neg")
    except Exception:
        return JsonResponse({"error": "invalid_refund"}, status=400)
    b, status = services.cancel_booking_atomic(pk, refund)
    if status == "not_found":
        return JsonResponse({"error": "booking_not_found"}, status=404)
    if status in ("invalid_refund", "already_cancelled_mismatch"):
        return JsonResponse({"error": status}, status=400)
    return _booking_json(b, 200)


@csrf_exempt
def diag_error(request):
    # 测试排障端点：真实抛错，验证异常封装与日志脱敏链路。
    import os
    dsn = f"postgresql://{os.environ.get('PGUSER')}:{os.environ.get('PGPASSWORD')}@{os.environ.get('PGHOST')}:{os.environ.get('PGPORT')}/db"
    raise RuntimeError(f"simulated downstream connect failed dsn={dsn}")
