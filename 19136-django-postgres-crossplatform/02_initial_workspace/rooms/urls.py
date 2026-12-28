from django.urls import path

from . import views

urlpatterns = [
    path("healthz", views.healthz),
    path("dashboard/", views.dashboard),
    path("api/v1/seats/", views.seats_list),
    path("api/v1/reservations/", views.reservations_collection),
    path("api/v1/reservations/<int:pk>/cancel/", views.reservation_cancel),
]
