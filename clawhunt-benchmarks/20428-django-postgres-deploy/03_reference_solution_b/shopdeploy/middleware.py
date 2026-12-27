import logging
from django.http import JsonResponse
from django.utils.deprecation import MiddlewareMixin

logger = logging.getLogger("shopdeploy")


class RequestLogMiddleware(MiddlewareMixin):
    def process_request(self, request):
        logger.info("request_start method=%s uri=%s", request.method, request.get_full_path())

    def process_response(self, request, response):
        logger.info("request_end method=%s code=%s", request.method, response.status_code)
        return response


class ExceptionEnvelopeMiddleware(MiddlewareMixin):
    def process_exception(self, request, exception):
        logger.error("caught_exception cls=%s uri=%s", type(exception).__name__, request.get_full_path())
        return JsonResponse({"error": "internal_error"}, status=500)
