import json
import urllib.request
import uuid
from datetime import datetime, time as dtime, timedelta, timezone as dt_timezone
from zoneinfo import ZoneInfo
from django.db import transaction
from django.db.models import Sum
from django.db.utils import IntegrityError
from django.utils import timezone as dj_tz
from bookings.models import Booking, OutboxEvent


def day_bounds_utc(store, day_date):
    tz = ZoneInfo(store.timezone)
    start_local = datetime.combine(day_date, dtime.min, tzinfo=tz)
    end_local = datetime.combine(day_date + timedelta(days=1), dtime.min, tzinfo=tz)
    return start_local.astimezone(dt_timezone.utc), end_local.astimezone(dt_timezone.utc)


def _iso_z(dt):
    return dt.astimezone(dt_timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def compute_daily_summary(store, day_date):
    start_utc, end_utc = day_bounds_utc(store, day_date)
    base = Booking.objects.filter(store=store, start_at__gte=start_utc, start_at__lt=end_utc)
    active = base.filter(status__in=("confirmed", "completed"))
    gross = active.aggregate(v=Sum("price_cents"))["v"] or 0
    refunds = base.aggregate(v=Sum("refund_cents"))["v"] or 0
    return {
        "store_code": store.code,
        "date": day_date.isoformat(),
        "booking_count": active.count(),
        "gross_revenue_cents": int(gross),
        "refund_cents": int(refunds),
        "net_revenue_cents": int(gross) - int(refunds),
        "day_start_utc": _iso_z(start_utc),
        "day_end_utc": _iso_z(end_utc),
    }


def create_booking_atomic(store, staff, svc, customer_ref, start_at, idem_key):
    """返回 (booking, created, reason)。依赖数据库层唯一约束与排他约束，彻底消除 TOCTOU。"""
    key = (idem_key or "").strip() or uuid.uuid4().hex
    end_at = start_at + timedelta(minutes=svc.duration_minutes)
    try:
        with transaction.atomic():
            b = Booking.objects.create(
                store=store, staff=staff, service=svc, customer_ref=str(customer_ref or "guest")[:64],
                start_at=start_at, end_at=end_at, price_cents=svc.price_cents,
                refund_cents=0, status="confirmed", idempotency_key=key,
            )
            OutboxEvent.objects.create(
                topic="booking.created", aggregate_key=str(b.id), dedupe_key=f"booking.created:{b.id}",
                payload={"booking_id": b.id, "store_code": store.code, "price_cents": b.price_cents, "customer_ref": b.customer_ref},
            )
        return b, True, "created"
    except IntegrityError:
        # atomic 块已整体回滚，连接恢复可用后再查原记录
        existing = Booking.objects.filter(idempotency_key=key).first()
        if existing is not None:
            return existing, False, "idempotent_replay"
        return None, False, "slot_conflict"


def cancel_booking_atomic(booking_id, refund_cents):
    with transaction.atomic():
        b = Booking.objects.select_for_update().filter(id=booking_id).first()
        if b is None:
            return None, "not_found"
        if refund_cents < 0 or refund_cents > b.price_cents:
            return b, "invalid_refund"
        if b.status == "cancelled":
            # 幂等取消：重复取消不重复累加退款
            if b.refund_cents != refund_cents:
                return b, "already_cancelled_mismatch"
            return b, "already_cancelled"
        b.status = "cancelled"
        b.refund_cents = refund_cents
        b.version = (b.version or 1) + 1
        b.save(update_fields=["status", "refund_cents", "version", "updated_at"])
        return b, "cancelled"


def _post_json(url, payload, timeout=2.0):
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return 200 <= resp.status < 300
    except Exception:
        return False


def run_outbox_dispatch(sink_url):
    """SELECT ... FOR UPDATE SKIP LOCKED 保证并发 worker 不重复领取同一事件；成功投递后同事务标记 published_at。"""
    published = 0
    failed = 0
    last_id = 0
    if not sink_url:
        return published, failed
    while True:
        with transaction.atomic():
            batch = list(
                OutboxEvent.objects.select_for_update(skip_locked=True)
                .filter(published_at__isnull=True, id__gt=last_id).order_by("id")[:50]
            )
            if not batch:
                break
            for ev in batch:
                last_id = ev.id
                ok = _post_json(sink_url, ev.payload, timeout=2.0)
                ev.attempts = (ev.attempts or 0) + 1
                if ok:
                    ev.published_at = dj_tz.now()
                    published += 1
                else:
                    failed += 1
                ev.save(update_fields=["published_at", "attempts"])
    return published, failed


def reconcile_booking_outbox(dry_run=False):
    existing_keys = set(OutboxEvent.objects.filter(topic="booking.created").values_list("aggregate_key", flat=True))
    missing = [b for b in Booking.objects.all().order_by("id").iterator() if str(b.id) not in existing_keys]
    created = 0
    if not dry_run and missing:
        objs = [
            OutboxEvent(
                topic="booking.created", aggregate_key=str(b.id), dedupe_key=f"booking.created:{b.id}",
                payload={"booking_id": b.id, "store_code": b.store.code, "price_cents": b.price_cents, "backfilled": True},
            )
            for b in missing
        ]
        before = OutboxEvent.objects.count()
        OutboxEvent.objects.bulk_create(objs, ignore_conflicts=True)
        after = OutboxEvent.objects.count()
        created = max(0, after - before)
    return {
        "missing_found": len(missing),
        "created": 0 if dry_run else created,
        "would_create": len(missing) if dry_run else 0,
    }
