"""Mkataba kati ya mfumo na provider wa malipo. Kumbadilisha ni kuandika class moja mpya."""

from dataclasses import dataclass
from decimal import Decimal

from django.conf import settings
from django.utils.module_loading import import_string

from .models import Payment


class Refused(Exception):
    """Provider amekataa kabisa: hakuna pesa itakayotoka."""


class NoAnswer(Exception):
    """Hatujui kilichotokea (mtandao, timeout). Malipo yanabaki "waiting" na yataulizwa tena."""


@dataclass
class Result:
    status: Payment.Status  # WAITING, PAID au FAILED
    received: Decimal | None = None
    provider_reference: str = ""
    failure: str = ""


class Provider:
    name = ""
    is_practice = False

    def start(self, payment):
        """Mtumie mteja ombi la kulipa kwenye simu yake. Refused au NoAnswer ikishindikana."""
        raise NotImplementedError

    def check(self, payment):
        """Muulize provider hali ya malipo; rudisha Result. Asiyoyajua kabisa ni FAILED."""
        raise NotImplementedError

    def read_message(self, request):
        """Rudisha `reference` iliyo kwenye ujumbe wa provider, au None ikiwa hausomeki."""
        raise NotImplementedError


def get_provider():
    """None = malipo bado hayajafunguliwa."""
    return import_string(settings.PAYMENT_PROVIDER)() if settings.PAYMENT_PROVIDER else None
