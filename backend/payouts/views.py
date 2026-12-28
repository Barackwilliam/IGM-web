"""Malipo ya muuzaji. Kila query inaanza na duka lake."""

from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_safe

from sellers.decorators import form_page, shop_required

from .accounts import submit_account
from .forms import AccountForm
from .models import Payout

PER_PAGE = 20


@never_cache
@form_page
@shop_required
def account_page(request, shop):
    form = AccountForm(request.POST or None, owner=request.user)
    if form.is_valid():
        details = {name: form.cleaned_data[name] for name in form.Meta.fields}
        submit_account(shop, **details)
        return redirect("ledger:shop")
    return render(request, "payouts/account.html", {"form": form})


@never_cache
@require_safe
@shop_required
def list_page(request, shop):
    payouts = shop.payouts.filter(status=Payout.Status.SENT).select_related("account")
    page = Paginator(payouts, PER_PAGE).get_page(request.GET.get("page"))
    return render(request, "payouts/list.html", {"page": page})


@never_cache
@require_safe
@shop_required
def payout_page(request, shop, payout_id):
    payouts = shop.payouts.filter(status=Payout.Status.SENT).select_related("account")
    payout = get_object_or_404(payouts, pk=payout_id)
    parts = payout.orders.select_related("order").prefetch_related("items")
    return render(request, "payouts/payout.html", {"payout": payout, "parts": parts})
