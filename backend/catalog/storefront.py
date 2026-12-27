"""Kurasa ambazo kila mteja anaziona bila kuingia."""

from urllib.parse import urlsplit

from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, render
from django.urls import reverse
from django.views.decorators.http import require_safe

from .forms import SearchForm
from .models import Category, Product

NEW_PRODUCTS = 8
PER_PAGE = 20


@require_safe
def home_page(request):
    context = {
        "categories": Category.objects.groups_with_products(),
        "products": Product.objects.visible().for_cards()[:NEW_PRODUCTS],
    }
    return render(request, "store/home.html", context)


@require_safe
def search_page(request):
    form = SearchForm(request.GET)
    page = Paginator(form.results(), PER_PAGE).get_page(request.GET.get("page"))
    context = {"form": form, "page": page, "shop": form.chosen_shop}
    return render(request, "store/search.html", context)


@require_safe
def product_page(request, product_id):
    products = Product.objects.visible().select_related("shop", "category__parent__parent")
    product = get_object_or_404(products, pk=product_id)
    options = list(product.variants.all())
    context = {
        "product": product,
        "options": options,
        "chosen": next((option for option in options if option.in_stock), options[0]),
        "photos": product.images.all(),
        "back_url": _back_to_search(request),
    }
    return render(request, "store/product.html", context)


def _back_to_search(request):
    """Mteja aliyetoka kwenye matokeo arudi kwenye matokeo yale yale."""
    search = reverse("store:search")
    came_from = urlsplit(request.headers.get("Referer", ""))
    if came_from.netloc == request.get_host() and came_from.path == search:
        return f"{search}?{came_from.query}"
    return search
