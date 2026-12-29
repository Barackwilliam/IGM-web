"""Ramani ya mzigo: mteja na duka wanatazama; mtu wa delivery anatuma alipo kwa link yake."""

from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.http import Http404, HttpResponse, HttpResponseBadRequest, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST, require_safe

from config.places import map_settings
from orders.models import ShopOrder

from . import services
from .forms import PlaceForm
from .models import Trip

GONE = 410  # mzigo umefika: simu ya mtu wa delivery iache kutuma


@never_cache
@require_safe
@login_required
def live_page(request, number, part_id):
    """Mteja huyo, duka hilo, na staff tu."""
    parts = ShopOrder.objects.select_related("order", "shop")
    part = get_object_or_404(parts, pk=part_id, order__number=number)
    user = request.user
    if not (user.is_staff or user.pk in (part.order.customer_id, part.shop.owner_id)):
        raise Http404
    trip = Trip.objects.filter(shop_order=part).select_related("shop_order__order").first()
    return JsonResponse(services.live(trip) if trip else {"over": True})


@require_POST
@login_required
def home_pin_page(request, number):
    """Mteja aliyeagiza bila pin anaiongeza, ili muda wa kufika uhesabike."""
    order = get_object_or_404(request.user.orders, number=number)
    form = PlaceForm(request.POST)
    if form.is_valid() and not order.pin:
        order.latitude = form.cleaned_data["latitude"]
        order.longitude = form.cleaned_data["longitude"]
        order.save(update_fields=["latitude", "longitude"])
    return redirect("orders:order", number)


@never_cache
@require_safe
def driver_page(request, token):
    trip = _find(token)
    if not trip:
        return render(request, "tracking/over.html", status=GONE)
    context = {
        "trip": trip,
        "order": trip.shop_order.order,
        "shop": trip.shop_order.shop,
        "practice": settings.PRACTICE_DRIVING,
        **map_settings(),
    }
    return render(request, "tracking/driver.html", context)


@require_POST
def here_page(request, token):
    trip = _find(token)
    if not trip:
        return HttpResponse(status=GONE)
    form = PlaceForm(request.POST)
    if not form.is_valid():
        return HttpResponseBadRequest()
    services.move(trip, **form.cleaned_data)
    return HttpResponse(status=204)


@require_POST
def stop_page(request, token):
    trip = _find(token)
    if trip:
        services.stop(trip)
    return HttpResponse(status=204)


def _find(token):
    trips = Trip.objects.select_related("shop_order__order", "shop_order__shop")
    return trips.filter(token=token).first()
