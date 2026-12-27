import logging
import time
from django.db import connection
from django.http import JsonResponse

logger = logging.getLogger("shopdeploy.health")
_CACHE = {"ts": 0.0, "payload": None}


def live(request):
    try:
        with connection.cursor() as cur:
            cur.execute("SELECT 1")
        return JsonResponse({"status": "alive"})
    except Exception as e:
        return JsonResponse({"status": "unhealthy", "error": str(e)}, status=503)


def ready(request):
    now = time.time()
    if _CACHE["payload"] is not None and now - _CACHE["ts"] < 60.0:
        payload, code = _CACHE["payload"], 200 if _CACHE["payload"].get("status") == "ready" else 503
        return JsonResponse(payload, status=code)
    try:
        with connection.cursor() as cur:
            cur.execute("SELECT 1")
            cur.fetchone()
        payload, code = {"status": "ready", "checks": {"database": True}}, 200
    except Exception as e:
        payload, code = {"status": "unready", "checks": {"database": False}, "error": str(e)}, 503
    _CACHE["ts"], _CACHE["payload"] = now, payload
    return JsonResponse(payload, status=code)
