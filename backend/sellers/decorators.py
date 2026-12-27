from functools import wraps

from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect
from django.views.decorators.http import require_http_methods

from .models import Shop

form_page = require_http_methods(["GET", "HEAD", "POST"])


def shop_required(view):
    """Ipe view duka la aliyeingia. Hakuna njia ya kutaja duka la mtu mwingine."""

    @wraps(view)
    @login_required
    def wrapper(request, *args, **kwargs):
        shop = Shop.objects.filter(owner=request.user).first()
        return view(request, shop, *args, **kwargs) if shop else redirect("sellers:open_shop")

    return wrapper
