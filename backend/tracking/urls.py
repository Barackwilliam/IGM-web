from django.urls import path

from . import views

app_name = "tracking"

urlpatterns = [
    path("orders/<str:number>/<int:part_id>/live/", views.live_page, name="live"),
    path("orders/<str:number>/home-pin/", views.home_pin_page, name="home_pin"),
    path("delivery/<str:token>/", views.driver_page, name="driver"),
    path("delivery/<str:token>/here/", views.here_page, name="here"),
    path("delivery/<str:token>/stop/", views.stop_page, name="stop"),
]
