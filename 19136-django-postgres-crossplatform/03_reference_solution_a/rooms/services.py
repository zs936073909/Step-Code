"""参考解 A —— 预约写入服务：数据库排他约束（tsrange 重叠）+ IntegrityError → 409。"""
import secrets

from django.db import IntegrityError, transaction

from .adapters import ApiError
from .models import Reservation


def new_reference():
    return "R-" + secrets.token_hex(4).upper()


def create_reservation(seat, start_at, end_at, name, phone, platform):
    ref = new_reference()
    try:
        with transaction.atomic():
            return Reservation.objects.create(
                seat=seat, customer_name=name, phone=phone, start_at=start_at, end_at=end_at,
                status=Reservation.STATUS_BOOKED, source=platform, reference=ref,
            )
    except IntegrityError:
        # PostgreSQL EXCLUDE USING gist 约束兜底：任何并发下重叠写入只会有一个成功
        raise ApiError("seat_conflict", 409, "该座位在所选时段已被预约")


def cancel_reservation(pk):
    with transaction.atomic():
        r = Reservation.objects.select_for_update().filter(pk=pk).first()
        if r is None:
            raise ApiError("not_found", 404, "预约不存在")
        if r.status != Reservation.STATUS_CANCELLED:
            r.status = Reservation.STATUS_CANCELLED
            r.save(update_fields=["status"])
        return r
