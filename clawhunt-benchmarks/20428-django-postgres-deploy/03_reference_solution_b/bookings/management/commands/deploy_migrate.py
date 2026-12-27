import time
import psycopg2
from django.conf import settings
from django.core.management import BaseCommand, call_command

LOCK_ID = 91720428


class Command(BaseCommand):
    help = "B 方案：非阻塞 pg_try_advisory_lock 轮询 + 指数退避执行 migrate（杜绝快照-锁互等）"

    def handle(self, *args, **options):
        cfg = settings.DATABASES["default"]
        for attempt in range(1, 7):
            lc = psycopg2.connect(host=cfg["HOST"], port=cfg["PORT"], dbname=cfg["NAME"], user=cfg["USER"], password=cfg["PASSWORD"], connect_timeout=5)
            lc.autocommit = True
            ok = False
            try:
                t_end = time.time() + 150.0
                while time.time() < t_end:
                    with lc.cursor() as c:
                        c.execute("SELECT pg_try_advisory_lock(%s)", (LOCK_ID,))
                        if c.fetchone()[0]:
                            ok = True
                            break
                    time.sleep(0.35)
                if not ok:
                    raise TimeoutError("advisory lock acquire timed out")
                from django.db import connection as dj_c
                with dj_c.cursor() as c:
                    c.execute("SET statement_timeout = '180000'")
                    c.execute("SET lock_timeout = '60000'")
                dj_c.commit()
                call_command("migrate", interactive=False, verbosity=0)
                self.stdout.write("migrations applied cleanly")
                return
            except Exception as exc:
                if attempt == 6:
                    raise
                time.sleep(min(0.3 * (1.7 ** (attempt - 1)), 3.0))
            finally:
                try:
                    with lc.cursor() as c:
                        c.execute("SELECT pg_advisory_unlock(%s)", (LOCK_ID,))
                except Exception:
                    pass
                lc.close()
