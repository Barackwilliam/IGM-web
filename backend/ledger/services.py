"""Daftari la pesa. `orders.services.change_status` inaita functions hizi hatua ikibadilika."""

from decimal import Decimal

from django.db.models import Q, Sum

from .models import Account, Entry

Reason = Entry.Reason


def hold(part):
    """Mteja amelipa: pesa inashikiliwa, bado si ya duka wala ya IGM."""
    _move(Reason.PRODUCTS, Account.CUSTOMER, Account.HELD, part.products_total, shop_order=part)
    _move(Reason.DELIVERY, Account.CUSTOMER, Account.HELD, part.delivery_price, shop_order=part)


def release(part):
    """Mteja amethibitisha: IGM inachukua commission, inayobaki ni ya duka."""
    held = balances(part.entries)[Account.HELD]
    commission = min(part.commission, held)
    _move(Reason.COMMISSION, Account.HELD, Account.COMMISSION, commission, shop_order=part)
    _move(Reason.EARNINGS, Account.HELD, Account.READY, held - commission, shop_order=part)


def owe_customer(part):
    """Sehemu imefutwa: iliyoshikiliwa ni ya kumrudishia mteja. Isiyolipiwa haina kitu."""
    held = balances(part.entries)[Account.HELD]
    _move(Reason.CANCELLED, Account.HELD, Account.TO_REFUND, held, shop_order=part)


def receive_unexpected(payment):
    _move(
        Reason.UNEXPECTED, Account.CUSTOMER, Account.REVIEW, payment.received or 0, payment=payment
    )


def balances(entries):
    """Kiasi kilichomo kwenye kila akaunti, kwa mistari uliyopewa."""
    sums = entries.aggregate(
        **{f"{account}_in": Sum("amount", filter=Q(to_account=account)) for account in Account},
        **{f"{account}_out": Sum("amount", filter=Q(from_account=account)) for account in Account},
    )
    return {
        account: (sums[f"{account}_in"] or Decimal(0)) - (sums[f"{account}_out"] or Decimal(0))
        for account in Account
    }


def _move(reason, from_account, to_account, amount, **source):
    if amount:
        Entry.objects.create(
            reason=reason, from_account=from_account, to_account=to_account, amount=amount, **source
        )
