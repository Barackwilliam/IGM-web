"""Order: kuiweka, kubadili hatua zake, na kuifuta isipolipiwa. Sheria za cart ziko cart.py."""

import secrets
from datetime import timedelta

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import F
from django.utils import timezone
from django.utils.translation import gettext as _

from catalog.models import Product, ProductVariant

from .models import Cart, CartItem, Order, OrderItem, ShopOrder, StatusChange
from .summary import summarize

Status = ShopOrder.Status

PAY_WITHIN = timedelta(minutes=15)
NUMBER_LETTERS = "23456789ABCDEFGHJKMNPQRSTVWXYZ"  # bila zinazofanana: 0/O, 1/I/L, U/V
NEXT_STATUSES = {
    Status.AWAITING_PAYMENT: {Status.CANCELLED},
}


@transaction.atomic
def place_order(customer, address, *, checkout_key, seen_total):
    """Cart inakuwa order, na stock inashikiliwa hadi muda wa kulipa uishe."""
    cart = Cart.objects.select_for_update().get(customer=customer)
    placed = Order.objects.filter(customer=customer, checkout_key=checkout_key).first()
    if placed:
        return placed

    _lock_variants(cart.items.values("variant"))
    summary = summarize(cart, address.region)
    _check(summary, customer, seen_total)

    order = Order.objects.create(
        number=_new_number(),
        customer=customer,
        total=summary.total,
        checkout_key=checkout_key,
        pay_before=timezone.now() + PAY_WITHIN,
        **address.details,
    )
    for group in summary.groups:
        _add_shop_order(order, group)
    cart.items.all().delete()
    cart.region = address.region
    cart.save()
    customer.addresses.update_or_create(**address.details)
    return order


@transaction.atomic
def cancel_unpaid(order, actor=None):
    """Sehemu ambazo hazijalipiwa zinafutwa na stock yake inarudi. Kurudia hakubadilishi kitu."""
    parts = order.shop_orders.select_for_update().filter(status=Status.AWAITING_PAYMENT)
    parts = list(parts.order_by("pk"))
    items = OrderItem.objects.filter(shop_order__in=parts, variant__isnull=False)
    _lock_variants(items.values("variant"))
    for item in items:
        ProductVariant.objects.filter(pk=item.variant_id).update(stock=F("stock") + item.quantity)
    for part in parts:
        change_status(part, Status.CANCELLED, actor)


def cancel_expired_orders():
    """Zilizopita muda wa kulipa. Kila moja ina transaction yake, ili moja isizuie nyingine."""
    late = Order.objects.filter(
        pay_before__lt=timezone.now(), shop_orders__status=Status.AWAITING_PAYMENT
    ).distinct()
    count = 0
    for order in late:
        cancel_unpaid(order)
        count += 1
    return count


def change_status(shop_order, new_status, actor=None):
    """Njia pekee ya kubadili hatua. Iite ukiwa umefunga `shop_order` (select_for_update)."""
    old_status = shop_order.status
    if new_status not in NEXT_STATUSES.get(old_status, ()):
        raise ValidationError(_("This order cannot move to that step."))
    shop_order.status = new_status
    shop_order.save(update_fields=["status"])
    _record_step(shop_order, old_status, actor)


@transaction.atomic
def order_again(order, cart):
    """Rudisha bidhaa kwenye cart. Zilizobadilika bei au stock zinaelezwa na cart yenyewe."""
    in_cart = set(cart.items.values_list("variant", flat=True))
    items = OrderItem.objects.filter(
        shop_order__order=order, variant__product__in=Product.objects.visible()
    ).exclude(variant__in=in_cart)
    CartItem.objects.bulk_create(
        CartItem(
            cart=cart,
            variant_id=item.variant_id,
            quantity=item.quantity,
            seen_price=item.unit_price,
        )
        for item in items
    )


def _check(summary, customer, seen_total):
    if not summary.can_order:
        raise ValidationError(_("Some products in your cart have changed."))
    if any(group.shop.owner_id == customer.pk for group in summary.groups):
        raise ValidationError(_("You cannot buy from your own shop."))
    if summary.total != seen_total:
        raise ValidationError(_("The total has changed. Check it, then order again."))


def _add_shop_order(order, group):
    shop_order = ShopOrder.objects.create(
        order=order, shop=group.shop, delivery_price=group.delivery
    )
    _record_step(shop_order, "", order.customer)
    for line in group.lines:
        variant, quantity = line.variant, line.item.quantity
        OrderItem.objects.create(
            shop_order=shop_order,
            variant=variant,
            product_name=variant.product.name,
            option=variant.option_name,
            unit_price=variant.price,
            quantity=quantity,
        )
        ProductVariant.objects.filter(pk=variant.pk).update(stock=F("stock") - quantity)


def _record_step(shop_order, old_status, actor):
    StatusChange.objects.create(
        shop_order=shop_order, from_status=old_status, to_status=shop_order.status, actor=actor
    )


def _lock_variants(ids):
    """Kwa mpangilio mmoja kila mara, ili order mbili zisisubiriane milele."""
    list(ProductVariant.objects.select_for_update().filter(pk__in=ids).order_by("pk"))


def _new_number():
    while True:
        number = "".join(secrets.choice(NUMBER_LETTERS) for _ in range(7))
        if not Order.objects.filter(number=number).exists():
            return number
