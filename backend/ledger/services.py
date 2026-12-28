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
    """Order imekamilika: ya refund ni ya mteja, IGM inachukua commission, inayobaki ni ya duka."""
    left = balances(part.entries)[Account.HELD] - part.refunded
    commission = min(part.commission, left)
    _move(Reason.PROBLEM, Account.HELD, Account.TO_REFUND, part.refunded, shop_order=part)
    _move(Reason.COMMISSION, Account.HELD, Account.COMMISSION, commission, shop_order=part)
    _move(Reason.EARNINGS, Account.HELD, Account.READY, left - commission, shop_order=part)


def owe_customer(part):
    """Sehemu imefutwa: iliyoshikiliwa ni ya kumrudishia mteja. Isiyolipiwa haina kitu."""
    held = balances(part.entries)[Account.HELD]
    _move(Reason.CANCELLED, Account.HELD, Account.TO_REFUND, held, shop_order=part)


def receive_unexpected(payment):
    _move(
        Reason.UNEXPECTED, Account.CUSTOMER, Account.REVIEW, payment.received or 0, payment=payment
    )


def return_to_customer(refund):
    """Refund imetumwa: pesa imetoka IGM."""
    if refund.payment:
        source, owed = {"payment": refund.payment}, Account.REVIEW
    else:
        source, owed = {"shop_order": refund.shop_order}, Account.TO_REFUND
    _move(Reason.REFUNDED, owed, Account.CUSTOMER, refund.amount, **source)


def pay_shop(part):
    """Payout imetumwa: pesa ya sehemu hii imefika kwa muuzaji."""
    ready = balances(part.entries)[Account.READY]
    _move(Reason.PAID_OUT, Account.READY, Account.SHOP, ready, shop_order=part)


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
