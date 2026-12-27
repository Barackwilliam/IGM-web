"""Kurasa za muuzaji za kusimamia bidhaa zake."""

from collections import Counter

from django.conf import settings
from django.contrib import messages
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Max, Min, Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.translation import gettext as _
from django.views.decorators.http import require_POST, require_safe

from config.forms import add_service_errors
from config.htmx import go_to, is_htmx
from sellers.decorators import form_page, shop_required

from . import services
from .forms import (
    DetailsForm,
    ExistingOptionForm,
    MinOrderForm,
    OptionForm,
    OptionFormSet,
    ProductForm,
)
from .models import Product

PER_PAGE = 20


@require_safe
@shop_required
def list_page(request, shop):
    query = request.GET.get("q", "").strip()
    status = request.GET.get("status", "")
    products = shop.products.filter(name__icontains=query)
    if status in Product.Status.values:
        products = products.filter(status=status)
    products = (
        products.annotate(
            lowest_price=Min("variants__price"),
            highest_price=Max("variants__price"),
            stock=Sum("variants__stock"),
        )
        .prefetch_related("images")
        .order_by("-id")
    )
    page = Paginator(products, PER_PAGE).get_page(request.GET.get("page"))
    context = {
        "page": page,
        "query": query,
        "status": status,
        "filters": _status_filters(shop),
    }
    return render(request, "catalog/list.html", context)


@form_page
@shop_required
def add_page(request, shop):
    form = ProductForm(request.POST or None, shop=shop)
    options = OptionFormSet(request.POST or None, prefix="options")
    if form.is_valid() and options.is_valid():
        details = form.cleaned_data
        del details["checked"]
        try:
            product = services.add_product(
                shop,
                photos=request.FILES.getlist("photos"),
                variants=[option.cleaned_data for option in options if option.has_changed()],
                **details,
            )
        except ValidationError as error:
            add_service_errors(form, error)
        else:
            messages.success(request, _saved_message(product))
            return go_to(request, "catalog:list")

    # HTMX inabadilisha fields tu, ili picha alizochagua muuzaji zisipotee.
    template = "catalog/_product_fields.html" if is_htmx(request) else "catalog/add.html"
    context = {
        "form": form,
        "options": options,
        "shop": shop,
        "ai_available": bool(settings.GEMINI_API_KEY),
        "max_photos": services.MAX_IMAGES,
    }
    return render(request, template, context)


@form_page
@shop_required
def product_page(request, shop, product_id):
    """Bei, stock na picha. Maelezo yana ukurasa wake, kwa sababu yanarudisha ukaguzi."""
    product = get_object_or_404(shop.products, pk=product_id)
    variants = list(product.variants.all())
    data = request.POST or None
    price_forms = [
        ExistingOptionForm(
            data,
            prefix=f"option-{variant.pk}",
            initial={
                "price": variant.price,
                "stock": variant.stock,
                "seen_stock": variant.stock,
            },
        )
        for variant in variants
    ]
    min_order = MinOrderForm(
        data, shop=shop, initial={"min_order_quantity": product.min_order_quantity}
    )

    if data and all([form.is_valid() for form in [*price_forms, min_order]]):
        with transaction.atomic():
            for variant, form in zip(variants, price_forms, strict=True):
                services.set_price_and_stock(variant, **form.cleaned_data)
            if min_order.cleaned_data:
                services.set_min_order_quantity(
                    product, min_order.cleaned_data["min_order_quantity"]
                )
        messages.success(request, _("Saved."))
        return redirect("catalog:product", product.pk)

    context = {
        "product": product,
        "shop": shop,
        "options": list(zip(variants, price_forms, strict=True)),
        "min_order": min_order,
        "new_option": OptionForm(prefix="new"),
        "can_add_photos": product.images.count() < services.MAX_IMAGES,
    }
    return render(request, "catalog/product.html", context)


@form_page
@shop_required
def edit_page(request, shop, product_id):
    product = get_object_or_404(shop.products, pk=product_id)
    initial = {field: getattr(product, field) for field in DetailsForm.base_fields}
    form = DetailsForm(request.POST or None, initial=initial)
    if form.is_valid():
        try:
            services.edit_product(product, **form.cleaned_data)
        except ValidationError as error:
            add_service_errors(form, error)
        else:
            messages.success(request, _("Saved."))
            return redirect("catalog:product", product.pk)
    return render(request, "catalog/edit.html", {"form": form, "product": product})


def product_action(action):
    """Kitufe kimoja kwenye ukurasa wa bidhaa: fanya, kisha rudi ukionyesha matokeo."""

    @require_POST
    @shop_required
    def view(request, shop, product_id, **ids):
        product = get_object_or_404(shop.products, pk=product_id)
        try:
            message = action(request, product, **ids)
        except ValidationError as error:
            messages.error(request, error.messages[0])
        else:
            messages.success(request, message)
        return redirect("catalog:product", product.pk)

    return view


@product_action
def submit(request, product):
    services.submit_product(product)
    return _("Sent to IGM for checking.")


@product_action
def add_option(request, product):
    form = OptionForm(request.POST, prefix="new")
    if not form.is_valid():
        raise ValidationError(_("Enter a price and how many you have."))
    services.add_variant(product, **form.cleaned_data)
    return _("Saved.")


@product_action
def remove_option(request, product, option_id):
    services.remove_variant(get_object_or_404(product.variants, pk=option_id))
    return _("Removed.")


@product_action
def add_photos(request, product):
    for photo in request.FILES.getlist("photos"):
        services.add_image(product, photo)
    return _("Saved.")


@product_action
def remove_photo(request, product, photo_id):
    services.remove_image(get_object_or_404(product.images, pk=photo_id))
    return _("Removed.")


@product_action
def set_main_photo(request, product, photo_id):
    others = product.images.exclude(pk=photo_id).values_list("pk", flat=True)
    services.order_images(product, [photo_id, *others])
    return _("Saved.")


def _status_filters(shop):
    """Vichujio vyenye bidhaa tu. Duka lisilo na bidhaa halina kichujio."""
    counts = Counter(shop.products.values_list("status", flat=True))
    if not counts:
        return []
    labels = {
        Product.Status.APPROVED: _("Live"),
        Product.Status.PENDING: _("Being checked"),
        Product.Status.REJECTED: _("Needs changes"),
        Product.Status.DRAFT: _("Not sent to IGM"),
    }
    found = [
        {"status": status.value, "label": label, "count": counts[status.value]}
        for status, label in labels.items()
        if counts[status.value]
    ]
    return [{"status": "", "label": _("All"), "count": counts.total()}, *found]


def _saved_message(product):
    if product.status == product.Status.PENDING:
        return _("Sent to IGM for checking.")
    return _("Saved. You can send it to IGM when your shop is approved.")
