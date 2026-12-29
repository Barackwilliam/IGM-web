"""Kurasa ambazo kila mteja anaziona bila kuingia."""

from urllib.parse import urlsplit

from django.conf import settings
from django.core.paginator import Paginator
from django.db.models import Count, OuterRef, Q, Subquery
from django.shortcuts import get_object_or_404, render
from django.urls import reverse
from django.views.decorators.http import require_safe

from sellers.models import Shop
from sellers.regions import Region

from .forms import SearchForm
from .models import Category, Product, ProductImage
from .search import corrected, suggestions
from .templatetags.photos import photo_url

NEW_PRODUCTS = 8
MOVING_PRODUCTS = 10
HOME_CATEGORIES = 8
HOME_SHOPS = 3
SIMILAR_PRODUCTS = 4
PER_PAGE = 20
MAX_SHOPS = 60


@require_safe
def home_page(request):
    in_category = (
        Q(product__category=OuterRef("pk"))
        | Q(product__category__parent=OuterRef("pk"))
        | Q(product__category__parent__parent=OuterRef("pk"))
    )
    categories = Category.objects.groups_with_products().annotate(cover=_newest_photo(in_category))
    newest = list(Product.objects.visible().for_cards()[: NEW_PRODUCTS + MOVING_PRODUCTS])
    context = {
        "categories": categories[:HOME_CATEGORIES],
        "products": newest[:NEW_PRODUCTS],
        "moving": newest[NEW_PRODUCTS:],
        "shops": _shops()[:HOME_SHOPS],
        "has_wholesale": Product.objects.visible().filter(shop__type=Shop.Type.WHOLESALE).exists(),
    }
    return render(request, "store/home.html", context)


@require_safe
def search_page(request):
    form = SearchForm(request.GET)
    results, instead = form.results(), ""
    typed = form.cleaned_data.get("q", "")
    if typed and not results.exists():
        instead = corrected(typed)
        results = form.results(instead)
    context = {
        "form": form,
        "page": Paginator(results, PER_PAGE).get_page(request.GET.get("page")),
        "shop": form.chosen_shop,
        "typed": typed,
        "instead": instead,
    }
    return render(request, "store/search.html", context)


@require_safe
def suggest_page(request):
    """Kipande kinachoonekana chini ya boksi la kutafuta wakati mteja anaandika."""
    text = " ".join(request.GET.get("q", "").split())[:100]
    found = suggestions(text) if len(text) > 1 else {}
    return render(request, "store/_suggestions.html", {"text": text, **found})


@require_safe
def product_page(request, product_id):
    products = Product.objects.visible().select_related("shop", "category__parent__parent")
    product = get_object_or_404(products, pk=product_id)
    options = list(product.variants.all())
    group = product.category.parent or product.category
    visible = Product.objects.visible().exclude(pk=product.pk)
    similar = visible.in_category(group) | visible.filter(shop=product.shop)
    context = {
        "product": product,
        "options": options,
        "chosen": next((option for option in options if option.in_stock), options[0]),
        "photos": product.images.all(),
        "group": group.parent or group,
        "similar": similar.for_cards()[:SIMILAR_PRODUCTS],
        "back_url": _back_to_search(request),
    }
    return render(request, "store/product.html", context)


@require_safe
def shops_page(request):
    region = request.GET.get("region", "")
    shops = _shops()
    if region in Region.values:
        shops = shops.filter(region=region)
    shops = list(shops[:MAX_SHOPS])
    context = {
        "shops": shops,
        "places": [_place(shop) for shop in shops if shop.public_location],
        "region": region,
        "regions": Region.choices,
        "map_tiles": settings.MAP_TILES,
        "map_attribution": settings.MAP_ATTRIBUTION,
    }
    return render(request, "store/shops.html", context)


def _shops():
    """Maduka yenye bidhaa ambazo wateja wanaziona, yenye bidhaa nyingi kwanza."""
    return (
        Shop.objects.filter(products__in=Product.objects.visible())
        .annotate(
            product_count=Count("products"),
            cover=_newest_photo(Q(product__shop=OuterRef("pk"))),
        )
        .order_by("-product_count", "name")
    )


def _place(shop):
    latitude, longitude = shop.public_location
    return {
        "id": shop.pk,
        "name": shop.name,
        "latitude": float(latitude),
        "longitude": float(longitude),
        "exact": shop.show_exact_location,
        "about": f"{shop.get_type_display()}, {shop.get_region_display()}",
        "photo": photo_url(shop.cover) if shop.cover else "",
        "url": f"{reverse('store:search')}?shop={shop.pk}",
    }


def _newest_photo(match):
    photos = ProductImage.objects.filter(match, product__in=Product.objects.visible())
    return Subquery(photos.order_by("-product_id", "position", "pk").values("thumbnail")[:1])


def _back_to_search(request):
    """Mteja aliyetoka kwenye matokeo arudi kwenye matokeo yale yale."""
    search = reverse("store:search")
    came_from = urlsplit(request.headers.get("Referer", ""))
    if came_from.netloc == request.get_host() and came_from.path == search:
        return f"{search}?{came_from.query}"
    return search
