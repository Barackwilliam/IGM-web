"""Kufuatilia mzigo ulio njiani: nani yuko wapi, na atafika lini."""

from datetime import timedelta

from django.db.models import Q
from django.utils import timezone
from django.utils.translation import gettext as _

from .models import Trip
from .routes import find_route, provider

LOST_AFTER = timedelta(minutes=2)


def follow(shop_order):
    """Inaitwa na `change_status`: safari ipo wakati mzigo uko njiani tu."""
    if shop_order.status == shop_order.Status.ON_THE_WAY:
        Trip.objects.get_or_create(shop_order=shop_order)
    else:
        Trip.objects.filter(shop_order=shop_order).delete()


def move(trip, latitude, longitude):
    # `update`: safari iliyofutwa sekunde hii isirudi tena.
    Trip.objects.filter(pk=trip.pk).update(
        latitude=latitude, longitude=longitude, seen_at=timezone.now()
    )


def stop(trip):
    """Mtu wa delivery hataki kuonekana tena: mahali alipokuwa panafutwa."""
    Trip.objects.filter(pk=trip.pk).update(
        latitude=None, longitude=None, seen_at=None, route=[], routed_at=None
    )


def live(trip):
    """Kinachoonekana kwenye ramani ya mteja na ya duka."""
    if not trip.place:
        return {"moving": False}
    latitude, longitude = trip.place
    now = timezone.now()
    silent = now - trip.seen_at
    answer = {
        "moving": True,
        "place": [float(latitude), float(longitude)],
        "lost": _last_seen(silent) if silent > LOST_AFTER else "",
    }
    order = trip.shop_order.order
    if order.pin:
        _refresh_route(trip, order.pin, now)
        left = trip.routed_at + timedelta(seconds=trip.route_seconds) - now
        answer |= {
            "route": trip.route,
            "credit": provider().CREDIT if trip.route else "",
            "away": how_far(trip.route_metres),
            "time": how_long(left),
            "arrives": timezone.localtime(now + max(left, timedelta(minutes=1))).strftime("%H:%M"),
        }
    return answer


def how_far(metres):
    km = metres / 1000
    return f"{km:.1f} km" if km < 10 else f"{km:.0f} km"


def how_long(time):
    minutes = max(1, round(time.total_seconds() / 60))
    if minutes < 60:
        return _("%(minutes)d min") % {"minutes": minutes}
    return _("%(hours)d h %(minutes)d min") % {"hours": minutes // 60, "minutes": minutes % 60}


def _last_seen(silent):
    return _("Last seen %(time)s ago") % {"time": how_long(silent)}


def _refresh_route(trip, home, now):
    """Inaitwa mteja au duka likiwa linatazama tu, ili maombi ya kampuni yasiishe bure."""
    due = Q(routed_at=None) | Q(routed_at__lt=now - provider().ASK_EVERY)
    # Anayefanikiwa kubadilisha muda ndiye anayeuliza; anayetazama pamoja naye anatumia ya zamani.
    first_time = trip.route_seconds is None or trip.routed_at is None
    if not Trip.objects.filter(due, pk=trip.pk).update(routed_at=now) and not first_time:
        return
    route = find_route(trip.place, home)
    trip.route, trip.routed_at = route.points, now
    trip.route_metres, trip.route_seconds = route.metres, route.seconds
    Trip.objects.filter(pk=trip.pk).update(
        route=trip.route,
        routed_at=now,
        route_metres=trip.route_metres,
        route_seconds=trip.route_seconds,
    )
