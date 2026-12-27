import datetime
from django.core.management.base import BaseCommand
from django.utils import timezone
from stores.models import Store, Staff, ServiceItem
from bookings.models import Booking, OutboxEvent

STORE_DEFS = [
    ("SH01", "上海静安旗舰店", "Asia/Shanghai"),
    ("NYC01", "New York Midtown", "America/New_York"),
    ("UTC01", "UTC Hub", "UTC"),
]
SVC_DEFS = [("SVC1", "基础预约", 5000, 30), ("SVC2", "标准预约", 8000, 45), ("SVC3", "尊享预约", 12000, 60)]


class Command(BaseCommand):
    help = "写入确定性合成演示数据（可重复执行，幂等）"

    def handle(self, *args, **options):
        base_utc = datetime.datetime(2026, 6, 15, 0, 0, tzinfo=datetime.timezone.utc)
        created = 0
        for code, name, tzname in STORE_DEFS:
            store, _ = Store.objects.get_or_create(code=code, defaults={"name": name, "timezone": tzname})
            for i in range(1, 5):
                Staff.objects.get_or_create(store=store, name=f"{code}-S{i}")
            svcs = []
            for sc, sname, price, dur in SVC_DEFS:
                s, _ = ServiceItem.objects.get_or_create(store=store, code=sc, defaults={"name": sname, "price_cents": price, "duration_minutes": dur})
                svcs.append(s)
            for s_idx, st in enumerate(Staff.objects.filter(store=store).order_by("id")):
                for k in range(2):
                    start = base_utc + datetime.timedelta(hours=s_idx * 2 + k * 4, minutes=30)
                    key = f"seed-{code}-{st.id}-{k}"
                    _, was_new = Booking.objects.get_or_create(
                        idempotency_key=key,
                        defaults=dict(
                            store=store, staff=st, service=svcs[0], customer_ref=f"guest_{code}_{s_idx}_{k}",
                            start_at=start, end_at=start + datetime.timedelta(minutes=30),
                            price_cents=svcs[0].price_cents, status="confirmed",
                        ),
                    )
                    if was_new:
                        created += 1
                        bk = Booking.objects.get(idempotency_key=key)
                        OutboxEvent.objects.get_or_create(
                            dedupe_key=f"booking.created:{bk.id}",
                            defaults=dict(topic="booking.created", aggregate_key=str(bk.id), payload={"booking_id": bk.id, "seed": True}),
                        )
        self.stdout.write(f"seed_demo ok stores={Store.objects.count()} bookings_created={created}")
