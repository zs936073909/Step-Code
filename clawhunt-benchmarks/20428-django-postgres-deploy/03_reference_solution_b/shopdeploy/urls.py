from django.http import JsonResponse
from django.urls import path
from shopdeploy import health_b
from bookings.api_views import booking_views, report_views, system_views


def index(request):
    return JsonResponse({"service": "ShopDeploy Booking SaaS", "build": "B"})


urlpatterns = [
    path("", index),
    path("api/ping", system_views.ping),
    path("healthz/live", health_b.liveness),
    path("healthz/ready", health_b.readiness),
    path("api/stores/<str:code>/daily-summary/", report_views.daily_summary),
    path("api/bookings/", booking_views.create_booking),
    path("api/bookings/<int:pk>/cancel", booking_views.cancel_booking),
    path("api/bookings/<int:pk>/cancel/", booking_views.cancel_booking),
    path("api/_diag/error", system_views.diag_error),
]
