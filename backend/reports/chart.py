"""Grafu ya mauzo: kwa siku, wiki au mwezi kutegemea urefu wa kipindi."""

from datetime import timedelta
from decimal import Decimal

from django.db.models import DateField, Sum
from django.db.models.functions import TruncDay, TruncMonth, TruncWeek
from django.utils.translation import gettext as _

from .services import sold

LONGEST_BY_DAY = 31
LONGEST_BY_WEEK = 183


def sales_chart(period):
    title, cut, starts = _steps(period)
    paid_at = cut("shop_order__order__paid_at", output_field=DateField())
    rows = sold(period).annotate(start=paid_at).values("start").annotate(total=Sum("amount"))
    amounts = {row["start"]: row["total"] for row in rows}
    top = _round_up(max(amounts.values(), default=0))
    bars = [
        {"start": start, "amount": amounts.get(start, 0), "height": _height(amounts, start, top)}
        for start in starts
    ]
    return {"title": title, "bars": bars, "top": top, "middle": top / 2}


def _steps(period):
    if period.days <= LONGEST_BY_DAY:
        days = [period.first + timedelta(days=number) for number in range(period.days)]
        return _("Sales by day"), TruncDay, days
    if period.days <= LONGEST_BY_WEEK:
        monday = period.first - timedelta(days=period.first.weekday())
        weeks = range((period.last - monday).days // 7 + 1)
        return _("Sales by week"), TruncWeek, [monday + timedelta(weeks=week) for week in weeks]
    return _("Sales by month"), TruncMonth, _months(period)


def _months(period):
    months, month = [], period.first.replace(day=1)
    while month <= period.last:
        months.append(month)
        month = (month + timedelta(days=32)).replace(day=1)
    return months


def _round_up(amount):
    """Kilele cha grafu: 1, 2 au 5 yenye sifuri, mfano 37,000 inakuwa 50,000."""
    if not amount:
        return Decimal(1)
    size = Decimal(10) ** (len(str(int(amount))) - 1)
    return next(size * step for step in (1, 2, 5, 10) if size * step >= amount)


def _height(amounts, start, top):
    amount = amounts.get(start, 0)
    return max(1, round(100 * amount / top)) if amount else 0
