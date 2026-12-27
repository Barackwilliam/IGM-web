from .services import find_cart


def cart_count(request):
    """Idadi ya bidhaa kwenye cart. Ni function, ili ukurasa usiouliza usiguse database."""

    def count():
        cart = find_cart(request)
        return cart.items.count() if cart else 0

    return {"cart_count": count}
