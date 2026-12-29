"""Mkataba na kampuni ya njia. Kuibadilisha ni class moja yenye `find`, `ASK_EVERY` na `CREDIT`."""

import json
import logging
from dataclasses import dataclass, field
from datetime import timedelta
from http.client import HTTPException
from urllib.request import Request, urlopen

from django.conf import settings
from django.utils.module_loading import import_string

from config.places import metres_between

logger = logging.getLogger(__name__)

MAX_POINTS = 300


class NoRoute(Exception):
    """Kampuni ya njia imekataa, haipatikani, au hakuna barabara."""


@dataclass
class Route:
    metres: int
    seconds: int
    points: list = field(default_factory=list)  # [latitude, longitude]


class Estimate:
    """Bila kampuni ya nje: umbali ulionyooka x 1.3, mwendo wa mjini kisha wa barabara kuu."""

    ASK_EVERY = timedelta(0)
    CREDIT = ""

    def find(self, start, end):
        km = metres_between(start, end) * 1.3 / 1000
        hours = min(km, 10) / 20 + max(km - 10, 0) / 50
        return Route(metres=round(km * 1000), seconds=round(hours * 3600))


class OpenRouteService:
    """Inapokea pointi mbili tu: hakuna jina, simu wala namba ya order."""

    URL = "https://api.heigit.org/openrouteservice/v2/directions/driving-car/geojson"
    ASK_EVERY = timedelta(minutes=2)  # kampuni ina kikomo cha maombi kwa siku
    CREDIT = "© openrouteservice.org by HeiGIT"  # leseni yao inataka lionekane
    TIMEOUT = 5  # sekunde; mteja anasubiri jibu

    def find(self, start, end):
        body = {"coordinates": [[float(lng), float(lat)] for lat, lng in (start, end)]}
        headers = {"Authorization": settings.ORS_API_KEY, "Content-Type": "application/json"}
        request = Request(self.URL, json.dumps(body).encode(), headers)  # noqa: S310
        try:
            with urlopen(request, timeout=self.TIMEOUT) as response:  # noqa: S310
                found = json.load(response)["features"][0]
            summary = found["properties"]["summary"]
            points = [[lat, lng] for lng, lat, *_height in found["geometry"]["coordinates"]]
            return Route(round(summary["distance"]), round(summary["duration"]), thin(points))
        except (OSError, HTTPException, ValueError, LookupError, TypeError) as error:
            raise NoRoute(type(error).__name__) from error


def thin(points):
    """Njia ndefu ina maelfu ya pointi; mia chache zinatosha kwa macho na data ya simu."""
    step = -(-len(points) // MAX_POINTS) or 1
    return points[::step] + points[-1:]


def provider():
    return import_string(settings.ROUTE_PROVIDER)()


def find_route(start, end):
    """Njia halisi, au makadirio kampuni ikishindwa."""
    try:
        return provider().find(start, end)
    except NoRoute as error:
        logger.warning("Njia haikupatikana: %s", error)
        return Estimate().find(start, end)
