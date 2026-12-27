from django.contrib.auth import login
from django.contrib.auth.views import LoginView
from django.core.exceptions import ValidationError
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_http_methods

from config.forms import add_service_errors

from .forms import LoginForm, SignUpForm
from .models import Role
from .services import register


class LoginPage(LoginView):
    template_name = "accounts/login.html"
    authentication_form = LoginForm
    redirect_authenticated_user = True

    def get_default_redirect_url(self):
        return _home_of(self.request.user)


@require_http_methods(["GET", "HEAD", "POST"])
def sign_up_page(request):
    """Account ya mteja. Muuzaji ana ukurasa wake: sellers.views.sign_up_page."""
    next_url = _safe_next(request)
    if request.user.is_authenticated:
        return redirect(next_url or _home_of(request.user))

    form = SignUpForm(request.POST or None)
    if form.is_valid():
        try:
            customer = register(role=Role.CUSTOMER, **form.cleaned_data)
        except ValidationError as error:
            add_service_errors(form, error)
        else:
            login(request, customer)
            return redirect(next_url or _home_of(customer))
    return render(request, "accounts/sign_up.html", {"form": form, "next": next_url})


def _home_of(user):
    if user.is_staff:
        return reverse("admin:index")
    return reverse("sellers:home" if user.role == Role.SELLER else "store:home")


def _safe_next(request):
    """Ukurasa wa kurudi baada ya kujisajili; wa tovuti nyingine unapuuzwa."""
    url = request.POST.get("next") or request.GET.get("next") or ""
    is_ours = url_has_allowed_host_and_scheme(
        url, allowed_hosts={request.get_host()}, require_https=request.is_secure()
    )
    return url if is_ours else ""
