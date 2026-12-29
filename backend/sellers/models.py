from django.conf import settings
from django.core.validators import RegexValidator
from django.db import models
from django.db.models.functions import Lower
from django.utils.translation import gettext_lazy as _

from approval.models import NeedsApproval
from config.places import latitude_field, longitude_field, whole_pin

from .regions import Region


class Shop(NeedsApproval):
    class Type(models.TextChoices):
        RETAIL = "retail", _("Retail")
        WHOLESALE = "wholesale", _("Wholesale")

    owner = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="shop",
        verbose_name=_("owner"),
    )
    name = models.CharField(_("shop name"), max_length=80)
    type = models.CharField(_("shop type"), max_length=16, choices=Type)
    region = models.CharField(_("region"), max_length=32, choices=Region)
    description = models.TextField(_("description"), max_length=1000, blank=True)

    latitude = latitude_field()
    longitude = longitude_field()
    show_exact_location = models.BooleanField(_("show exact location"), default=False)

    created_at = models.DateTimeField(_("created at"), auto_now_add=True)

    class Meta:
        verbose_name = _("shop")
        verbose_name_plural = _("shops")
        constraints = [
            models.UniqueConstraint(
                Lower("name"),
                name="shop_name_unique_ci",
                violation_error_message=_("This shop name is already taken."),
            ),
            whole_pin("shop_pin_complete"),
        ]

    def __str__(self):
        return self.name

    @property
    def is_on_map(self):
        return self.latitude is not None

    @property
    def public_location(self):
        """Mahali ambapo mteja anaruhusiwa kuona: penyewe, au eneo la karibu kilomita moja."""
        if not self.is_on_map:
            return None
        if self.show_exact_location:
            return self.latitude, self.longitude
        return round(self.latitude, 2), round(self.longitude, 2)


class SellerVerification(models.Model):
    """Taarifa binafsi za muuzaji. Zinaonwa na staff wa IGM pekee, kamwe sio wateja."""

    shop = models.OneToOneField(Shop, on_delete=models.PROTECT, related_name="verification")
    national_id = models.CharField(
        _("national ID (NIDA)"),
        max_length=20,
        validators=[RegexValidator(r"^[0-9]{20}\Z", _("A NIDA number has 20 digits."))],
    )
    tin = models.CharField(
        _("TIN"),
        max_length=9,
        blank=True,
        validators=[RegexValidator(r"^[0-9]{9}\Z", _("A TIN has 9 digits."))],
    )

    class Meta:
        verbose_name = _("seller verification")
        verbose_name_plural = _("seller verifications")

    def __str__(self):
        return self.shop.name
