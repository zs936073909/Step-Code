import os
from django.http import JsonResponse


def ping(request):
    return JsonResponse({"pong": True})


def diag_error(request):
    dsn = f"postgresql://{os.environ.get('PGUSER')}:{os.environ.get('PGPASSWORD')}@{os.environ.get('PGHOST')}:{os.environ.get('PGPORT')}/db"
    raise RuntimeError(f"simulated downstream connect failed dsn={dsn}")
