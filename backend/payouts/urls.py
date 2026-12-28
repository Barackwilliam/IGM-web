from django.urls import path

from . import views

app_name = "payouts"

urlpatterns = [
    path("shop/money/number/", views.account_page, name="account"),
    path("shop/money/paid/", views.list_page, name="list"),
    path("shop/money/paid/<int:payout_id>/", views.payout_page, name="payout"),
]
