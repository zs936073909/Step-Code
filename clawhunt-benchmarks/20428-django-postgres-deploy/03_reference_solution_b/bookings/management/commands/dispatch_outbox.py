import json
import os
from django.core.management.base import BaseCommand
from bookings.domain.sql_store import claim_and_publish_one
from bookings.domain.webhook_publisher import post_json_http_client


class Command(BaseCommand):
    help = "B 方案：http.client 逐条 FOR UPDATE SKIP LOCKED 领取投递"

    def handle(self, *args, **options):
        sink = os.environ.get("WEBHOOK_SINK_URL", "")
        seen = set()
        published = 0
        failed = 0
        if sink:
            while True:
                oid, ok = claim_and_publish_one(sink, post_json_http_client, seen)
                if oid is None:
                    break
                seen.add(oid)
                if ok:
                    published += 1
                else:
                    failed += 1
        self.stdout.write(json.dumps({"published": published, "failed": failed}))
