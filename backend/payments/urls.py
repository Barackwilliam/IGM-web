from django.urls import path

from . import views

app_name = "payments"

urlpatterns = [
    path("orders/<str:number>/pay/", views.pay_page, name="pay"),
    path("orders/<str:number>/pay/<str:reference>/", views.waiting_page, name="waiting"),
    path("payments/message/", views.message_page, name="message"),
]
