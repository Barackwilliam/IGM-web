from django.contrib import messages
from django.contrib.auth import login, update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView
from django.core.exceptions import ValidationError
from django.db import transaction
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.utils.translation import gettext as _
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from audit.services import record
from config.forms import add_service_errors

from . import limits
from .forms import DetailsForm, LoginForm, PasswordForm, SignUpForm
from .models import Role
from .services import register


class LoginPage(LoginView):
    template_name = "accounts/login.html"
    authentication_form = LoginForm
    redirect_authenticated_user = True

    def get_default_redirect_url(self):
        return home_of(self.request.user)


@require_http_methods(["GET", "HEAD", "POST"])
def sign_up_page(request):
    """Account ya mteja. Muuzaji ana ukurasa wake: sellers.views.sign_up_page."""
    next_url = safe_next(request)
    if request.user.is_authenticated:
        return redirect(next_url or home_of(request.user))

    form = SignUpForm(request.POST or None)
    if form.is_valid():
        try:
            limits.spend(limits.SIGN_UP, limits.network_of(request))
            customer = register(role=Role.CUSTOMER, **form.cleaned_data)
        except ValidationError as error:
            add_service_errors(form, error)
        else:
            login(request, customer)
            return redirect(next_url or home_of(customer))
    return render(request, "accounts/sign_up.html", {"form": form, "next": next_url})


@never_cache
@require_http_methods(["GET", "HEAD", "POST"])
@login_required
def account_page(request):
    saving = request.POST.get("save")
    details = DetailsForm(request.POST if saving == "details" else None, instance=request.user)
    password = PasswordForm(request.user, request.POST if saving == "password" else None)
    if details.is_valid():
        details.save()
        messages.success(request, _("Saved."))
        return redirect("account")
    if password.is_valid():
        with transaction.atomic():
            password.save()
            record(request.user, "user.password_changed", request.user, request=request)
        update_session_auth_hash(request, request.user)  # asitolewe kwenye simu hii
        messages.success(request, _("Your password was changed."))
        return redirect("account")
    context = {
        "details": details,
        "password": password,
        "addresses": request.user.addresses.all(),
    }
    return render(request, "accounts/account.html", context)


def home_of(user):
    if user.is_staff:
        return reverse("admin:index")
    return reverse("sellers:home" if user.role == Role.SELLER else "store:home")


def safe_next(request):
    """Ukurasa wa kurudi baada ya kujisajili; wa tovuti nyingine unapuuzwa."""
    url = request.POST.get("next") or request.GET.get("next") or ""
    is_ours = url_has_allowed_host_and_scheme(
        url, allowed_hosts={request.get_host()}, require_https=request.is_secure()
    )
    return url if is_ours else ""
