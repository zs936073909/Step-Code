from django.http import JsonResponse
from django.urls import path
from shopdeploy import health
from bookings import views


def index(request):
    return JsonResponse({
        "service": "ShopDeploy Booking SaaS",
        "endpoints": ["/healthz/live", "/healthz/ready", "/api/ping", "/api/stores/<code>/daily-summary/", "/api/bookings/"],
    })


urlpatterns = [
    path("", index),
    path("api/ping", views.ping),
    path("healthz/live", health.live),
    path("healthz/ready", health.ready),
    path("api/stores/<str:code>/daily-summary/", views.daily_summary),
    path("api/bookings/", views.create_booking),
    path("api/bookings/<int:pk>/cancel", views.cancel_booking),
    path("api/bookings/<int:pk>/cancel/", views.cancel_booking),
    path("api/_diag/error", views.diag_error),
]
