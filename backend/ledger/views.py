"""Pesa ya muuzaji. Kila query inaanza na duka lake."""

from django.core.paginator import Paginator
from django.db.models import Sum
from django.shortcuts import render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_safe

from orders.models import ShopOrder
from sellers.decorators import shop_required

from .models import Account, Entry
from .services import balances

PER_PAGE = 20


@never_cache
@require_safe
@shop_required
def shop_page(request, shop):
    parts = shop.orders.filter(order__paid_at__isnull=False).select_related("order")
    parts = parts.prefetch_related("items").order_by("-order__paid_at", "-pk")
    money = balances(Entry.objects.filter(shop_order__shop=shop))
    # Muuzaji anaona kiasi atakachopata, kwa hiyo commission ya zilizoshikiliwa inatolewa.
    held_parts = parts.filter(status__in=ShopOrder.HELD_STATUSES)
    commission = held_parts.aggregate(total=Sum("commission"))["total"] or 0
    context = {
        "page": Paginator(parts, PER_PAGE).get_page(request.GET.get("page")),
        "held": money[Account.HELD] - commission,
        "ready": money[Account.READY],
    }
    return render(request, "ledger/shop.html", context)
