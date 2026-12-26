"""Muuzaji anaweka na kusimamia bidhaa. Uamuzi wa IGM uko approval/services.py."""

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone
from django.utils.translation import gettext as _

from approval.services import submit

from .models import Product, ProductVariant


@transaction.atomic
def create_product(shop, *, category, name, description, variants, min_order_quantity=1):
    """`variants` ni list ya dict: size, color, price, stock."""
    if not variants:
        raise ValidationError(_("Add a price and stock."))

    product = Product(
        shop=shop,
        category=category,
        name=name.strip(),
        description=description.strip(),
        min_order_quantity=min_order_quantity,
    )
    _save(product)
    for variant in variants:
        add_variant(product, **variant)
    return product


@transaction.atomic
def edit_product(product, *, category, name, description):
    """Bidhaa iliyokubaliwa inarudi kwenye ukaguzi, ili isigeuzwe kuwa kitu kingine."""
    product = Product.objects.select_for_update().get(pk=product.pk)
    new = {"category": category, "name": name.strip(), "description": description.strip()}
    if all(getattr(product, field) == value for field, value in new.items()):
        return product

    for field, value in new.items():
        setattr(product, field, value)
    if product.status in (Product.Status.APPROVED, Product.Status.PENDING):
        product.status = Product.Status.PENDING
        product.submitted_at = timezone.now()
    _save(product)
    return product


def submit_product(product):
    if product.shop.status != product.shop.Status.APPROVED:
        raise ValidationError(_("Your shop must be approved first."))
    return submit(product, actor=product.shop.owner)


def set_min_order_quantity(product, quantity):
    product.min_order_quantity = quantity
    product.full_clean()
    product.save(update_fields=["min_order_quantity"])


def add_variant(product, *, price, stock, size="", color=""):
    variant = ProductVariant(
        product=product, size=size.strip(), color=color.strip(), price=price, stock=stock
    )
    _save(variant)
    return variant


def set_price_and_stock(variant, *, price, stock):
    variant.price = price
    variant.stock = stock
    variant.full_clean()
    variant.save(update_fields=["price", "stock"])


@transaction.atomic
def remove_variant(variant):
    product = Product.objects.select_for_update().get(pk=variant.product_id)
    if product.variants.count() == 1:
        raise ValidationError(_("A product needs at least one option."))
    variant.delete()


def _save(item):
    item.full_clean()
    item.save()
