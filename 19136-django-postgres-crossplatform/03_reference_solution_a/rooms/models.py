from django.contrib.postgres.constraints import ExclusionConstraint
from django.contrib.postgres.fields import DateTimeRangeField, RangeOperators
from django.db import models
from django.db.models import Func, Q, Value


class Site(models.Model):
    """门店。营业时段按门店所在时区（本项目统一 Asia/Shanghai）的自然小时表示。"""
    code = models.CharField(max_length=16, unique=True)
    name = models.CharField(max_length=64)
    city = models.CharField(max_length=32)
    open_hour = models.SmallIntegerField(default=8)
    close_hour = models.SmallIntegerField(default=22)

    class Meta:
        ordering = ["code"]

    def __str__(self):
        return f"{self.code} {self.name}"


class Seat(models.Model):
    ZONE_QUIET = "quiet"
    ZONE_DISCUSSION = "discussion"
    ZONE_WINDOW = "window"
    ZONE_CHOICES = [(ZONE_QUIET, "quiet"), (ZONE_DISCUSSION, "discussion"), (ZONE_WINDOW, "window")]

    site = models.ForeignKey(Site, on_delete=models.CASCADE, related_name="seats")
    code = models.CharField(max_length=16)
    zone = models.CharField(max_length=16, choices=ZONE_CHOICES, default=ZONE_QUIET)
    has_power = models.BooleanField(default=True)
    hourly_price_cents = models.IntegerField(default=1500)
    active = models.BooleanField(default=True)

    class Meta:
        ordering = ["site__code", "code", "id"]
        constraints = [models.UniqueConstraint(fields=["site", "code"], name="uniq_seat_site_code")]

    def __str__(self):
        return f"{self.site.code}/{self.code}"


class Reservation(models.Model):
    STATUS_BOOKED = "booked"
    STATUS_CANCELLED = "cancelled"
    STATUS_CHOICES = [(STATUS_BOOKED, "booked"), (STATUS_CANCELLED, "cancelled")]
    SOURCE_CHOICES = [("pc", "pc"), ("h5", "h5"), ("miniapp", "miniapp")]

    seat = models.ForeignKey(Seat, on_delete=models.CASCADE, related_name="reservations")
    customer_name = models.CharField(max_length=40)
    phone = models.CharField(max_length=20)
    start_at = models.DateTimeField()
    end_at = models.DateTimeField()
    status = models.CharField(max_length=12, choices=STATUS_CHOICES, default=STATUS_BOOKED)
    source = models.CharField(max_length=12, choices=SOURCE_CHOICES, default="pc")
    reference = models.CharField(max_length=16, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["start_at", "id"]
        indexes = [models.Index(fields=["seat", "status", "start_at"], name="idx_resv_seat_status_start")]
        constraints = [
            # 参考解 A 的并发防线：同一座位、状态为 booked 的 [start_at, end_at) 时段不得重叠（数据库排他约束兜底）
            ExclusionConstraint(
                name="excl_resv_seat_booked_overlap",
                expressions=[
                    ("seat", RangeOperators.EQUAL),
                    (Func(models.F("start_at"), models.F("end_at"), function="tstzrange", output_field=DateTimeRangeField()),
                     RangeOperators.OVERLAPS),
                ],
                condition=Q(status="booked"),
            ),
        ]

    def __str__(self):
        return f"{self.reference} {self.seat_id} {self.start_at:%Y-%m-%d %H:%M}"
