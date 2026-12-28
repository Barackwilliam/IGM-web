"""Vikomo vya majaribio: login, kujisajili na code."""

import ipaddress
from dataclasses import dataclass
from datetime import timedelta
from math import ceil

from django.core.exceptions import ValidationError
from django.utils import timezone
from django.utils.crypto import salted_hmac
from django.utils.translation import gettext as _
from django.utils.translation import ngettext

from config.ip import client_ip

from .models import Attempt


@dataclass(frozen=True)
class Limit:
    name: str
    times: int
    within: timedelta


QUARTER = timedelta(minutes=15)
DAY = timedelta(days=1)

# Mitandao ya simu inawapa wateja wengi IP moja, kwa hiyo kikomo cha mtandao ni kikubwa.
LOGIN_FROM_HERE = Limit("login-here", 5, QUARTER)
LOGIN_TO_ACCOUNT = Limit("login-account", 20, QUARTER)
LOGIN_FROM_NETWORK = Limit("login-network", 50, QUARTER)
SIGN_UP = Limit("sign-up", 30, timedelta(hours=1))
PASSWORD = Limit("password", 5, QUARTER)
TWO_STEP = Limit("two-step", 5, QUARTER)
CODE_AGAIN = Limit("code-again", 1, timedelta(minutes=1))
CODES_TO_PHONE = Limit("codes-phone", 5, DAY)
CODES_BY_USER = Limit("codes-user", 10, DAY)
CODES_FROM_NETWORK = Limit("codes-network", 100, DAY)
LONGEST = DAY


class TooMany(ValidationError):
    def __init__(self, limit):
        super().__init__(_wait(limit.within), code="too_many")


def spend(limit, key):
    """Hesabu jaribio moja; TooMany kikomo kikipita. Key tupu haina kikomo."""
    if not key:
        return None
    key = _hidden(limit, key)
    # Linaandikwa kabla ya kuhesabu, ili maombi ya pamoja yasipite kikomo.
    attempt = Attempt.objects.create(key=key)
    since = timezone.now() - limit.within
    if Attempt.objects.filter(key=key, created_at__gt=since).count() > limit.times:
        attempt.delete()
        raise TooMany(limit)
    return attempt


def forgive(limit, key):
    Attempt.objects.filter(key=_hidden(limit, key)).delete()


def network_of(request):
    """IPv6: mtu mmoja anamiliki anwani nyingi, kwa hiyo tunahesabu /64 nzima."""
    ip = client_ip(request) if request else None
    if ip and ":" in ip:
        return str(ipaddress.ip_network((ip, 64), strict=False))
    return ip


def _hidden(limit, key):
    """Simu, email na IP hazihifadhiwi wazi."""
    return salted_hmac(limit.name, str(key), algorithm="sha256").hexdigest()


def _wait(within):
    if within >= DAY:
        return _("Too many attempts. Try again tomorrow.")
    minutes = ceil(within.total_seconds() / 60)
    return ngettext(
        "Too many attempts. Wait %(minutes)d minute, then try again.",
        "Too many attempts. Wait %(minutes)d minutes, then try again.",
        minutes,
    ) % {"minutes": minutes}
