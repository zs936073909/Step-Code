import json
import uuid
from datetime import timedelta
from django.db import connection, transaction
from django.db.utils import IntegrityError
from bookings.models import Booking, OutboxEvent


def summary_rows(store_id, start_utc, end_utc):
    with connection.cursor() as cur:
        cur.execute(
            "SELECT "
            " COUNT(*) FILTER (WHERE status IN ('confirmed','completed')) AS cnt,"
            " COALESCE(SUM(price_cents) FILTER (WHERE status IN ('confirmed','completed')), 0) AS gross,"
            " COALESCE(SUM(refund_cents), 0) AS refunds "
            "FROM bookings_booking WHERE store_id = %s AND start_at >= %s AND start_at < %s",
            [store_id, start_utc, end_utc],
        )
        row = cur.fetchone()
    return int(row[0]), int(row[1]), int(row[2])


def insert_booking_raw(store_id, staff_id, service_id, price_cents, duration_min, customer_ref, start_at, idem_key):
    key = (idem_key or "").strip() or uuid.uuid4().hex
    end_at = start_at + timedelta(minutes=duration_min)
    try:
        with transaction.atomic():
            with connection.cursor() as cur:
                cur.execute(
                    "INSERT INTO bookings_booking "
                    "(store_id, staff_id, service_id, customer_ref, start_at, end_at, price_cents, refund_cents, status, idempotency_key, version, created_at, updated_at) "
                    "VALUES (%s,%s,%s,%s,%s,%s,%s,0,'confirmed',%s,1,NOW(),NOW()) RETURNING id",
                    [store_id, staff_id, service_id, customer_ref[:64], start_at, end_at, price_cents, key],
                )
                bid = cur.fetchone()[0]
            OutboxEvent.objects.create(
                topic="booking.created", aggregate_key=str(bid), dedupe_key=f"booking.created:{bid}",
                payload={"booking_id": bid, "store_id": store_id, "price_cents": price_cents},
            )
        return bid, True
    except IntegrityError:
        with connection.cursor() as cur:
            cur.execute("SELECT id FROM bookings_booking WHERE idempotency_key = %s", [key])
            r = cur.fetchone()
        if r:
            return r[0], False
        return None, False


def cancel_booking_raw(bid, refund):
    with transaction.atomic():
        with connection.cursor() as cur:
            cur.execute("SELECT price_cents, status, refund_cents FROM bookings_booking WHERE id = %s FOR UPDATE", [bid])
            row = cur.fetchone()
            if not row:
                return None, "not_found"
            price, st, old_ref = int(row[0]), row[1], int(row[2])
            if refund < 0 or refund > price:
                return bid, "invalid_refund"
            if st == "cancelled":
                if old_ref != refund:
                    return bid, "already_cancelled_mismatch"
                return bid, "ok"
            cur.execute(
                "UPDATE bookings_booking SET status='cancelled', refund_cents=%s, version=version+1, updated_at=NOW() WHERE id=%s",
                [refund, bid],
            )
    return bid, "ok"


def claim_and_publish_one(sink_url, http_post_fn, exclude_ids):
    """单条领取：短事务内 FOR UPDATE SKIP LOCKED 锁定单行并推送，成功后同事务落 published_at。"""
    with transaction.atomic():
        with connection.cursor() as cur:
            cur.execute(
                "SELECT id, payload, attempts FROM bookings_outboxevent "
                "WHERE published_at IS NULL AND NOT (id = ANY(%s)) ORDER BY id LIMIT 1 FOR UPDATE SKIP LOCKED",
                [list(exclude_ids)],
            )
            row = cur.fetchone()
            if not row:
                return None, False
            oid, payload, attempts = row[0], row[1], row[2]
            if isinstance(payload, str):
                payload = json.loads(payload)  # Django 原生连接 jsonb 返回文本，此处还原为 JSON 对象
            ok = http_post_fn(sink_url, payload)
            cur.execute(
                "UPDATE bookings_outboxevent SET published_at = CASE WHEN %s THEN NOW() ELSE published_at END, attempts = %s WHERE id = %s",
                [ok, (attempts or 0) + 1, oid],
            )
        return oid, ok
