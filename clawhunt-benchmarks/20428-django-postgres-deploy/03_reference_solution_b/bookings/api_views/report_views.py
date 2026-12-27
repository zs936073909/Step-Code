from datetime import date
from django.http import JsonResponse
from stores.models import Store
from bookings.domain.time_windows import store_day_window_utc, iso_z
from bookings.domain.sql_store import summary_rows


def daily_summary(request, code):
    store = Store.objects.filter(code__iexact=code).first()
    if not store:
        return JsonResponse({"error": "store_not_found"}, status=404)
    dstr = request.GET.get("date", "")
    try:
        date.fromisoformat(dstr)
    except Exception:
        return JsonResponse({"error": "invalid_date"}, status=400)
    a, b = store_day_window_utc((store.id, store.code, store.timezone), dstr)
    cnt, gross, refunds = summary_rows(store.id, a, b)
    return JsonResponse({
        "store_code": store.code,
        "date": dstr,
        "booking_count": cnt,
        "gross_revenue_cents": gross,
        "refund_cents": refunds,
        "net_revenue_cents": gross - refunds,
        "day_start_utc": iso_z(a),
        "day_end_utc": iso_z(b),
    })
