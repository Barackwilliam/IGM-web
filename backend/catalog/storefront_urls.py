from django.urls import path

from . import storefront

app_name = "store"

urlpatterns = [
    path("", storefront.home_page, name="home"),
    path("search/", storefront.search_page, name="search"),
    path("products/<int:product_id>/", storefront.product_page, name="product"),
]
