import re

from django.core.exceptions import ValidationError
from django.db import models
from django.utils.translation import gettext_lazy as _

_TZ_MOBILE = re.compile(r"(?:\+?255|0)?([67]\d{8})", re.ASCII)


def normalize_phone(value):
    """Badili 0712..., 255712... au +255 712... kuwa +255712...

    Tanzania pekee kwa sasa; nchi nyingine zitaongezwa hapa.
    """
    compact = re.sub(r"[\s\-()]", "", str(value or ""))
    match = _TZ_MOBILE.fullmatch(compact)
    if not match:
        raise ValidationError(
            _("Enter a valid Tanzanian phone number, e.g. 0712 345 678."), code="invalid_phone"
        )
    return f"+255{match[1]}"


class PhoneField(models.CharField):
    """CharField inayosafisha namba wakati wa validation (forms na full_clean)."""

    def to_python(self, value):
        value = super().to_python(value)
        return normalize_phone(value) if value else value
