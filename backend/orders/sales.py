"""Takwimu za mauzo ya duka moja: zilizolipiwa, bila zilizofutwa."""

from datetime import timedelta

from django.db.models import F, Max, Sum
from django.db.models.functions import TruncDate
from django.utils import timezone

from catalog.models import Product

from .models import OrderItem, ShopOrder

BEST_SELLERS = 5


def sales_since(shop, since):
    """Thamani ya bidhaa zilizouzwa, bila delivery wala pesa waliyorudishiwa wateja."""
    sold = _sold(shop, since).aggregate(total=Sum(_AMOUNT))["total"] or 0
    refunded = shop.orders.filter(order__paid_at__gte=since, refunded__gt=0)
    refunded = refunded.prefetch_related("items")
    return sold - sum(min(part.refunded, part.products_total) for part in refunded)


def best_sellers(shop, since):
    products = _sold(shop, since).values("product_name")
    products = products.annotate(
        sold=Sum("quantity"), amount=Sum(_AMOUNT), product_id=Max("variant__product")
    )
    products = list(products.order_by("-amount", "product_name")[:BEST_SELLERS])
    known = Product.objects.prefetch_related("images").in_bulk(
        [product["product_id"] for product in products if product["product_id"]]
    )
    for product in products:
        product["product"] = known.get(product["product_id"])
    return products


def daily_sales(shop, days):
    """Mauzo ya kila siku kwa ajili ya grafu; `height` ni asilimia ya siku iliyouza zaidi."""
    today = timezone.localdate()
    dates = [today - timedelta(days=days - 1 - number) for number in range(days)]
    sold = _sold(shop, timezone.now() - timedelta(days=days))
    sold = sold.annotate(day=TruncDate("shop_order__order__paid_at")).values("day")
    amounts = {row["day"]: row["amount"] for row in sold.annotate(amount=Sum(_AMOUNT))}
    best = max(amounts.values(), default=0) or 1
    chart = []
    for day in dates:
        amount = amounts.get(day, 0)
        chart.append({"day": day, "amount": amount, "height": round(100 * amount / best)})
    return chart


_AMOUNT = F("quantity") * F("unit_price")


def _sold(shop, since):
    items = OrderItem.objects.filter(shop_order__shop=shop, shop_order__order__paid_at__gte=since)
    return items.exclude(shop_order__status=ShopOrder.Status.CANCELLED)
