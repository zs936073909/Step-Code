import json
from datetime import datetime, timezone as dt_timezone
from django.http import JsonResponse
from django.utils.dateparse import parse_datetime
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods
from stores.models import Store, Staff, ServiceItem
from bookings.models import Booking
from bookings.domain.sql_store import insert_booking_raw, cancel_booking_raw


def _serialize(b):
    return {
        "id": b.id, "status": b.status, "price_cents": b.price_cents, "refund_cents": b.refund_cents,
        "start_at": b.start_at.isoformat(), "end_at": b.end_at.isoformat(), "version": b.version,
    }


@csrf_exempt
@require_http_methods(["POST"])
def create_booking(request):
    try:
        data = json.loads(request.body.decode("utf-8") or "{}")
        store = Store.objects.get(code__iexact=str(data.get("store_code", "")))
        staff = Staff.objects.get(id=int(data.get("staff_id")), store=store, active=True)
        svc = ServiceItem.objects.get(id=int(data.get("service_id")), store=store)
        start_at = parse_datetime(str(data.get("start_at", "")))
        if start_at is None:
            return JsonResponse({"error": "invalid_start"}, status=400)
        if start_at.tzinfo is None:
            start_at = start_at.replace(tzinfo=dt_timezone.utc)
        cref = str(data.get("customer_ref", "guest"))
        if not cref:
            return JsonResponse({"error": "invalid_customer"}, status=400)
    except Exception:
        return JsonResponse({"error": "invalid_payload"}, status=400)

    bid, is_new = insert_booking_raw(store.id, staff.id, svc.id, svc.price_cents, svc.duration_minutes, cref, start_at, request.headers.get("Idempotency-Key"))
    if bid is None:
        return JsonResponse({"error": "slot_conflict"}, status=409)
    b = Booking.objects.get(id=bid)
    return JsonResponse(_serialize(b), status=201 if is_new else 200)


@csrf_exempt
@require_http_methods(["POST"])
def cancel_booking(request, pk):
    try:
        body = json.loads(request.body.decode("utf-8") or "{}")
        refund = int(body.get("refund_cents", 0))
        if refund < 0:
            return JsonResponse({"error": "invalid_refund"}, status=400)
    except Exception:
        return JsonResponse({"error": "invalid_refund"}, status=400)
    bid, st = cancel_booking_raw(pk, refund)
    if bid is None:
        return JsonResponse({"error": "booking_not_found"}, status=404)
    if st != "ok":
        return JsonResponse({"error": st}, status=400)
    return JsonResponse(_serialize(Booking.objects.get(id=bid)), status=200)
