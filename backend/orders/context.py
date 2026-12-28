from functools import cache

from .cart import find_cart
from .models import ShopOrder


def cart_count(request):
    """Idadi ya bidhaa kwenye cart. Ni function, ili ukurasa usiouliza usiguse database."""

    @cache  # menyu ya juu na ya chini zote zinaiuliza
    def count():
        cart = find_cart(request)
        return cart.items.count() if cart else 0

    return {"cart_count": count}


def new_shop_orders(request):
    """Orders zilizolipiwa ambazo muuzaji hajazikubali. Function, kwa sababu ileile."""

    @cache
    def count():
        return ShopOrder.objects.filter(
            shop__owner=request.user, status=ShopOrder.Status.PAID
        ).count()

    return {"new_shop_orders": count}
