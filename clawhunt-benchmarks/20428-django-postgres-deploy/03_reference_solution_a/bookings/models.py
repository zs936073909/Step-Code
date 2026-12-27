from django.contrib.postgres.constraints import ExclusionConstraint
from django.contrib.postgres.fields import DateTimeRangeField, RangeOperators
from django.db import models
from django.db.models import F, Func, Q, Value


class Booking(models.Model):
    STATUS_CHOICES = (("confirmed", "confirmed"), ("completed", "completed"), ("cancelled", "cancelled"))
    store = models.ForeignKey("stores.Store", on_delete=models.CASCADE, related_name="bookings")
    staff = models.ForeignKey("stores.Staff", on_delete=models.CASCADE, related_name="bookings")
    service = models.ForeignKey("stores.ServiceItem", on_delete=models.PROTECT)
    customer_ref = models.CharField(max_length=64)
    start_at = models.DateTimeField()
    end_at = models.DateTimeField()
    price_cents = models.IntegerField()
    refund_cents = models.PositiveIntegerField(default=0)
    status = models.CharField(max_length=16, default="confirmed", choices=STATUS_CHOICES)
    idempotency_key = models.CharField(max_length=128, unique=True, null=True, blank=True)
    version = models.IntegerField(default=1)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            ExclusionConstraint(
                name="booking_staff_no_overlap",
                expressions=[
                    ("staff_id", RangeOperators.EQUAL),
                    (Func(F("start_at"), F("end_at"), output_field=DateTimeRangeField(), function="tstzrange"), RangeOperators.OVERLAPS),
                ],
                condition=Q(status__in=("confirmed", "completed")),
            ),
        ]


class OutboxEvent(models.Model):
    topic = models.CharField(max_length=64)
    aggregate_key = models.CharField(max_length=64)
    dedupe_key = models.CharField(max_length=128, unique=True)
    payload = models.JSONField(default=dict)
    published_at = models.DateTimeField(null=True, blank=True)
    attempts = models.IntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
