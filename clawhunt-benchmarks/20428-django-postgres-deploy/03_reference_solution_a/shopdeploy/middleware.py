import logging
from django.http import JsonResponse
from django.utils.deprecation import MiddlewareMixin
from bookings.logging_filter import redact_text

logger = logging.getLogger("shopdeploy")


class RequestLogMiddleware(MiddlewareMixin):
    def process_request(self, request):
        logger.info("HTTP_IN method=%s path=%s", request.method, redact_text(request.get_full_path()))

    def process_response(self, request, response):
        logger.info("HTTP_OUT method=%s status=%s path=%s", request.method, response.status_code, redact_text(request.get_full_path()))
        return response


class ExceptionEnvelopeMiddleware(MiddlewareMixin):
    def process_exception(self, request, exception):
        # 只记录异常类型与脱敏路径；响应绝不带堆栈、SQL 或环境变量。
        logger.error("UnhandledException type=%s path=%s", type(exception).__name__, redact_text(request.get_full_path()))
        return JsonResponse({"error": "internal_error"}, status=500)
