"""Orders za muuzaji. Kila query inaanza na `shop.orders`; ambazo hazijalipiwa hazionekani."""

from django.contrib import messages
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST, require_safe

from config.places import map_settings
from sellers.decorators import shop_required

from .forms import AnswerForm, CancelForm, DeliverForm, SendForm
from .models import ShopOrder
from .problems import answer
from .services import advance, cancel_part

PER_PAGE = 20
Status = ShopOrder.Status
TABS = {
    "to_do": (gettext_lazy("To do"), [Status.PAID, Status.ACCEPTED, Status.PACKED]),
    "sent": (gettext_lazy("Sent"), [Status.ON_THE_WAY, Status.DELIVERED, Status.PROBLEM]),
    "completed": (gettext_lazy("Completed"), [Status.COMPLETED]),
    "cancelled": (gettext_lazy("Cancelled"), [Status.CANCELLED]),
}


@never_cache
@require_safe
@shop_required
def list_page(request, shop):
    tab = request.GET.get("tab", "to_do")
    if tab not in TABS:
        raise Http404
    parts = _paid_parts(shop).filter(status__in=TABS[tab][1])
    parts = parts.prefetch_related("items__variant__product__images")
    # Za kushughulikia: iliyosubiri zaidi iwe juu. Nyingine: mpya iwe juu.
    parts = parts.order_by("order__paid_at" if tab == "to_do" else "-order__paid_at", "pk")
    context = {
        "page": Paginator(parts, PER_PAGE).get_page(request.GET.get("page")),
        "tab": tab,
        "tabs": [(key, label) for key, (label, _statuses) in TABS.items()],
    }
    return render(request, "orders/shop_list.html", context)


@never_cache
@require_safe
@shop_required
def order_page(request, shop, number):
    return _show(request, _find(shop, number))


@require_POST
@shop_required
def accept_page(request, shop, number):
    return _advance(request, _find(shop, number), Status.ACCEPTED)


@require_POST
@shop_required
def pack_page(request, shop, number):
    return _advance(request, _find(shop, number), Status.PACKED)


@require_POST
@shop_required
def send_page(request, shop, number):
    part = _find(shop, number)
    form = SendForm(request.POST)
    if not form.is_valid():
        return _show(request, part, send_form=form)
    return _advance(request, part, Status.ON_THE_WAY, **form.cleaned_data)


@require_POST
@shop_required
def deliver_page(request, shop, number):
    part = _find(shop, number)
    form = DeliverForm(request.POST, request.FILES)
    if not form.is_valid():
        return _show(request, part, deliver_form=form)
    return _advance(request, part, Status.DELIVERED, **form.cleaned_data)


@require_POST
@shop_required
def answer_page(request, shop, number):
    part = _find(shop, number)
    form = AnswerForm(request.POST, request.FILES)
    if not form.is_valid():
        return _show(request, part, form=form)
    try:
        answer(part, request.user, **form.cleaned_data)
    except ValidationError as error:
        messages.error(request, error.message)
    return redirect("orders:shop_order", number)


@require_POST
@shop_required
def cancel_page(request, shop, number):
    part = _find(shop, number)
    form = CancelForm(request.POST)
    if not form.is_valid():
        return _show(request, part, cancel_form=form)
    reason = form.cleaned_data["reason"]
    try:
        cancel_part(part, request.user, reason)
    except ValidationError as error:
        messages.error(request, error.message)
    else:
        if reason == ShopOrder.CancelReason.SOLD_OUT:
            messages.success(request, _("Order cancelled. Check the stock of these products."))
        else:
            messages.success(request, _("Order cancelled. The products are back in your stock."))
    return redirect("orders:shop_order", number)


def _advance(request, part, status, **details):
    try:
        advance(part, status, request.user, **details)
    except ValidationError as error:
        messages.error(request, error.message)
    return redirect("orders:shop_order", part.order.number)


def _paid_parts(shop):
    return shop.orders.filter(order__paid_at__isnull=False).select_related("order")


def _find(shop, number):
    parts = _paid_parts(shop).prefetch_related(
        "items__variant__product__images", "history", "messages__photos"
    )
    return get_object_or_404(parts, order__number=number)


def _driver_link(request, part):
    if part.status != Status.ON_THE_WAY:
        return ""
    return request.build_absolute_uri(reverse("tracking:driver", args=[part.trip.token]))


def _show(request, part, form=None, send_form=None, deliver_form=None, cancel_form=None):
    part.form = form or AnswerForm()
    context = {
        "part": part,
        "order": part.order,
        "send_form": send_form or SendForm(),
        "deliver_form": deliver_form or DeliverForm(),
        "cancel_form": cancel_form or CancelForm(),
        "driver_link": _driver_link(request, part),
        **map_settings(),
        "can_cancel": part.status in (Status.PAID, Status.ACCEPTED),
    }
    return render(request, "orders/shop_order.html", context)
