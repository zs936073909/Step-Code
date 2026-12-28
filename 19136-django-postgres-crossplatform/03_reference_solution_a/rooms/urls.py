from django.urls import path

from . import views

urlpatterns = [
    path("healthz", views.healthz),
    path("dashboard/", views.dashboard),
    path("m/", views.mobile_page),
    path("api/v1/seats/", views.seats_collection),
    path("api/v1/reservations/", views.reservations_collection),
    path("api/v1/reservations/<int:pk>/cancel/", views.reservation_cancel),
]
