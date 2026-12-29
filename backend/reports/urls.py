from django.urls import path

from . import views

app_name = "reports"

urlpatterns = [
    path("", views.reports_page, name="reports"),
    path("sales.csv", views.export_page, name="export"),
]
