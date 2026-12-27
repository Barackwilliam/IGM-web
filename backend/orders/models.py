from django.conf import settings
from django.db import models
from django.utils.translation import gettext_lazy as _

from catalog.models import ProductVariant
from sellers.regions import Region


class Cart(models.Model):
    """Cart ya asiye na account haina `customer`; namba yake iko kwenye session yake."""

    customer = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="cart",
        verbose_name=_("customer"),
    )
    region = models.CharField(_("deliver to"), max_length=32, choices=Region, blank=True)
    updated_at = models.DateTimeField(_("updated at"), auto_now=True)

    class Meta:
        verbose_name = _("cart")
        verbose_name_plural = _("carts")

    def __str__(self):
        return f"#{self.pk}"


class CartItem(models.Model):
    cart = models.ForeignKey(Cart, on_delete=models.CASCADE, related_name="items")
    variant = models.ForeignKey(ProductVariant, on_delete=models.CASCADE, related_name="+")
    quantity = models.PositiveIntegerField(_("quantity"))
    # Bei aliyoiona mteja alipogusa bidhaa hii mara ya mwisho; ikibadilika tunamwambia.
    seen_price = models.DecimalField(_("price seen (TSh)"), max_digits=12, decimal_places=2)

    class Meta:
        verbose_name = _("product in cart")
        verbose_name_plural = _("products in cart")
        ordering = ["id"]
        constraints = [
            models.UniqueConstraint(fields=["cart", "variant"], name="variant_once_in_cart"),
            models.CheckConstraint(condition=models.Q(quantity__gt=0), name="cart_quantity_gt_0"),
        ]

    def __str__(self):
        return f"{self.quantity} x {self.variant}"
