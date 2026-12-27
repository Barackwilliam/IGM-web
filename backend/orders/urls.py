from django.urls import path

from . import cart_views, views

app_name = "orders"

urlpatterns = [
    path("cart/", cart_views.cart_page, name="cart"),
    path("cart/add/", cart_views.add_page, name="add"),
    path("cart/region/", cart_views.region_page, name="region"),
    path("cart/<int:item_id>/", cart_views.quantity_page, name="quantity"),
    path("cart/<int:item_id>/remove/", cart_views.remove_page, name="remove"),
    path("checkout/", views.checkout_page, name="checkout"),
    path("checkout/forget/<int:address_id>/", views.forget_address_page, name="forget_address"),
    path("orders/", views.list_page, name="list"),
    path("orders/<str:number>/", views.order_page, name="order"),
    path("orders/<str:number>/cancel/", views.cancel_page, name="cancel"),
    path("orders/<str:number>/again/", views.again_page, name="again"),
]
