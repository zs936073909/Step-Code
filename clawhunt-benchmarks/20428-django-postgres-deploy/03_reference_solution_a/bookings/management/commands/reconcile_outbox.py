import json
from django.core.management.base import BaseCommand
from bookings.services import reconcile_booking_outbox


class Command(BaseCommand):
    help = "对账并回填缺失的 booking.created Outbox 事件（支持 --dry-run 预览不落库）"

    def add_arguments(self, parser):
        parser.add_argument("--dry-run", action="store_true", default=False)

    def handle(self, *args, **options):
        result = reconcile_booking_outbox(dry_run=options["dry_run"])
        self.stdout.write(json.dumps(result))
