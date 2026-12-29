"""Mahali kwenye ramani: fields, mipaka na mipangilio inayotumiwa na duka, anwani na safari."""

from decimal import Decimal
from functools import partial
from math import asin, cos, radians, sin, sqrt

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils.translation import gettext_lazy as _

EARTH_RADIUS = 6_371_000  # mita

# Mipaka ya Tanzania, ili pin isiangukie nchi nyingine.
LATITUDES = [MinValueValidator(-12), MaxValueValidator(Decimal("-0.9"))]
LONGITUDES = [MinValueValidator(29), MaxValueValidator(41)]

_degrees = partial(models.DecimalField, max_digits=9, decimal_places=6, null=True, blank=True)
latitude_field = partial(_degrees, _("latitude"), validators=LATITUDES)
longitude_field = partial(_degrees, _("longitude"), validators=LONGITUDES)


def whole_pin(name):
    """Latitude bila longitude si mahali."""
    return models.CheckConstraint(
        condition=models.Q(latitude__isnull=True, longitude__isnull=True)
        | models.Q(latitude__isnull=False, longitude__isnull=False),
        name=name,
    )


def map_settings():
    return {"map_tiles": settings.MAP_TILES, "map_attribution": settings.MAP_ATTRIBUTION}


def metres_between(start, end):
    """Mstari ulionyooka kati ya (latitude, longitude) mbili."""
    lat1, lng1, lat2, lng2 = (radians(float(degrees)) for degrees in (*start, *end))
    half = sin((lat2 - lat1) / 2) ** 2 + cos(lat1) * cos(lat2) * sin((lng2 - lng1) / 2) ** 2
    return 2 * EARTH_RADIUS * asin(sqrt(half))
