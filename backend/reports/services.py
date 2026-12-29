"""Hesabu za ripoti za IGM.

Mauzo ni bei ya bidhaa za orders zilizolipiwa ndani ya kipindi, bila delivery wala zilizofutwa.
Pesa zote zinasomwa kwenye daftari (`ledger`), ili ripoti na daftari zisipishane.
"""

from datetime import timedelta

from django.db.models import Count, F, OuterRef, Q, Subquery, Sum
from django.db.models.functions import Coalesce
from django.utils import timezone

from ledger.models import Entry
from orders.models import Deadlines, OrderItem, ShopOrder, StatusChange
from sellers.regions import Region

Reason = Entry.Reason
Status = ShopOrder.Status
TOP = 10
SERVICE_ROWS = 20
FAULTS = ["late_to_accept", "late_to_send", "cancelled", "problems"]


def totals(period):
    products = sold(period).aggregate(
        sales=Sum("amount"), orders=Count("shop_order__order", distinct=True)
    )
    # Commission na refund zinahesabiwa siku pesa ilipohama, sio siku ya kuagiza.
    moved = Entry.objects.filter(created_at__gte=period.start, created_at__lt=period.end)
    moved = moved.aggregate(
        commission=Sum("amount", filter=Q(reason=Reason.COMMISSION)),
        returned=Sum("amount", filter=Q(reason=Reason.REFUNDED)),
    )
    return {name: amount or 0 for name, amount in {**products, **moved}.items()}


def compared(period):
    """Kila jumla na mabadiliko yake kwa asilimia. None = kipindi kilichopita hakikuwa na kitu."""
    now, before = totals(period), totals(period.before())
    return {
        name: {"amount": amount, "change": _change(amount, before[name])}
        for name, amount in now.items()
    }


def best_shops(period):
    shops = sold(period).values(name=F("shop_order__shop__name"))
    shops = shops.annotate(amount=Sum("amount"), orders=Count("shop_order"))
    return _with_bars(shops.order_by("-amount", "name")[:TOP])


def best_products(period):
    items = OrderItem.objects.filter(
        shop_order__order__paid_at__gte=period.start, shop_order__order__paid_at__lt=period.end
    ).exclude(shop_order__status=Status.CANCELLED)
    products = items.values(name=F("product_name"), shop=F("shop_order__shop__name"))
    products = products.annotate(
        amount=Sum(F("quantity") * F("unit_price")), quantity=Sum("quantity")
    )
    return _with_bars(products.order_by("-amount", "name")[:TOP])


def regions(period):
    """Mauzo kwa mkoa wa mteja, sio wa duka."""
    rows = sold(period).values(region=F("shop_order__order__region"))
    rows = rows.annotate(amount=Sum("amount"), orders=Count("shop_order__order", distinct=True))
    rows = _with_bars(rows.order_by("-amount", "region"))
    for row in rows:
        row["name"] = Region(row["region"]).label
    return rows


def shop_service(period):
    """Maduka yenye kasoro nyingi kwanza: yaliyochelewa, yaliyofuta, na yenye matatizo."""
    limits, now = Deadlines.current(), timezone.now()
    parts = ShopOrder.objects.filter(
        order__paid_at__gte=period.start, order__paid_at__lt=period.end
    ).annotate(
        # Ambayo haijafika hatua hiyo imesubiri hadi ilipofutwa, au hadi sasa.
        accepted_at=Coalesce(_reached(Status.ACCEPTED), _reached(Status.CANCELLED), now),
        sent_at=Coalesce(_reached(Status.ON_THE_WAY), _reached(Status.CANCELLED), now),
    )
    accept_by = F("order__paid_at") + timedelta(hours=limits.accept_hours)
    send_by = F("order__paid_at") + timedelta(days=limits.send_days)
    by_shop = ~Q(cancel_reason=ShopOrder.CancelReason.CUSTOMER)
    shops = parts.values(name=F("shop__name")).annotate(
        orders=Count("pk"),
        late_to_accept=Count("pk", filter=Q(accepted_at__gt=accept_by)),
        late_to_send=Count("pk", filter=Q(sent_at__gt=send_by)),
        cancelled=Count("pk", filter=Q(status=Status.CANCELLED) & by_shop),
        problems=Count("pk", filter=~Q(problem="")),
    )
    # Jumla inapigwa hapa: ndani ya database ingerudia kutafuta historia ya kila order.
    shops = [
        {**shop, "faults": sum(shop[fault] for fault in FAULTS)} for shop in shops.order_by("name")
    ]
    return sorted(shops, key=lambda shop: -shop["faults"])[:SERVICE_ROWS]


def sold(period):
    paid = Entry.objects.filter(
        reason=Reason.PRODUCTS,
        shop_order__order__paid_at__gte=period.start,
        shop_order__order__paid_at__lt=period.end,
    )
    return paid.exclude(shop_order__status=Status.CANCELLED)


def _reached(status):
    steps = StatusChange.objects.filter(shop_order=OuterRef("pk"), to_status=status)
    return Subquery(steps.order_by("id").values("created_at")[:1])


def _change(now, before):
    return round(100 * (now - before) / before) if before else None


def _with_bars(rows):
    """`share` ni urefu wa mstari: asilimia ya aliye juu zaidi."""
    rows = list(rows)
    for row in rows:
        row["share"] = round(100 * row["amount"] / rows[0]["amount"])
    return rows
