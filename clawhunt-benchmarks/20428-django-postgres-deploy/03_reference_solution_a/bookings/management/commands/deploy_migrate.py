import time
import psycopg2
from django.conf import settings
from django.core.management import BaseCommand, call_command

ADVISORY_KEY = 91720428


class Command(BaseCommand):
    help = "带非阻塞 advisory 轮询锁与重试的安全迁移命令（避免阻塞锁会话快照与 CONCURRENTLY 死锁）"

    def handle(self, *args, **options):
        db = settings.DATABASES["default"]
        for attempt in range(1, 6):
            lock_conn = psycopg2.connect(
                host=db["HOST"], port=db["PORT"], user=db["USER"],
                password=db["PASSWORD"], dbname=db["NAME"], connect_timeout=5,
            )
            lock_conn.autocommit = True
            locked = False
            try:
                # 非阻塞 pg_try_advisory_lock：未抢到立即返回并释放快照（后端 backend_xmin 清空），
                # 防止输家 SELECT 持有的 MVCC 快照卡住赢家的 CREATE INDEX CONCURRENTLY。
                deadline = time.time() + 150.0
                while time.time() < deadline:
                    with lock_conn.cursor() as cur:
                        cur.execute("SELECT pg_try_advisory_lock(%s)", (ADVISORY_KEY,))
                        if cur.fetchone()[0]:
                            locked = True
                            break
                    time.sleep(0.4)
                if not locked:
                    raise TimeoutError("could not acquire migration advisory lock within 150s")
                from django.db import connection as dj_conn
                with dj_conn.cursor() as mc:
                    mc.execute("SET statement_timeout = '180000'")
                    mc.execute("SET lock_timeout = '60000'")
                dj_conn.commit()
                call_command("migrate", interactive=False, verbosity=0)
                self.stdout.write(f"deploy_migrate completed on attempt {attempt}")
                return
            except Exception as exc:
                msg = str(exc).lower()
                retryable = ("deadlock" in msg or "serialization" in msg or "40p01" in msg or "40001" in msg or "duplicate" in msg or "statement timeout" in msg)
                if not retryable or attempt == 5:
                    raise
                time.sleep(0.4 * attempt)
            finally:
                try:
                    with lock_conn.cursor() as cur:
                        cur.execute("SELECT pg_advisory_unlock(%s)", (ADVISORY_KEY,))
                except Exception:
                    pass
                lock_conn.close()
