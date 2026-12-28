"""Mkataba kati ya mfumo na kampuni ya SMS. Kuibadilisha ni kuandika class moja mpya."""

from django.conf import settings
from django.utils.module_loading import import_string


class NotSent(Exception):
    """Kampuni ya SMS imekataa au haipatikani."""


class Sender:
    is_practice = False

    def send(self, phone, text):
        """Tuma SMS moja. NotSent ikishindikana."""
        raise NotImplementedError


class Practice(Sender):
    """Haitumi kitu: code inaonyeshwa kwenye ukurasa. Ni ya dev na maonyesho tu."""

    is_practice = True

    def send(self, phone, text):
        pass


class NoSender(Sender):
    """Kampuni ya SMS haijaunganishwa, kwa hiyo hakuna simu inayoweza kuthibitishwa."""

    def send(self, phone, text):
        raise NotSent("SMS_PROVIDER haijawekwa.")


def get_sender():
    return import_string(settings.SMS_PROVIDER)() if settings.SMS_PROVIDER else NoSender()
