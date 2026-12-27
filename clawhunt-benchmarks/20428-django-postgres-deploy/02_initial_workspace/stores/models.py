from django.db import models


class Store(models.Model):
    code = models.CharField(max_length=32, unique=True)
    name = models.CharField(max_length=128)
    timezone = models.CharField(max_length=64, default="UTC")


class Staff(models.Model):
    store = models.ForeignKey(Store, on_delete=models.CASCADE, related_name="staff")
    name = models.CharField(max_length=64)
    active = models.BooleanField(default=True)


class ServiceItem(models.Model):
    store = models.ForeignKey(Store, on_delete=models.CASCADE, related_name="services")
    code = models.CharField(max_length=32)
    name = models.CharField(max_length=64)
    price_cents = models.IntegerField()
    duration_minutes = models.IntegerField(default=30)
