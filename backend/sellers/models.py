from django.conf import settings
from django.core.validators import RegexValidator
from django.db import models
from django.db.models.functions import Lower
from django.utils.translation import gettext_lazy as _

from .regions import Region


class Shop(models.Model):
    class Type(models.TextChoices):
        RETAIL = "retail", _("Retail")
        WHOLESALE = "wholesale", _("Wholesale")

    class Status(models.TextChoices):
        DRAFT = "draft", _("Draft")
        PENDING = "pending", _("Waiting for review")
        APPROVED = "approved", _("Approved")
        REJECTED = "rejected", _("Rejected")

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

    status = models.CharField(
        _("status"), max_length=16, choices=Status, default=Status.DRAFT, editable=False
    )
    rejection_reason = models.TextField(_("rejection reason"), max_length=500, blank=True)
    submitted_at = models.DateTimeField(_("submitted at"), null=True, editable=False)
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
        ]

    def __str__(self):
        return self.name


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
