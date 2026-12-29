from decimal import ROUND_HALF_UP, Decimal

from django.conf import settings
from django.core.files.storage import storages
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from audit.models import AppendOnlyModel
from catalog.models import ProductVariant
from config.places import whole_pin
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


def private_storage():
    return storages["private"]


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
            whole_pin("order_pin_complete"),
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
        DELIVERED = "delivered", _("Delivered")
        PROBLEM = "problem", _("Problem reported")
        COMPLETED = "completed", _("Completed")
        CANCELLED = "cancelled", _("Cancelled")

    class CancelReason(models.TextChoices):
        SOLD_OUT = "sold_out", _("The product is out of stock")
        CANNOT_DELIVER = "cannot_deliver", _("The shop cannot deliver there")
        CUSTOMER = "customer", _("The customer cancelled it")
        NOT_SENT = "not_sent", _("The shop did not send it in time")
        OTHER = "other", _("Another reason")

    class Problem(models.TextChoices):
        NOT_RECEIVED = "not_received", _("I have not received it")
        DAMAGED = "damaged", _("It is damaged")
        WRONG_PRODUCT = "wrong_product", _("It is not what I ordered")
        OTHER = "other", _("Another problem")

    # Njia ya kawaida; `progress` inaonyesha imefika wapi.
    STEPS = [
        Status.PAID,
        Status.ACCEPTED,
        Status.PACKED,
        Status.ON_THE_WAY,
        Status.DELIVERED,
        Status.COMPLETED,
    ]
    # Imelipiwa, na IGM bado inashikilia pesa yake.
    HELD_STATUSES = [*STEPS[:-1], Status.PROBLEM]

    order = models.ForeignKey(Order, on_delete=models.PROTECT, related_name="shop_orders")
    shop = models.ForeignKey(Shop, on_delete=models.PROTECT, related_name="orders")
    status = models.CharField(
        _("status"), max_length=20, choices=Status, default=Status.AWAITING_PAYMENT, db_index=True
    )
    delivery_price = models.DecimalField(_("delivery (TSh)"), max_digits=12, decimal_places=2)
    # Nakala ya siku ya kuagiza: asilimia ikibadilika baadaye haigusi order hii.
    commission = models.DecimalField(
        _("IGM's commission (TSh)"), max_digits=12, decimal_places=2, default=0
    )
    carrier = models.CharField(_("who carries it?"), max_length=100, blank=True)
    carrier_contact = models.CharField(_("phone or tracking number"), max_length=60, blank=True)
    status_since = models.DateTimeField(_("since"), default=timezone.now, editable=False)
    # Ushahidi wa kufikisha: jina la aliyepokea, picha, au vyote.
    received_by = models.CharField(_("who received it?"), max_length=100, blank=True)
    delivery_photo = models.ImageField(
        _("photo of the delivery"), storage=private_storage, upload_to="deliveries/", blank=True
    )
    problem = models.CharField(_("problem"), max_length=20, choices=Problem, blank=True)
    # Kiasi alichorudishiwa mteja kwa sababu ya tatizo.
    refunded = models.DecimalField(
        _("returned to the customer (TSh)"), max_digits=12, decimal_places=2, default=0
    )
    # Payout iliyobeba pesa ya sehemu hii. Tupu = bado haijaandaliwa.
    payout = models.ForeignKey(
        "payouts.Payout",
        on_delete=models.PROTECT,
        null=True,
        editable=False,
        related_name="orders",
        verbose_name=_("payout"),
    )
    # Tupu = haijafutwa baada ya kulipiwa.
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

    @property
    def total(self):
        return self.products_total + self.delivery_price

    @property
    def shop_share(self):
        return self.total - self.refunded - self.commission

    @property
    def progress(self):
        """Kila hatua: imefikiwa au bado. Tupu kwa iliyofutwa, yenye tatizo au isiyolipiwa."""
        if self.status not in self.STEPS:
            return []
        reached = self.STEPS.index(self.status)
        return [index <= reached for index in range(len(self.STEPS))]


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
    # Sababu ya uamuzi wa staff; mteja na muuzaji wanaiona.
    note = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["id"]

    def __str__(self):
        return f"{self.shop_order}: {self.to_status}"


class ProblemMessage(AppendOnlyModel):
    """Mazungumzo ya tatizo: mteja, duka na IGM. Ni ushahidi, kwa hiyo hayabadilishwi."""

    MAX_PHOTOS = 3
    MAX_PER_PART = 30

    shop_order = models.ForeignKey(ShopOrder, on_delete=models.PROTECT, related_name="messages")
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    text = models.TextField(max_length=1000)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["id"]

    def __str__(self):
        return f"{self.sender}: {self.text}"

    @property
    def sender(self):
        if self.author_id == self.shop_order.order.customer_id:
            return _("Customer")
        if self.author_id == self.shop_order.shop.owner_id:
            return self.shop_order.shop.name
        return "IGM"


class ProblemPhoto(AppendOnlyModel):
    message = models.ForeignKey(ProblemMessage, on_delete=models.PROTECT, related_name="photos")
    photo = models.ImageField(storage=private_storage, upload_to="problems/")

    class Meta:
        ordering = ["id"]

    def __str__(self):
        return self.photo.name


class OnlyRow(models.Model):
    """Mpangilio wa jukwaa zima: una mstari mmoja tu."""

    class Meta:
        abstract = True

    def save(self, *args, **kwargs):
        self.pk = 1
        super().save(*args, **kwargs)

    @classmethod
    def current(cls):
        return cls.objects.first() or cls()


class Deadlines(OnlyRow):
    """Muda kabla ya order kuhesabika imechelewa. IGM wanaubadilisha."""

    accept_hours = models.PositiveSmallIntegerField(
        _("hours to accept, from payment"), default=24, validators=[MinValueValidator(1)]
    )
    send_days = models.PositiveSmallIntegerField(
        _("days to send, from payment"), default=3, validators=[MinValueValidator(1)]
    )
    deliver_days = models.PositiveSmallIntegerField(
        _("days on the way"), default=7, validators=[MinValueValidator(1)]
    )
    confirm_days = models.PositiveSmallIntegerField(
        _("days for the customer to confirm"), default=3, validators=[MinValueValidator(1)]
    )

    class Meta:
        verbose_name = _("order deadlines")
        verbose_name_plural = _("order deadlines")

    def __str__(self):
        return str(_("Order deadlines"))


class Commission(OnlyRow):
    """Sehemu ya IGM kwenye bei ya bidhaa. Haikatwi kwenye delivery."""

    percent = models.DecimalField(
        _("percent of the products' price"),
        max_digits=4,
        decimal_places=2,
        default=0,
        validators=[MinValueValidator(0), MaxValueValidator(50)],
        help_text=_("Applies to new orders only."),
    )

    class Meta:
        verbose_name = _("commission")
        verbose_name_plural = _("commission")

    def __str__(self):
        return f"{self.percent}%"

    def on(self, amount):
        """Shilingi kamili: hakuna senti kwenye mobile money."""
        return (amount * self.percent / 100).quantize(Decimal(1), ROUND_HALF_UP)
