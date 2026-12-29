from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.utils.translation import gettext_lazy as _

from accounts.phone import PhoneField
from config.places import latitude_field, longitude_field, whole_pin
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


class Destination(models.Model):
    """Mzigo unapelekwa wapi. Order ina nakala yake; anwani ikibadilika order haibadiliki."""

    recipient = models.CharField(_("who receives it?"), max_length=150)
    phone = PhoneField(_("phone number"), max_length=16)
    region = models.CharField(_("region"), max_length=32, choices=Region)
    street = models.CharField(_("area and street"), max_length=200)
    landmark = models.CharField(_("landmark"), max_length=200, blank=True)

    # Si lazima. Inamwongoza mtu wa delivery, na ndiyo inayowezesha muda wa kufika.
    latitude = latitude_field()
    longitude = longitude_field()

    FIELDS = ["recipient", "phone", "region", "street", "landmark"]

    class Meta:
        abstract = True

    @property
    def pin(self):
        return None if self.latitude is None else (self.latitude, self.longitude)

    @property
    def details(self):
        return {field: getattr(self, field) for field in self.FIELDS}


class Address(Destination):
    """Anwani aliyotumia mteja, ili asiiandike tena."""

    customer = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="addresses"
    )
    used_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = _("address")
        verbose_name_plural = _("addresses")
        ordering = ["-used_at"]
        constraints = [whole_pin("address_pin_complete")]

    def __str__(self):
        return f"{self.street}, {self.get_region_display()}"
