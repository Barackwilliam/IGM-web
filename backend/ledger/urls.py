from django.urls import path

from . import views

app_name = "ledger"

urlpatterns = [path("shop/money/", views.shop_page, name="shop")]
