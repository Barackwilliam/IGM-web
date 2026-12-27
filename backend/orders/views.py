"""Checkout na orders za mteja. Kila query inaanza na `request.user.orders`."""

import uuid

from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_POST, require_safe

from delivery.models import Address, DeliveryRate

from .cart import open_cart
from .forms import CheckoutForm
from .models import ShopOrder
from .services import cancel_expired_orders, cancel_unpaid, order_again, place_order
from .summary import summarize

PER_PAGE = 20
SHOWN_ADDRESSES = 5


@never_cache
@require_http_methods(["GET", "HEAD", "POST"])
@login_required
def checkout_page(request):
    cancel_expired_orders()  # stock ya wengine wasiolipa irudi kabla ya kuhesabu
    cart = open_cart(request)
    addresses = list(request.user.addresses.all()[:SHOWN_ADDRESSES])
    address = _address_to_show(request, cart, addresses)
    form = _checkout_form(request, address)
    if request.method == "POST" and form.is_valid():
        try:
            order = place_order(
                request.user,
                form.instance,
                checkout_key=form.cleaned_data["checkout_key"],
                seen_total=form.cleaned_data["seen_total"],
            )
        except ValidationError as error:
            form.add_error(None, error)
        else:
            return redirect("orders:order", order.number)

    summary = summarize(cart, form["region"].value())
    if not summary.lines or summary.has_problems:
        return redirect("orders:cart")  # cart inaeleza tatizo la kila bidhaa
    context = {"form": form, "summary": summary, "addresses": addresses, "address": address}
    return render(request, "orders/checkout.html", context)


@require_POST
@login_required
def forget_address_page(request, address_id):
    get_object_or_404(request.user.addresses, pk=address_id).delete()
    return redirect("orders:checkout")


@require_safe
@login_required
def list_page(request):
    orders = request.user.orders.prefetch_related("shop_orders__shop")
    page = Paginator(orders, PER_PAGE).get_page(request.GET.get("page"))
    return render(request, "orders/list.html", {"page": page})


@never_cache
@require_safe
@login_required
def order_page(request, number):
    cancel_expired_orders()
    orders = request.user.orders.prefetch_related(
        "shop_orders__shop", "shop_orders__items__variant__product__images"
    )
    order = get_object_or_404(orders, number=number)
    parts = order.shop_orders.all()
    context = {
        "order": order,
        "awaiting": any(part.status == ShopOrder.Status.AWAITING_PAYMENT for part in parts),
        "cancelled": all(part.status == ShopOrder.Status.CANCELLED for part in parts),
    }
    return render(request, "orders/order.html", context)


@require_POST
@login_required
def cancel_page(request, number):
    cancel_unpaid(get_object_or_404(request.user.orders, number=number), request.user)
    return redirect("orders:order", number)


@require_POST
@login_required
def again_page(request, number):
    order_again(get_object_or_404(request.user.orders, number=number), open_cart(request))
    return redirect("orders:cart")


def _checkout_form(request, address):
    rates = DeliveryRate.objects.all()
    if request.method == "POST":
        return CheckoutForm(request.POST, instance=Address(customer=request.user), rates=rates)

    region = request.GET.get("region") or address.region
    initial = {**address.details, "region": region, "checkout_key": uuid.uuid4()}
    return CheckoutForm(initial=initial, rates=rates)


def _address_to_show(request, cart, addresses):
    """Aliyoichagua; au ya mwisho ya mkoa aliouchagua kwenye cart; au mpya yenye jina lake."""
    chosen = request.GET.get("address")
    for address in addresses:
        if str(address.pk) == chosen:
            return address
    if chosen is None:
        for address in addresses:
            if cart.region in ("", address.region):
                return address
    user = request.user
    return Address(recipient=user.full_name, phone=user.phone, region=cart.region)
