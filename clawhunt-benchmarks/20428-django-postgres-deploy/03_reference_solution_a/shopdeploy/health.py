import logging
from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.http import JsonResponse

logger = logging.getLogger("shopdeploy.health")


def live(request):
    # 存活探针只看进程是否存活，绝不依赖数据库，避免 DB 抖动触发重启风暴。
    return JsonResponse({"status": "alive"})


def _check_db():
    with connection.cursor() as cur:
        cur.execute("SELECT 1")
        cur.fetchone()
    return True


def _check_migrations():
    executor = MigrationExecutor(connection)
    applied = executor.recorder.applied_migrations()
    disk = executor.loader.disk_migrations
    missing = [m for m in disk if m not in applied]
    targets = executor.loader.graph.leaf_nodes()
    pending = executor.migration_plan(targets)
    return len(missing) == 0 and len(pending) == 0


def ready(request):
    # 每次实时检查，不做长 TTL 缓存，保证迁移状态或 DB 状态变化后 1 个请求内即反映。
    db_ok = mig_ok = False
    try:
        db_ok = _check_db()
    except Exception:
        db_ok = False
    if db_ok:
        try:
            mig_ok = _check_migrations()
        except Exception:
            mig_ok = False
    ok = db_ok and mig_ok
    payload = {"status": "ready" if ok else "unready", "checks": {"database": bool(db_ok), "migrations": bool(mig_ok)}}
    return JsonResponse(payload, status=200 if ok else 503)
