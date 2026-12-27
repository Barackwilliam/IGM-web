from django.core.validators import MinValueValidator
from django.db import models
from django.utils.translation import gettext_lazy as _

from sellers.regions import Region


class DeliveryRate(models.Model):
    """Bei ya kupeleka mzigo wa duka moja kwenye mkoa. Mkoa usio na bei hatupeleki."""

    region = models.CharField(_("region"), max_length=32, choices=Region, unique=True)
    same_region = models.DecimalField(
        _("price from a shop in the same region (TSh)"),
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(0)],
    )
    other_region = models.DecimalField(
        _("price from a shop in another region (TSh)"),
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(0)],
    )

    class Meta:
        verbose_name = _("delivery price")
        verbose_name_plural = _("delivery prices")
        ordering = ["region"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(same_region__gte=0, other_region__gte=0),
                name="delivery_rate_not_negative",
            ),
        ]

    def __str__(self):
        return self.get_region_display()

    def price_from(self, shop):
        return self.same_region if shop.region == self.region else self.other_region
