from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.contrib.auth.views import LogoutView
from django.urls import include, path
from django.utils.translation import gettext_lazy as _
from django.views.i18n import set_language

from accounts.forms import StaffLoginForm
from accounts.security_views import (
    change_phone_page,
    forgot_password_page,
    new_password_page,
    two_step_page,
    verify_phone_page,
)
from accounts.views import LoginPage, account_page, sign_up_page
from assistant.views import suggest

from .views import healthz

admin.site.site_header = "IGM"
admin.site.site_title = "IGM"
admin.site.index_title = _("Administration")
admin.site.login_form = StaffLoginForm

urlpatterns = [
    path("admin/reports/", include("reports.urls")),
    path("admin/", admin.site.urls),
    path("healthz", healthz, name="healthz"),
    path("language/", set_language, name="set_language"),
    path("login/", LoginPage.as_view(), name="login"),
    path("join/", sign_up_page, name="sign_up"),
    path("account/", account_page, name="account"),
    path("account/phone/", verify_phone_page, name="verify_phone"),
    path("account/phone/change/", change_phone_page, name="change_phone"),
    path("forgot-password/", forgot_password_page, name="forgot_password"),
    path("forgot-password/new/", new_password_page, name="new_password"),
    path("two-step/", two_step_page, name="two_step"),
    path("logout/", LogoutView.as_view(), name="logout"),
    path("shop/products/suggest/", suggest, name="suggest"),
    path("shop/products/", include("catalog.urls")),
    path("", include("tracking.urls")),
    path("", include("orders.urls")),
    path("", include("payments.urls")),
    path("", include("ledger.urls")),
    path("", include("payouts.urls")),
    path("", include("catalog.storefront_urls")),
    path("", include("sellers.urls")),
]

# Dev tu: static() hairudishi kitu DEBUG ikiwa False.
urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
