"""Takwimu za mauzo ya duka moja: zilizolipiwa, bila zilizofutwa."""

from django.db.models import F, Sum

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
    products = products.annotate(sold=Sum("quantity"), amount=Sum(_AMOUNT))
    return products.order_by("-amount", "product_name")[:BEST_SELLERS]


_AMOUNT = F("quantity") * F("unit_price")


def _sold(shop, since):
    items = OrderItem.objects.filter(shop_order__shop=shop, shop_order__order__paid_at__gte=since)
    return items.exclude(shop_order__status=ShopOrder.Status.CANCELLED)
