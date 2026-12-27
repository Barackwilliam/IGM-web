from functools import wraps

from django.conf import settings
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied, ValidationError
from django.shortcuts import redirect, render
from django.views.decorators.http import require_http_methods, require_safe

from config.forms import add_service_errors

from .forms import LocationForm, ShopForm, SignUpForm, VerificationForm
from .models import Shop
from .services import open_shop, register_seller, set_location, submit_for_review

form_page = require_http_methods(["GET", "HEAD", "POST"])


def shop_required(view):
    """Ipe view duka la aliyeingia. Hakuna njia ya kutaja duka la mtu mwingine."""

    @wraps(view)
    @login_required
    def wrapper(request):
        shop = Shop.objects.filter(owner=request.user).first()
        return view(request, shop) if shop else redirect("sellers:open_shop")

    return wrapper


@form_page
def sign_up_page(request):
    if request.user.is_authenticated:
        return redirect("sellers:home")

    form = SignUpForm(request.POST or None)
    if form.is_valid():
        try:
            seller = register_seller(**form.cleaned_data)
        except ValidationError as error:
            add_service_errors(form, error)
        else:
            login(request, seller)
            return redirect("sellers:open_shop")
    return render(request, "sellers/sign_up.html", {"form": form})


@form_page
@login_required
def open_shop_page(request):
    if request.user.is_staff:
        raise PermissionDenied("IGM staff cannot own a shop.")
    if Shop.objects.filter(owner=request.user).exists():
        return redirect("sellers:home")

    form = ShopForm(request.POST or None)
    if form.is_valid():
        try:
            open_shop(request.user, **form.cleaned_data)
        except ValidationError as error:
            add_service_errors(form, error)
        else:
            return redirect("sellers:home")
    return render(request, "sellers/open_shop.html", {"form": form, **_map_settings()})


@require_safe
@shop_required
def home_page(request, shop):
    return render(request, "sellers/home.html", {"shop": shop})


@form_page
@shop_required
def location_page(request, shop):
    form = LocationForm(request.POST or None, instance=shop)
    if form.is_valid():
        set_location(shop, **form.cleaned_data)
        return redirect("sellers:home")
    return render(request, "sellers/location.html", {"form": form, **_map_settings()})


@form_page
@shop_required
def verify_page(request, shop):
    if shop.status not in (Shop.Status.DRAFT, Shop.Status.REJECTED):
        return redirect("sellers:home")

    form = VerificationForm(request.POST or None)
    if form.is_valid():
        try:
            submit_for_review(shop, **form.cleaned_data)
        except ValidationError as error:
            add_service_errors(form, error)
        else:
            return redirect("sellers:home")
    return render(request, "sellers/verify.html", {"form": form})


def _map_settings():
    return {"map_tiles": settings.MAP_TILES, "map_attribution": settings.MAP_ATTRIBUTION}
