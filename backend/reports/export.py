"""Faili la mhasibu: mstari mmoja kwa kila sehemu ya duka iliyolipiwa ndani ya kipindi."""

import csv

from django.db.models import Q, Sum
from django.utils import timezone
from django.utils.translation import gettext as _

from ledger.models import Entry
from orders.models import ShopOrder

Reason = Entry.Reason
MONEY = [
    Reason.PRODUCTS,
    Reason.DELIVERY,
    Reason.COMMISSION,
    Reason.EARNINGS,
    Reason.PAID_OUT,
    Reason.REFUNDED,
]


def write_csv(file, period):
    file.write("\ufeff")  # bila hii Excel inaharibu herufi zisizo za Kiingereza
    writer = csv.writer(file)
    words = [_("Paid on"), _("Order"), _("Shop"), _("Region"), _("Status")]
    writer.writerow([*words, *(reason.label for reason in MONEY), _("Payout number")])
    for part in _parts(period).iterator():
        writer.writerow([_safe(cell) for cell in _row(part)])


def _parts(period):
    parts = ShopOrder.objects.filter(
        order__paid_at__gte=period.start, order__paid_at__lt=period.end
    )
    money = {reason: Sum("entries__amount", filter=Q(entries__reason=reason)) for reason in MONEY}
    parts = parts.select_related("order", "shop", "payout").annotate(
        **{f"money_{reason}": amount for reason, amount in money.items()}
    )
    return parts.order_by("order__paid_at", "pk")


def _row(part):
    order = part.order
    return [
        timezone.localtime(order.paid_at).strftime("%Y-%m-%d %H:%M"),
        order.number,
        part.shop.name,
        order.get_region_display(),
        part.get_status_display(),
        *(getattr(part, f"money_{reason}") or 0 for reason in MONEY),
        part.payout.transaction_number if part.payout else "",
    ]


def _safe(cell):
    """Jina la duka linaloanza na "=" lisiwe formula ndani ya Excel ya mhasibu."""
    if isinstance(cell, str) and cell.startswith(("=", "+", "-", "@", "\t", "\r")):
        return f"'{cell}"
    return cell
