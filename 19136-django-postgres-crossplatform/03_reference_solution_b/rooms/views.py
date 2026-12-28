"""参考解 B —— 视图层薄封装：全部逻辑在 gateway.py（协商器/呈现器/游标编解码/校验器/订座器）。"""
from datetime import date, datetime, time, timedelta

from django.db import connection
from django.db.models import Q
from django.http import JsonResponse
from django.shortcuts import render
from django.utils import timezone
from django.utils.decorators import method_decorator
from django.views import View
from django.views.decorators.csrf import csrf_exempt

from .gateway import (PRESENTERS, SIZE_CAP, SIZE_DEFAULT, ClientError, CursorCodec, PlatformNegotiator,
                      ReservationValidator, SeatBooker, fail, ok)
from .models import Reservation, Seat, Site


@method_decorator(csrf_exempt, name="dispatch")
class GatewayView(View):
    def dispatch(self, request, *args, **kwargs):
        try:
            request.platform = PlatformNegotiator.negotiate(request)
            return super().dispatch(request, *args, **kwargs)
        except ClientError as err:
            return fail(err)

    def not_allowed(self):
        return fail(ClientError("method_not_allowed", 405, "method not allowed"))


def _int(request, key, default, err_code):
    raw = request.GET.get(key)
    if raw in (None, ""):
        return default
    try:
        return int(raw)
    except ValueError:
        raise ClientError(err_code, 400, f"{key} 须为整数")


def _busy_ids(now):
    return set(Reservation.objects.filter(status=Reservation.STATUS_BOOKED, start_at__lte=now, end_at__gt=now)
               .values_list("seat_id", flat=True))


class SeatsView(GatewayView):
    def get(self, request):
        platform = request.platform
        presenter = PRESENTERS[platform]
        if platform == "miniapp":
            return self._cursor_mode(request, presenter)
        return self._page_mode(request, platform, presenter)

    def _page_mode(self, request, platform, presenter):
        page = _int(request, "page", 1, "invalid_page")
        size = _int(request, "page_size", SIZE_DEFAULT[platform], "invalid_page_size")
        if page < 1:
            raise ClientError("invalid_page", 400, "page 须 ≥ 1")
        if not 1 <= size <= SIZE_CAP[platform]:
            raise ClientError("invalid_page_size", 400, f"page_size 须在 1–{SIZE_CAP[platform]}")
        qs = Seat.objects.filter(active=True).select_related("site").order_by("site__code", "code", "id")
        total = qs.count()
        rows = list(qs[(page - 1) * size: page * size])
        if platform == "pc":
            return ok({"count": total, "page": page, "page_size": size,
                       "results": [presenter.seat(s, set(), None) for s in rows]})
        now = timezone.now()
        busy, now_local = _busy_ids(now), timezone.localtime(now)
        return ok({"items": [presenter.seat(s, busy, now_local) for s in rows],
                   "page": {"number": page, "size": size, "total": total, "has_next": page * size < total}})

    def _cursor_mode(self, request, presenter):
        limit = _int(request, "limit", SIZE_DEFAULT["miniapp"], "invalid_page_size")
        if not 1 <= limit <= SIZE_CAP["miniapp"]:
            raise ClientError("invalid_page_size", 400, "limit 须在 1–50")
        qs = Seat.objects.filter(active=True).select_related("site").order_by("site__code", "code", "id")
        token = request.GET.get("cursor")
        if token:
            site_code, code, pk = CursorCodec.unpack(token)
            qs = qs.filter(Q(site__code__gt=site_code) | Q(site__code=site_code, code__gt=code)
                           | Q(site__code=site_code, code=code, id__gt=pk))
        fetched = list(qs[: limit + 1])
        page_rows, more = fetched[:limit], len(fetched) > limit
        total = Seat.objects.filter(active=True).count()
        return ok({"code": 0, "data": {"list": [presenter.seat(s, set(), None) for s in page_rows],
                                       "nextCursor": CursorCodec.pack(page_rows[-1]) if more and page_rows else None,
                                       "total": total}})


class ReservationsView(GatewayView):
    def get(self, request):
        platform = request.platform
        presenter = PRESENTERS[platform]
        qs = Reservation.objects.select_related("seat").order_by("start_at", "id")
        seat_id = request.GET.get("seat_id")
        if seat_id not in (None, ""):
            try:
                qs = qs.filter(seat_id=int(seat_id))
            except ValueError:
                raise ClientError("invalid_seat_id", 400, "seat_id 须为整数")
        date_text = request.GET.get("date")
        if date_text:
            d = parse_date_safe(date_text)
            tz = timezone.get_current_timezone()
            begin = timezone.make_aware(datetime.combine(d, time.min), tz)
            qs = qs.filter(start_at__gte=begin, start_at__lt=begin + timedelta(days=1))
        rows = list(qs)
        if platform == "pc":
            return ok({"count": len(rows), "results": [presenter.reservation(r) for r in rows]})
        items = [presenter.reservation(r) for r in rows]
        if platform == "h5":
            return ok({"items": items, "total": len(items)})
        return ok({"code": 0, "data": {"list": items, "total": len(items)}})

    def post(self, request):
        platform = request.platform
        presenter = PRESENTERS[platform]
        seat, name, phone, start_at, end_at = ReservationValidator(platform).check(request)
        r = SeatBooker.book(seat, start_at, end_at, name, phone, platform)
        if platform == "pc":
            return ok(presenter.reservation(r), status=201)
        if platform == "h5":
            return ok({"id": r.id, "reference": r.reference, "seat_id": r.seat_id,
                       "start_at": r.start_at.astimezone(timezone.get_current_timezone()).strftime("%Y-%m-%dT%H:%M:%S+08:00"),
                       "end_at": r.end_at.astimezone(timezone.get_current_timezone()).strftime("%Y-%m-%dT%H:%M:%S+08:00"),
                       "status": r.status}, status=201)
        return ok({"code": 0, "data": {"reservation": presenter.reservation(r)}}, status=201)

    def delete(self, request):
        return self.not_allowed()


def parse_date_safe(text):
    d = None
    try:
        d = datetime.strptime(text, "%Y-%m-%d").date()
    except ValueError:
        raise ClientError("invalid_date", 400, "date 须为 YYYY-MM-DD")
    return d


@method_decorator(csrf_exempt, name="dispatch")
class CancelView(GatewayView):
    def get(self, request, pk):
        return self.not_allowed()

    def post(self, request, pk):
        r = SeatBooker.cancel(pk)
        if request.platform == "miniapp":
            return ok({"code": 0, "data": {"reservation": PRESENTERS["miniapp"].reservation(r)}})
        return ok({"id": r.id, "status": r.status})


def healthz(request):
    with connection.cursor() as cur:
        cur.execute("SELECT 1")
        cur.fetchone()
    return JsonResponse({"status": "ok", "db": "ok"})


def dashboard(request):
    return render(request, "rooms/pc_dashboard.html", {"sites": Site.objects.all()})


def mobile_page(request):
    return render(request, "rooms/h5_list.html", {"sites": Site.objects.order_by("code")})
