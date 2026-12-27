from django.urls import path

from . import views

app_name = "orders"

urlpatterns = [
    path("", views.cart_page, name="cart"),
    path("add/", views.add_page, name="add"),
    path("region/", views.region_page, name="region"),
    path("<int:item_id>/", views.quantity_page, name="quantity"),
    path("<int:item_id>/remove/", views.remove_page, name="remove"),
]
