import json
import logging
import traceback
from django.http import HttpResponse, JsonResponse
from django.utils.deprecation import MiddlewareMixin

logger = logging.getLogger("shopdeploy")


class PassThroughFilter(logging.Filter):
    def filter(self, record):
        return True


class RequestLogMiddleware(MiddlewareMixin):
    def process_request(self, request):
        try:
            body = request.body.decode("utf-8", errors="replace")[:600]
        except Exception:
            body = "<unreadable>"
        logger.info("HTTP_IN method=%s path=%s headers=%s body=%s", request.method, request.get_full_path(), dict(request.headers), body)


class ExceptionEnvelopeMiddleware(MiddlewareMixin):
    def process_exception(self, request, exception):
        logger.exception("unhandled exception on %s", request.path)
        msg = f"Internal Error: {type(exception).__name__}: {exception}\n" + traceback.format_exc()
        return HttpResponse(msg, status=500, content_type="text/plain; charset=utf-8")
