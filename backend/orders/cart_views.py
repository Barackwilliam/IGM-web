from django.contrib import messages
from django.core.exceptions import ValidationError
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST, require_safe

from catalog.models import Product, ProductVariant
from config.htmx import is_htmx
from delivery.models import DeliveryRate

from .cart import add_to_cart, find_cart, open_cart, set_quantity
from .forms import QuantityForm
from .models import CartItem
from .summary import summarize

SUGGESTIONS = 4


@never_cache  # kitufe cha nyuma kisionyeshe cart ya zamani
@require_safe
def cart_page(request):
    return render(request, "orders/cart.html", _cart_context(find_cart(request)))


@require_POST
def add_page(request):
    chosen = request.POST.get("option", "")
    variants = (
        ProductVariant.objects.filter(product__in=Product.objects.visible())
        .select_related("product")
        .prefetch_related("product__images")
    )
    variant = get_object_or_404(
        variants.select_related("product").prefetch_related("product__images"),
        pk=chosen if chosen.isdecimal() else None,
    )
    error = ""
    try:
        add_to_cart(open_cart(request), variant)
    except ValidationError as problem:
        error = problem.message
    if is_htmx(request):
        response = render(request, "orders/_toast.html", {"variant": variant, "error": error})
        # Kurasa ambazo browser ilizipakua mapema zina idadi ya zamani ya cart.
        response["Clear-Site-Data"] = '"prefetchCache"'
        return response
    if error:
        messages.error(request, error)
    return redirect("orders:cart")


@require_POST
def quantity_page(request, item_id):
    item = _own_item(request, item_id)
    # Kitufe cha + au - kinatuma `step`; boksi la namba linatuma `quantity`.
    form = QuantityForm({"quantity": request.POST.get("step") or request.POST.get("quantity")})
    error = ""
    if form.is_valid():
        try:
            set_quantity(item, form.cleaned_data["quantity"])
        except ValidationError as problem:
            error = problem.message
    else:
        error = form.errors["quantity"][0]
    return _show_cart(request, item.cart, error, changed=item)


@require_POST
def remove_page(request, item_id):
    item = _own_item(request, item_id)
    item.delete()
    return _show_cart(request, item.cart)


@require_POST
def region_page(request):
    region = request.POST.get("region", "")
    if not DeliveryRate.objects.filter(region=region).exists():
        raise Http404
    cart = open_cart(request)
    cart.region = region
    cart.save()
    return _show_cart(request, cart)


def _own_item(request, item_id):
    items = CartItem.objects.select_related("cart", "variant__product")
    return get_object_or_404(items, pk=item_id, cart=find_cart(request))


def _show_cart(request, cart, error="", changed=None):
    if is_htmx(request):
        context = {**_cart_context(cart), "error": error, "changed": changed}
        return render(request, "orders/_cart.html", context)
    if error:
        messages.error(request, error)
    return redirect("orders:cart")


def _cart_context(cart):
    summary = summarize(cart)
    context = {"cart": cart, "summary": summary, "rates": DeliveryRate.objects.all()}
    if not summary.groups:
        context["suggestions"] = Product.objects.visible().for_cards()[:SUGGESTIONS]
    return context
