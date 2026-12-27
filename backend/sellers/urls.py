from django.urls import path

from . import views

app_name = "sellers"

urlpatterns = [
    path("sell/", views.sign_up_page, name="sign_up"),
    path("shop/", views.home_page, name="home"),
    path("shop/open/", views.open_shop_page, name="open_shop"),
    path("shop/location/", views.location_page, name="location"),
    path("shop/verify/", views.verify_page, name="verify"),
]
