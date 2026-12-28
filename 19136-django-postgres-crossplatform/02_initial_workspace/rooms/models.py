from django.db import models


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

    def __str__(self):
        return f"{self.reference} {self.seat_id} {self.start_at:%Y-%m-%d %H:%M}"
