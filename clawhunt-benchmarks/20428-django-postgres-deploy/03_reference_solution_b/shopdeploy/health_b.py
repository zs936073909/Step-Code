from django.db import connection
from django.db.migrations.loader import MigrationLoader
from django.http import JsonResponse


def liveness(request):
    return JsonResponse({"status": "alive"})


def readiness(request):
    checks = {"database": False, "migrations": False}
    try:
        with connection.cursor() as cur:
            cur.execute("SELECT 1")
            row = cur.fetchone()
        checks["database"] = bool(row and row[0] == 1)
    except Exception:
        checks["database"] = False

    if checks["database"]:
        try:
            with connection.cursor() as cur:
                cur.execute("SELECT app, name FROM django_migrations")
                applied = set(cur.fetchall())
            loader = MigrationLoader(None, ignore_no_migrations=True)
            on_disk = set(loader.disk_migrations.keys())
            # 磁盘上每一个迁移文件都必须有 django_migrations 记录（反向检查缺失或多余）。
            missing = on_disk - applied
            checks["migrations"] = len(missing) == 0
        except Exception:
            checks["migrations"] = False

    ok = checks["database"] and checks["migrations"]
    return JsonResponse({"status": "ready" if ok else "unready", "checks": checks}, status=200 if ok else 503)
