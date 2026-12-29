"""Order: kuiweka, kubadili hatua zake, na kuifuta isipolipiwa. Sheria za cart ziko cart.py."""

import secrets
from datetime import timedelta
from decimal import ROUND_HALF_UP, Decimal

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.db.models import F
from django.utils import timezone
from django.utils.translation import gettext as _

from accounts.codes import require_verified_phone
from audit.services import record
from catalog.models import Product, ProductVariant
from ledger import services as ledger
from refunds import requests as refunds
from tracking import services as tracking

from .attention import Decision, decisions
from .models import Cart, CartItem, Commission, Order, OrderItem, ShopOrder, StatusChange
from .summary import summarize

Status = ShopOrder.Status

PAY_WITHIN = timedelta(minutes=15)
PAYING_TAKES = timedelta(minutes=5)
NUMBER_LETTERS = "23456789ABCDEFGHJKMNPQRSTVWXYZ"  # bila zinazofanana: 0/O, 1/I/L, U/V
NEXT_STATUSES = {
    Status.AWAITING_PAYMENT: {Status.PAID, Status.CANCELLED},
    Status.PAID: {Status.ACCEPTED, Status.CANCELLED},
    Status.ACCEPTED: {Status.PACKED, Status.CANCELLED},
    Status.PACKED: {Status.ON_THE_WAY, Status.CANCELLED},
    Status.ON_THE_WAY: {Status.DELIVERED, Status.PROBLEM},
    Status.DELIVERED: {Status.COMPLETED, Status.PROBLEM},
    Status.PROBLEM: {Status.COMPLETED},
}
MONEY_MOVES = {
    Status.PAID: ledger.hold,
    Status.COMPLETED: ledger.release,
    Status.CANCELLED: ledger.owe_customer,
}


@transaction.atomic
def place_order(customer, address, *, checkout_key, seen_total):
    """Cart inakuwa order, na stock inashikiliwa hadi muda wa kulipa uishe."""
    require_verified_phone(customer)
    cart = Cart.objects.select_for_update().get(customer=customer)
    placed = Order.objects.filter(customer=customer, checkout_key=checkout_key).first()
    if placed:
        return placed

    _lock_variants(cart.items.values("variant"))
    summary = summarize(cart, address.region)
    _check(summary, customer, seen_total)

    pin = {"latitude": address.latitude, "longitude": address.longitude}
    order = Order.objects.create(
        number=_new_number(),
        customer=customer,
        total=summary.total,
        checkout_key=checkout_key,
        pay_before=timezone.now() + PAY_WITHIN,
        **address.details,
        **pin,
    )
    commission = Commission.current()
    for group in summary.groups:
        _add_shop_order(order, group, commission)
    cart.items.all().delete()
    cart.region = address.region
    cart.save()
    customer.addresses.update_or_create(**address.details, defaults=pin)
    return order


@transaction.atomic
def cancel_unpaid(order, actor=None):
    """Sehemu ambazo hazijalipiwa zinafutwa na stock yake inarudi. Kurudia hakubadilishi kitu."""
    parts = _lock_unpaid_parts(order)
    _return_stock(parts)
    for part in parts:
        change_status(part, Status.CANCELLED, actor)


def cancel_expired_orders():
    """Zilizopita muda wa kulipa. Kila moja ina transaction yake, ili moja isizuie nyingine."""
    late = Order.objects.filter(
        pay_before__lt=timezone.now(), shop_orders__status=Status.AWAITING_PAYMENT
    ).distinct()
    count = 0
    for order in late:
        count += _cancel_if_expired(order)
    return count


@transaction.atomic
def hold_for_payment(order):
    """Mteja ameanza kulipa: bidhaa zisiachiliwe wakati pesa iko njiani."""
    if not _lock_unpaid_parts(order):
        raise ValidationError(_("This order can no longer be paid."))
    order.refresh_from_db()
    order.pay_before = max(order.pay_before, timezone.now() + PAYING_TAKES)
    order.save(update_fields=["pay_before"])


@transaction.atomic
def mark_paid(order):
    """Iitwe na mfumo wa malipo tu, baada ya kuthibitisha. False = ilikuwa imeshalipwa."""
    parts = _lock_unpaid_parts(order)
    order.refresh_from_db()
    if order.paid_at:
        return False
    if not parts:
        raise ValidationError(_("This order was cancelled before it was paid."))
    order.paid_at = timezone.now()
    order.save(update_fields=["paid_at"])
    for part in parts:
        change_status(part, Status.PAID)
    return True


@transaction.atomic
def advance(shop_order, new_status, actor, **details):
    """Muuzaji anasogeza sehemu yake. Kubonyeza mara mbili hakubadilishi kitu."""
    shop_order = ShopOrder.objects.select_for_update().get(pk=shop_order.pk)
    if shop_order.status != new_status:
        change_status(shop_order, new_status, actor, **details)


@transaction.atomic
def cancel_part(shop_order, actor, reason):
    """Duka au mteja anafuta sehemu iliyolipiwa, hadi kabla ya kufungwa."""
    shop_order = ShopOrder.objects.select_for_update().get(pk=shop_order.pk)
    if shop_order.status == Status.CANCELLED:
        return
    if shop_order.status not in (Status.PAID, Status.ACCEPTED):
        raise ValidationError(_("This order cannot move to that step."))
    _cancel_paid(shop_order, actor, reason)


@transaction.atomic
def cancel_by_staff(shop_order, staff, note):
    """Duka limepitisha muda wa kukubali au kutuma: mteja asiendelee kusubiri."""
    shop_order = _lock_for_staff(shop_order, staff, Decision.CANCEL)
    _cancel_paid(shop_order, staff, ShopOrder.CancelReason.NOT_SENT, note)
    record(staff, "order.cancelled_by_staff", shop_order, {"note": note})


@transaction.atomic
def confirm_received(shop_order, customer):
    """Mteja amepokea: hapa ndipo pesa ya duka inaachiliwa."""
    shop_order = ShopOrder.objects.select_for_update().get(pk=shop_order.pk)
    if shop_order.status == Status.COMPLETED:
        return
    if refunds.is_waiting(shop_order):
        raise ValidationError(_("IGM is already deciding on your refund."))
    if shop_order.status == Status.ON_THE_WAY:  # duka halijaandika kuwa imefika
        change_status(shop_order, Status.DELIVERED, customer)
    change_status(shop_order, Status.COMPLETED, customer)


@transaction.atomic
def complete_by_staff(shop_order, staff, note):
    """Uamuzi wa IGM pale mteja asipothibitisha, au tatizo likiisha."""
    shop_order = _lock_for_staff(shop_order, staff, Decision.COMPLETE)
    change_status(shop_order, Status.COMPLETED, staff, note=note)
    record(staff, "order.completed_by_staff", shop_order, {"note": note})


@transaction.atomic
def settle_problem(shop_order, refunded, admin, note):
    """Refund ya tatizo imeidhinishwa. Commission inakatwa kwenye bidhaa zilizobaki kulipiwa."""
    shop_order = ShopOrder.objects.select_for_update().get(pk=shop_order.pk)
    if shop_order.status != Status.PROBLEM:
        raise ValidationError(_("This problem is already closed."))
    products = shop_order.products_total
    kept = max(products - refunded, 0)
    commission = (shop_order.commission * kept / products).quantize(Decimal(1), ROUND_HALF_UP)
    change_status(
        shop_order, Status.COMPLETED, admin, note=note, refunded=refunded, commission=commission
    )


def change_status(shop_order, new_status, actor=None, note="", **details):
    """Njia pekee ya kubadili hatua. Iite ukiwa umefunga `shop_order` (select_for_update).

    `details` ni taarifa zinazohifadhiwa pamoja na hatua, mfano nani anabeba mzigo.
    """
    old_status = shop_order.status
    if new_status not in NEXT_STATUSES.get(old_status, ()):
        raise ValidationError(_("This order cannot move to that step."))
    shop_order.status = new_status
    shop_order.status_since = timezone.now()
    for field, value in details.items():
        setattr(shop_order, field, value)
    shop_order.save(update_fields=["status", "status_since", *details])
    _record_step(shop_order, old_status, actor, note)
    tracking.follow(shop_order)
    if new_status in MONEY_MOVES:
        MONEY_MOVES[new_status](shop_order)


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


@transaction.atomic
def _cancel_if_expired(order):
    """Kagua muda tena ukiwa umefunga: huenda mteja ameanza kulipa sekunde hii."""
    parts = _lock_unpaid_parts(order)
    order.refresh_from_db()
    if not parts or order.pay_before > timezone.now():
        return False
    cancel_unpaid(order)
    return True


def _cancel_paid(shop_order, actor, reason, note=""):
    """Stock inarudi, isipokuwa duka likisema bidhaa imeisha: isiuzwe tena kwa mwingine."""
    change_status(shop_order, Status.CANCELLED, actor, note=note, cancel_reason=reason)
    if reason != ShopOrder.CancelReason.SOLD_OUT:
        _return_stock([shop_order])
    refunds.for_cancelled(shop_order)


def _lock_for_staff(shop_order, staff, decision):
    if not (staff.is_active and staff.is_staff):
        raise PermissionDenied
    shop_order = ShopOrder.objects.select_for_update().get(pk=shop_order.pk)
    if decision not in decisions(shop_order):
        raise ValidationError(_("This order is not waiting for a decision."))
    return shop_order


def _check(summary, customer, seen_total):
    if not summary.can_order:
        raise ValidationError(_("Some products in your cart have changed."))
    if any(group.shop.owner_id == customer.pk for group in summary.groups):
        raise ValidationError(_("You cannot buy from your own shop."))
    if summary.total != seen_total:
        raise ValidationError(_("The total has changed. Check it, then order again."))


def _add_shop_order(order, group, commission):
    shop_order = ShopOrder.objects.create(
        order=order,
        shop=group.shop,
        delivery_price=group.delivery,
        commission=commission.on(sum(line.total for line in group.lines)),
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


def _record_step(shop_order, old_status, actor, note=""):
    StatusChange.objects.create(
        shop_order=shop_order,
        from_status=old_status,
        to_status=shop_order.status,
        actor=actor,
        note=note,
    )


def _lock_unpaid_parts(order):
    parts = order.shop_orders.select_for_update().filter(status=Status.AWAITING_PAYMENT)
    return list(parts.order_by("pk"))


def _return_stock(shop_orders):
    items = OrderItem.objects.filter(shop_order__in=shop_orders, variant__isnull=False)
    _lock_variants(items.values("variant"))
    for item in items:
        ProductVariant.objects.filter(pk=item.variant_id).update(stock=F("stock") + item.quantity)


def _lock_variants(ids):
    """Kwa mpangilio mmoja kila mara, ili order mbili zisisubiriane milele."""
    list(ProductVariant.objects.select_for_update().filter(pk__in=ids).order_by("pk"))


def _new_number():
    while True:
        number = "".join(secrets.choice(NUMBER_LETTERS) for _ in range(7))
        if not Order.objects.filter(number=number).exists():
            return number
