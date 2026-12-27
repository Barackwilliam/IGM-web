"""Hesabu za cart: bidhaa kwa kila duka, delivery, jumla, na vinavyohitaji kurekebishwa."""

from dataclasses import dataclass, field
from decimal import Decimal

from django.utils.translation import gettext as _

from catalog.models import Product
from delivery.models import DeliveryRate
from sellers.models import Shop

from .cart import quantity_problem
from .models import CartItem


@dataclass
class Line:
    item: CartItem
    problem: str
    sold: bool  # inaweza kununuliwa kwa idadi fulani; isipowezekana haihesabiwi

    @property
    def variant(self):
        return self.item.variant

    @property
    def total(self):
        return self.variant.price * self.item.quantity if self.sold else Decimal(0)

    @property
    def old_price(self):
        changed = self.sold and self.item.seen_price != self.variant.price
        return self.item.seen_price if changed else None


@dataclass
class ShopGroup:
    shop: Shop
    delivery: Decimal | None = None
    lines: list[Line] = field(default_factory=list)


@dataclass
class Summary:
    groups: list[ShopGroup]
    rate: DeliveryRate | None

    @property
    def lines(self):
        return [line for group in self.groups for line in group.lines]

    @property
    def products(self):
        return sum((line.total for line in self.lines), Decimal(0))

    @property
    def delivery(self):
        return sum((group.delivery or 0 for group in self.groups), Decimal(0))

    @property
    def total(self):
        return self.products + self.delivery

    @property
    def can_order(self):
        return bool(self.lines and self.rate and not self.has_problems)

    @property
    def has_problems(self):
        return any(line.problem for line in self.lines)


def summarize(cart, region=None):
    """`region` ni mkoa anaoutazama mteja kabla haujahifadhiwa kwenye cart."""
    if not cart:
        return Summary([], None)
    rate = DeliveryRate.objects.filter(region=region or cart.region).first()
    items = list(
        cart.items.select_related("variant__product__shop").prefetch_related(
            "variant__product__images"
        )
    )
    products = {item.variant.product_id for item in items}
    visible = set(Product.objects.visible().filter(pk__in=products).values_list("pk", flat=True))

    groups = {}
    for item in items:
        shop = item.variant.product.shop
        group = groups.setdefault(shop.pk, ShopGroup(shop))
        group.lines.append(_line(item, item.variant.product_id in visible))
    for group in groups.values():
        if rate and any(line.sold for line in group.lines):
            group.delivery = rate.price_from(group.shop)
    return Summary(list(groups.values()), rate)


def _line(item, visible):
    if not visible:
        return Line(item, _("No longer sold"), sold=False)
    problem = quantity_problem(item.variant, item.quantity)
    return Line(item, problem, sold=item.variant.in_stock)
