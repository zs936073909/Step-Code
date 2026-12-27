import json
import os
import urllib.request
from django.core.management.base import BaseCommand
from django.utils import timezone
from bookings.models import OutboxEvent


class Command(BaseCommand):
    help = "派发 Outbox（初始版本：全表重扫、无行锁、不跳过已发布）"

    def handle(self, *args, **options):
        sink = os.environ.get("WEBHOOK_SINK_URL", "")
        sent = 0
        for ev in OutboxEvent.objects.all().order_by("id"):
            if sink:
                try:
                    req = urllib.request.Request(sink, data=json.dumps(ev.payload).encode(), headers={"Content-Type": "application/json"})
                    urllib.request.urlopen(req, timeout=3).read()
                except Exception:
                    continue
            ev.published_at = timezone.now()
            ev.attempts += 1
            ev.save(update_fields=["published_at", "attempts"])
            sent += 1
        self.stdout.write(json.dumps({"sent": sent}))
