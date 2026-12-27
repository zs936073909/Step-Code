import json
from django.core.management.base import BaseCommand
from django.conf import settings
from bookings.services import run_outbox_dispatch


class Command(BaseCommand):
    help = "原子领取并派发未发布的 Outbox 事件（并发运行不重复投递）"

    def handle(self, *args, **options):
        import os
        sink = os.environ.get("WEBHOOK_SINK_URL", "")
        pub, fail = run_outbox_dispatch(sink)
        self.stdout.write(json.dumps({"published": pub, "failed": fail}))
