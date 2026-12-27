import json
from django.core.management.base import BaseCommand
from bookings.models import Booking, OutboxEvent


class Command(BaseCommand):
    help = "B 方案：SQL 差集找出缺少 booking.created Outbox 的预约并对账补齐"

    def add_arguments(self, parser):
        parser.add_argument("--dry-run", action="store_true", default=False)

    def handle(self, *args, **options):
        dry = options["dry_run"]
        with self._conn().cursor() as cur:
            cur.execute(
                "SELECT b.id, s.code, b.price_cents FROM bookings_booking b "
                "JOIN stores_store s ON s.id = b.store_id "
                "WHERE NOT EXISTS (SELECT 1 FROM bookings_outboxevent o WHERE o.topic='booking.created' AND o.aggregate_key = b.id::text) "
                "ORDER BY b.id"
            )
            missing = cur.fetchall()
        created = 0
        if not dry and missing:
            for bid, code, price in missing:
                _, was = OutboxEvent.objects.get_or_create(
                    dedupe_key=f"booking.created:{bid}",
                    defaults={"topic": "booking.created", "aggregate_key": str(bid), "payload": {"booking_id": bid, "store_code": code, "price_cents": price, "reconciled_by": "B"}},
                )
                if was:
                    created += 1
        self.stdout.write(json.dumps({"missing_found": len(missing), "created": 0 if dry else created, "would_create": len(missing) if dry else 0}))

    @staticmethod
    def _conn():
        from django.db import connection
        return connection
