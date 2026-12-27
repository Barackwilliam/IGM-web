from django.urls import path

from . import views

app_name = "catalog"

urlpatterns = [
    path("", views.list_page, name="list"),
    path("add/", views.add_page, name="add"),
    path("<int:product_id>/", views.product_page, name="product"),
    path("<int:product_id>/edit/", views.edit_page, name="edit"),
    path("<int:product_id>/submit/", views.submit, name="submit"),
    path("<int:product_id>/options/", views.add_option, name="add_option"),
    path(
        "<int:product_id>/options/<int:option_id>/remove/",
        views.remove_option,
        name="remove_option",
    ),
    path("<int:product_id>/photos/", views.add_photos, name="add_photos"),
    path("<int:product_id>/photos/<int:photo_id>/remove/", views.remove_photo, name="remove_photo"),
    path("<int:product_id>/photos/<int:photo_id>/main/", views.set_main_photo, name="main_photo"),
]
