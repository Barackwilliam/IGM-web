"""Checkout na orders za mteja. Kila query inaanza na `request.user.orders`."""

import uuid

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_POST, require_safe

from accounts.decorators import phone_required
from config.places import map_settings
from delivery.models import Address, DeliveryRate
from refunds.models import Refund

from .cart import open_cart
from .forms import AnswerForm, CheckoutForm, ProblemForm
from .models import ProblemPhoto, ShopOrder
from .problems import answer, report_problem
from .services import (
    cancel_expired_orders,
    cancel_part,
    cancel_unpaid,
    confirm_received,
    order_again,
    place_order,
)
from .summary import summarize

PER_PAGE = 20
SHOWN_ADDRESSES = 5


@never_cache
@require_http_methods(["GET", "HEAD", "POST"])
@phone_required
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
            return redirect("payments:pay", order.number)

    summary = summarize(cart, form["region"].value())
    if not summary.lines or summary.has_problems:
        return redirect("orders:cart")  # cart inaeleza tatizo la kila bidhaa
    context = {
        "form": form,
        "summary": summary,
        "addresses": addresses,
        "address": address,
        **map_settings(),
    }
    return render(request, "orders/checkout.html", context)


@require_POST
@login_required
def forget_address_page(request, address_id):
    get_object_or_404(request.user.addresses, pk=address_id).delete()
    return redirect("account" if request.POST.get("from") == "account" else "orders:checkout")


@require_safe
@login_required
def list_page(request):
    orders = request.user.orders.prefetch_related(
        "shop_orders__shop", "shop_orders__items__variant__product__images"
    )
    page = Paginator(orders, PER_PAGE).get_page(request.GET.get("page"))
    return render(request, "orders/list.html", {"page": page})


@never_cache
@require_safe
@login_required
def order_page(request, number):
    cancel_expired_orders()
    return _show_order(request, number)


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


@require_POST
@login_required
def received_page(request, number, part_id):
    return _change_part(request, number, part_id, confirm_received, request.user)


@require_POST
@login_required
def cancel_part_page(request, number, part_id):
    reason = ShopOrder.CancelReason.CUSTOMER
    return _change_part(request, number, part_id, cancel_part, request.user, reason)


@require_POST
@login_required
def problem_page(request, number, part_id):
    form = _part_form(ProblemForm, part_id, request.POST, request.FILES)
    if not form.is_valid():
        return _show_order(request, number, failed=(part_id, form))
    return _change_part(request, number, part_id, report_problem, request.user, **form.cleaned_data)


@require_POST
@login_required
def answer_page(request, number, part_id):
    form = _part_form(AnswerForm, part_id, request.POST, request.FILES)
    if not form.is_valid():
        return _show_order(request, number, failed=(part_id, form))
    return _change_part(request, number, part_id, answer, request.user, **form.cleaned_data)


@never_cache
@require_safe
@login_required
def photo_page(request, number, part_id):
    """Picha ya ushahidi: mteja huyo, duka hilo, na staff tu."""
    part = get_object_or_404(ShopOrder, pk=part_id, order__number=number)
    return _private_photo(request, part, part.delivery_photo)


@never_cache
@require_safe
@login_required
def problem_photo_page(request, number, photo_id):
    order_photos = ProblemPhoto.objects.filter(message__shop_order__order__number=number)
    photo = get_object_or_404(order_photos, pk=photo_id)
    return _private_photo(request, photo.message.shop_order, photo.photo)


def _private_photo(request, part, photo):
    user = request.user
    allowed = user.is_staff or user.pk in (part.order.customer_id, part.shop.owner_id)
    if not (allowed and photo):
        raise Http404
    return FileResponse(photo.open(), content_type="image/webp")


def _change_part(request, number, part_id, change, *args, **details):
    parts = ShopOrder.objects.filter(order__customer=request.user, order__number=number)
    part = get_object_or_404(parts, pk=part_id)
    try:
        change(part, *args, **details)
    except ValidationError as error:
        messages.error(request, error.message)
    return redirect("orders:order", number)


def _part_form(form, part_id, *data):
    """Kila duka lina fomu yake kwenye ukurasa mmoja, kwa hiyo `id` zake zitofautiane."""
    return form(*data, auto_id=f"part-{part_id}-%s")


def _show_order(request, number, failed=(None, None)):
    """`failed` ni sehemu ambayo fomu yake ina makosa, na fomu yenyewe."""
    orders = request.user.orders.prefetch_related(
        "shop_orders__shop",
        "shop_orders__trip",
        "shop_orders__history",
        "shop_orders__items__variant__product__images",
        "shop_orders__messages__photos",
        "shop_orders__refunds",
    )
    order = get_object_or_404(orders, number=number)
    parts = order.shop_orders.all()
    failed_part, failed_form = failed
    for part in parts:
        form = AnswerForm if part.status == ShopOrder.Status.PROBLEM else ProblemForm
        part.form = failed_form if part.pk == failed_part else _part_form(form, part.pk)
    context = {
        "order": order,
        "can_pay": bool(settings.PAYMENT_PROVIDER),
        "unexpected": Refund.objects.filter(payment__order=order).order_by("pk"),
        "awaiting": any(part.status == ShopOrder.Status.AWAITING_PAYMENT for part in parts),
        "on_the_way": any(hasattr(part, "trip") for part in parts),
        **map_settings(),
        "cancelled": all(part.status == ShopOrder.Status.CANCELLED for part in parts),
    }
    return render(request, "orders/order.html", context)


def _checkout_form(request, address):
    rates = DeliveryRate.objects.all()
    if request.method == "POST":
        return CheckoutForm(request.POST, instance=Address(customer=request.user), rates=rates)

    region = request.GET.get("region") or address.region
    initial = {
        **address.details,
        "latitude": address.latitude,
        "longitude": address.longitude,
        "region": region,
        "checkout_key": uuid.uuid4(),
    }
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
