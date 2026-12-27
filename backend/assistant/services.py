"""Vikomo vya matumizi ya AI, ili bill ya IGM isipande ghafla."""

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone
from django.utils.translation import gettext as _

from catalog.images import prepare_image
from sellers.models import Shop

from .drafting import draft
from .models import AiRequest

MAX_PHOTOS = 3
MAX_NOTES = 500


def suggest_details(shop, photos, notes=""):
    """Mapendekezo ya bidhaa kutoka kwenye picha za muuzaji (uploads).

    Ni draft tu: muuzaji akithibitisha, maelezo yanapita kwenye catalog.services kama kawaida.
    """
    if not 1 <= len(photos) <= MAX_PHOTOS:
        raise ValidationError(_("Choose 1 to 3 photos."))
    if len(notes) > MAX_NOTES:
        raise ValidationError(_("The notes are too long."))
    # Picha inaandikwa upya kwanza, ili GPS ya muuzaji isiende kwa provider.
    cleaned = [prepare_image(photo)[0].read() for photo in photos]

    request = _count_request(shop)
    answer = draft(cleaned, notes)
    request.input_tokens = answer.input_tokens
    request.output_tokens = answer.output_tokens
    request.save(update_fields=["input_tokens", "output_tokens"])
    return answer.data


@transaction.atomic
def _count_request(shop):
    """Hesabu kabla ya kuita AI. Lililoshindwa pia linahesabiwa, kwa sababu linaweza kulipiwa."""
    Shop.objects.select_for_update().get(pk=shop.pk)  # mibonyezo miwili isipite kikomo
    today = timezone.localtime().replace(hour=0, minute=0, second=0, microsecond=0)
    requests = AiRequest.objects.filter(created_at__gte=today)
    if requests.filter(shop=shop).count() >= settings.AI_DAILY_LIMIT_PER_SHOP:
        raise ValidationError(_("You have used all your AI help for today. Try again tomorrow."))
    this_month = AiRequest.objects.filter(created_at__gte=today.replace(day=1))
    if this_month.count() >= settings.AI_MONTHLY_LIMIT:
        raise ValidationError(
            _("AI help is not available right now. You can write the details yourself.")
        )
    return AiRequest.objects.create(shop=shop)
