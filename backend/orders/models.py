from django.conf import settings
from django.db import models
from django.utils.translation import gettext_lazy as _

from audit.models import AppendOnlyModel
from catalog.models import ProductVariant
from delivery.models import Destination
from sellers.models import Shop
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


class Order(Destination):
    """Malipo moja ya mteja. Kila duka lina sehemu yake (ShopOrder) yenye status yake."""

    number = models.CharField(_("order number"), max_length=12, unique=True)
    customer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="orders",
        verbose_name=_("customer"),
    )
    total = models.DecimalField(_("total (TSh)"), max_digits=14, decimal_places=2)
    # Fomu moja ya checkout = order moja, hata ikitumwa mara mbili.
    checkout_key = models.UUIDField(editable=False)
    pay_before = models.DateTimeField(_("pay before"), db_index=True)
    paid_at = models.DateTimeField(_("paid at"), null=True, editable=False)
    created_at = models.DateTimeField(_("created at"), auto_now_add=True)

    class Meta:
        verbose_name = _("order")
        verbose_name_plural = _("orders")
        ordering = ["-id"]
        constraints = [
            models.UniqueConstraint(
                fields=["customer", "checkout_key"], name="one_order_per_checkout"
            ),
        ]

    def __str__(self):
        return self.number


class ShopOrder(models.Model):
    class Status(models.TextChoices):
        AWAITING_PAYMENT = "awaiting_payment", _("Awaiting payment")
        PAID = "paid", _("Paid")
        ACCEPTED = "accepted", _("Accepted")
        PACKED = "packed", _("Packed")
        ON_THE_WAY = "on_the_way", _("On the way")
        CANCELLED = "cancelled", _("Cancelled")

    class CancelReason(models.TextChoices):
        SOLD_OUT = "sold_out", _("The product is out of stock")
        CANNOT_DELIVER = "cannot_deliver", _("The shop cannot deliver there")
        OTHER = "other", _("Another reason")

    order = models.ForeignKey(Order, on_delete=models.PROTECT, related_name="shop_orders")
    shop = models.ForeignKey(Shop, on_delete=models.PROTECT, related_name="orders")
    status = models.CharField(
        _("status"), max_length=20, choices=Status, default=Status.AWAITING_PAYMENT, db_index=True
    )
    delivery_price = models.DecimalField(_("delivery (TSh)"), max_digits=12, decimal_places=2)
    carrier = models.CharField(_("who carries it?"), max_length=100, blank=True)
    carrier_contact = models.CharField(_("phone or tracking number"), max_length=60, blank=True)
    # Tupu = haijafutwa na duka.
    cancel_reason = models.CharField(
        _("why was it cancelled?"), max_length=20, choices=CancelReason, blank=True
    )

    class Meta:
        verbose_name = _("shop order")
        verbose_name_plural = _("shop orders")
        ordering = ["id"]
        constraints = [
            models.UniqueConstraint(fields=["order", "shop"], name="shop_once_in_order"),
        ]

    def __str__(self):
        return f"{self.order}: {self.shop}"

    @property
    def products_total(self):
        return sum(item.total for item in self.items.all())


class OrderItem(models.Model):
    """Nakala ya bidhaa kama ilivyokuwa ilipoagizwa."""

    shop_order = models.ForeignKey(ShopOrder, on_delete=models.PROTECT, related_name="items")
    variant = models.ForeignKey(
        ProductVariant, on_delete=models.SET_NULL, null=True, related_name="+"
    )
    product_name = models.CharField(_("product name"), max_length=120)
    option = models.CharField(_("option"), max_length=70, blank=True)
    unit_price = models.DecimalField(_("price (TSh)"), max_digits=12, decimal_places=2)
    quantity = models.PositiveIntegerField(_("quantity"))

    class Meta:
        verbose_name = _("ordered product")
        verbose_name_plural = _("ordered products")
        ordering = ["id"]

    def __str__(self):
        return f"{self.quantity} x {self.product_name}"

    @property
    def total(self):
        return self.unit_price * self.quantity


class StatusChange(AppendOnlyModel):
    """Historia ya order: nani, lini, kutoka hatua ipi kwenda ipi."""

    shop_order = models.ForeignKey(ShopOrder, on_delete=models.PROTECT, related_name="history")
    from_status = models.CharField(max_length=20, choices=ShopOrder.Status, blank=True)
    to_status = models.CharField(max_length=20, choices=ShopOrder.Status)
    # Tupu = mfumo wenyewe (mfano muda wa kulipa umeisha).
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["id"]

    def __str__(self):
        return f"{self.shop_order}: {self.to_status}"
