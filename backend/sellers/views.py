from datetime import timedelta

from django.conf import settings
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied, ValidationError
from django.shortcuts import redirect, render
from django.utils import timezone
from django.views.decorators.http import require_safe

from accounts import limits
from accounts.decorators import phone_required
from config.forms import add_service_errors
from orders.models import ShopOrder
from orders.sales import best_sellers, daily_sales, sales_since

from .decorators import form_page, shop_required
from .forms import LocationForm, SellerSignUpForm, ShopForm, VerificationForm
from .models import Shop
from .services import open_shop, register_seller, set_location, submit_for_review

SALES_DAYS = 30
CHART_DAYS = 14


@form_page
def sign_up_page(request):
    if request.user.is_authenticated:
        return redirect("sellers:home")

    form = SellerSignUpForm(request.POST or None)
    if form.is_valid():
        try:
            limits.spend(limits.SIGN_UP, limits.network_of(request))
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
    context = {"form": form, "layout": "base.html", **_map_settings()}
    return render(request, "sellers/open_shop.html", context)


@require_safe
@shop_required
def home_page(request, shop):
    has_products = shop.products.exists()
    was_sent = shop.status in (Shop.Status.PENDING, Shop.Status.APPROVED)
    context = {
        "shop": shop,
        "has_products": has_products,
        "steps_done": [True, shop.is_on_map, was_sent, has_products],
        "ai_available": bool(settings.GEMINI_API_KEY),
    }
    if shop.status == Shop.Status.APPROVED:
        context["needs_payout_account"] = not shop.payout_accounts.exists()
    if shop.status == Shop.Status.APPROVED and has_products:
        context |= _sales(shop)
    return render(request, "sellers/home.html", context)


@form_page
@shop_required
def location_page(request, shop):
    form = LocationForm(request.POST or None, instance=shop)
    if form.is_valid():
        set_location(shop, **form.cleaned_data)
        return redirect("sellers:home")
    return render(request, "sellers/location.html", {"form": form, **_map_settings()})


@form_page
@phone_required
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


def _sales(shop):
    since = timezone.now() - timedelta(days=SALES_DAYS)
    live = shop.products.filter(status=Shop.Status.APPROVED).for_cards()
    paid = shop.orders.filter(order__paid_at__isnull=False).select_related("order")
    to_do = [ShopOrder.Status.PAID, ShopOrder.Status.ACCEPTED, ShopOrder.Status.PACKED]
    latest = paid.prefetch_related("items__variant__product__images")
    return {
        "days": SALES_DAYS,
        "sales": sales_since(shop, since),
        "best_sellers": best_sellers(shop, since),
        "chart": daily_sales(shop, CHART_DAYS),
        "to_do": paid.filter(status__in=to_do).count(),
        "live": live.count(),
        "sold_out": live.filter(in_stock=False).count(),
        "latest": latest.order_by("-order__paid_at", "-pk")[:4],
    }


def _map_settings():
    return {"map_tiles": settings.MAP_TILES, "map_attribution": settings.MAP_ATTRIBUTION}
