from django.urls import path

from . import views

urlpatterns = [
    path("healthz", views.healthz),
    path("dashboard/", views.dashboard),
    path("m/", views.mobile_page),
    path("api/v1/seats/", views.SeatsView.as_view()),
    path("api/v1/reservations/", views.ReservationsView.as_view()),
    path("api/v1/reservations/<int:pk>/cancel/", views.CancelView.as_view()),
]
