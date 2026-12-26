from django.contrib import admin
from django.urls import path

from accounts.forms import PhoneOrEmailAuthenticationForm

from .views import healthz

admin.site.site_header = "IGM"
admin.site.site_title = "IGM"
admin.site.index_title = "Usimamizi"
admin.site.login_form = PhoneOrEmailAuthenticationForm

urlpatterns = [
    path("admin/", admin.site.urls),
    path("healthz", healthz, name="healthz"),
]
