"""固定种子演示数据：3 家门店 × 12 个座位 = 36 个座位，8 条历史预约。

用法：python manage.py seed_demo --seed 20261227
幂等：每次先清空业务表再重建，同一 seed 产生的业务数据逐字段一致。
"""
import hashlib
from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

from django.core.management.base import BaseCommand
from django.db import transaction

from rooms.models import Reservation, Seat, Site

TZ = ZoneInfo("Asia/Shanghai")
DEFAULT_SEED = 20261227

SITES = [
    # code, name, city, open_hour, close_hour
    ("SH-01", "人民广场店", "上海", 8, 22),
    ("HZ-01", "西湖文化广场店", "杭州", 9, 23),
    ("SZ-01", "科技园店（24小时）", "深圳", 0, 24),
]
ZONES = ["quiet", "discussion", "window"]
ZONE_PRICE = {"quiet": 1500, "discussion": 1200, "window": 1800}


def h(*parts):
    return int(hashlib.sha256("|".join(map(str, parts)).encode()).hexdigest()[:8], 16)


class Command(BaseCommand):
    help = "写入固定种子的演示数据（幂等）"

    def add_arguments(self, parser):
        parser.add_argument("--seed", type=int, default=DEFAULT_SEED)

    @transaction.atomic
    def handle(self, *args, **opts):
        seed = opts["seed"]
        Reservation.objects.all().delete()
        Seat.objects.all().delete()
        Site.objects.all().delete()

        sites = {}
        seats = []
        for i, (code, name, city, oh, ch) in enumerate(SITES):
            site = Site.objects.create(code=code, name=name, city=city, open_hour=oh, close_hour=ch)
            sites[code] = site
            for n in range(1, 13):
                zone = ZONES[(n + i) % 3]
                seat_code = f"{'ABC'[n % 3]}-{n:02d}"
                seats.append(Seat.objects.create(
                    site=site, code=seat_code, zone=zone,
                    has_power=(n % 2 == 1),
                    hourly_price_cents=ZONE_PRICE[zone] + i * 100,
                    active=True,
                ))

        # 8 条历史预约（2026-12-27 的固定样本，不含任何真实客户信息）
        day = datetime(2026, 12, 27, 0, 0, tzinfo=TZ)
        names = ["王同学", "李同学", "陈同学", "赵同学", "周同学", "吴同学", "郑同学", "吴同学", "郑同学", "冯同学"]
        for k in range(8):
            seat = seats[(k * 5) % len(seats)]
            start_h = min(max(seat.site.open_hour + 1 + (h(seed, k) % 3), seat.site.open_hour), seat.site.close_hour - 2)
            st = day + timedelta(hours=start_h)
            en = st + timedelta(hours=1 + (k % 2))
            Reservation.objects.create(
                seat=seat, customer_name=names[k], phone=f"1380000{k:04d}",
                start_at=st, end_at=en,
                status="cancelled" if k in (2, 6) else "booked",
                source="pc", reference=f"R-SEED{k:04X}",
            )
        totals = (Site.objects.count(), Seat.objects.count(), Reservation.objects.count())
        self.stdout.write(f"SEED OK: {seed} sites={totals[0]} seats={totals[1]} reservations={totals[2]}")
