"""Muuzaji anaweka na kusimamia bidhaa. Uamuzi wa IGM uko approval/services.py."""

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone
from django.utils.translation import gettext as _

from approval.services import submit

from .images import prepare_image
from .models import Product, ProductImage, ProductVariant

MAX_IMAGES = 6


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
def add_product(shop, *, photos, **details):
    """Bidhaa nzima kwa hatua moja. Ikiwa duka limekubaliwa, inaenda kukaguliwa moja kwa moja."""
    if not photos:
        raise ValidationError(_("Add at least one photo."))
    if len(photos) > MAX_IMAGES:
        raise ValidationError(_("A product can have up to 6 photos."))
    # Zote zikaguliwe kwanza: file lililokwisha hifadhiwa halifutwi na rollback.
    prepared = [prepare_image(photo) for photo in photos]

    product = create_product(shop, **details)
    for position, files in enumerate(prepared, start=1):
        _store_image(product, files, position)
    if shop.status == shop.Status.APPROVED:
        product = submit_product(product)
    return product


@transaction.atomic
def edit_product(product, *, category, name, description):
    """Bidhaa iliyokubaliwa inarudi kwenye ukaguzi, ili isigeuzwe kuwa kitu kingine."""
    product = _lock(product.pk)
    new = {"category": category, "name": name.strip(), "description": description.strip()}
    if all(getattr(product, field) == value for field, value in new.items()):
        return product

    for field, value in new.items():
        setattr(product, field, value)
    _save(product)
    _review_again(product)
    return product


def submit_product(product):
    if product.shop.status != product.shop.Status.APPROVED:
        raise ValidationError(_("Your shop must be approved first."))
    if not product.images.exists():
        raise ValidationError(_("Add at least one photo."))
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


@transaction.atomic
def set_price_and_stock(variant, *, price, stock, seen_stock=None):
    """`seen_stock` ni stock aliyoiona muuzaji; walionunua tangu hapo wasifutwe na hesabu yake."""
    variant = ProductVariant.objects.select_for_update().get(pk=variant.pk)
    if seen_stock is not None:
        stock = max(0, variant.stock + stock - seen_stock)
    variant.price = price
    variant.stock = stock
    variant.full_clean()
    variant.save(update_fields=["price", "stock"])


@transaction.atomic
def remove_variant(variant):
    product = _lock(variant.product_id)
    if product.variants.count() == 1:
        raise ValidationError(_("A product needs at least one option."))
    variant.delete()


@transaction.atomic
def add_image(product, upload):
    product = _lock(product.pk)
    last = product.images.last()
    if product.images.count() >= MAX_IMAGES:
        raise ValidationError(_("A product can have up to 6 photos."))

    image = _store_image(product, prepare_image(upload), last.position + 1 if last else 1)
    _review_again(product)
    return image


@transaction.atomic
def remove_image(image):
    product = _lock(image.product_id)
    if _is_submitted(product) and product.images.count() == 1:
        raise ValidationError(_("Add another photo before removing this one."))
    image.delete()
    transaction.on_commit(lambda: _delete_files(image))
    _review_again(product)


@transaction.atomic
def order_images(product, image_ids):
    """Panga picha upya. Hakuna picha mpya, kwa hiyo hakuna ukaguzi mpya."""
    product = _lock(product.pk)
    images = {image.pk: image for image in product.images.all()}
    if sorted(image_ids) != sorted(images):
        raise ValidationError(_("The photos have changed. Reload the page."))
    for position, image_id in enumerate(image_ids, start=1):
        images[image_id].position = position
    ProductImage.objects.bulk_update(images.values(), ["position"])


def _store_image(product, files, position):
    image, medium, thumbnail = files
    return ProductImage.objects.create(
        product=product, image=image, medium=medium, thumbnail=thumbnail, position=position
    )


def _lock(product_id):
    return Product.objects.select_for_update().get(pk=product_id)


def _is_submitted(product):
    return product.status in (Product.Status.PENDING, Product.Status.APPROVED)


def _review_again(product):
    if _is_submitted(product):
        product.status = Product.Status.PENDING
        product.submitted_at = timezone.now()
        product.save(update_fields=["status", "submitted_at"])


def _delete_files(image):
    image.image.delete(save=False)
    image.medium.delete(save=False)
    image.thumbnail.delete(save=False)


def _save(item):
    item.full_clean()
    item.save()
