"""Cart ya mteja. Kuweka kwenye cart hakushikilii stock."""

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils.translation import gettext as _

from .models import Cart, CartItem

MAX_PRODUCTS = 50
SESSION_KEY = "cart"


def find_cart(request):
    if request.user.is_authenticated:
        return Cart.objects.filter(customer=request.user).first()
    return _guest_cart(request)


def open_cart(request):
    """Cart iliyopo, au mpya kama hana."""
    cart = find_cart(request)
    if cart:
        return cart
    if request.user.is_authenticated:
        return Cart.objects.get_or_create(customer=request.user)[0]
    cart = Cart.objects.create()
    request.session[SESSION_KEY] = cart.pk
    return cart


@transaction.atomic
def add_to_cart(cart, variant):
    """Mara ya kwanza ni kiwango cha chini cha bidhaa; tena inaongeza kiasi kile kile."""
    _lock(cart)
    smallest = variant.product.min_order_quantity
    item = cart.items.filter(variant=variant).first()
    if item:
        return _save(item, variant, item.quantity + smallest)
    if cart.items.count() >= MAX_PRODUCTS:
        raise ValidationError(_("A cart holds up to %(count)d products.") % {"count": MAX_PRODUCTS})
    return _save(CartItem(cart=cart, variant=variant), variant, smallest)


@transaction.atomic
def set_quantity(item, quantity):
    _lock(item.cart)
    return _save(item, item.variant, quantity)


@transaction.atomic
def merge_guest_cart(request, customer):
    """Aliyejaza cart kabla ya kuingia asiipoteze. Bidhaa iliyopo kote inabaki yenye idadi kubwa."""
    guest = _guest_cart(request)
    if not guest:
        return
    del request.session[SESSION_KEY]
    cart = Cart.objects.get_or_create(customer=customer)[0]
    _lock(cart)
    saved = {item.variant_id: item for item in cart.items.all()}
    for item in guest.items.all():
        if item.variant_id not in saved:
            item.cart = cart
            item.save(update_fields=["cart"])
        elif item.quantity > saved[item.variant_id].quantity:
            saved[item.variant_id].quantity = item.quantity
            saved[item.variant_id].save(update_fields=["quantity"])
    if guest.region:
        cart.region = guest.region
        cart.save()
    guest.delete()


def quantity_problem(variant, quantity):
    """Sababu ya idadi hii kutowezekana, au "" kama iko sawa."""
    smallest = variant.product.min_order_quantity
    if variant.stock < smallest:
        return _("Out of stock")
    if quantity > variant.stock:
        return _("Only %(count)d left") % {"count": variant.stock}
    if quantity < smallest:
        return _("Sold from %(count)d pieces") % {"count": smallest}
    return ""


def _guest_cart(request):
    number = request.session.get(SESSION_KEY)
    return Cart.objects.filter(pk=number, customer=None).first() if number else None


def _lock(cart):
    """Maombi mawili ya cart moja yafuatane. `save` inasogeza mbele muda wa mabadiliko."""
    Cart.objects.select_for_update().get(pk=cart.pk).save(update_fields=["updated_at"])


def _save(item, variant, quantity):
    problem = quantity_problem(variant, quantity)
    if problem:
        raise ValidationError(problem)
    item.quantity = quantity
    item.seen_price = variant.price
    item.save()
    return item
