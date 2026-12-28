from django.db import models
from django.utils.translation import gettext_lazy as _

from audit.models import AppendOnlyModel


class Account(models.TextChoices):
    """Pesa iko wapi. CUSTOMER na SHOP ni nje ya IGM; nyingine ziko kwa provider kwa sasa."""

    CUSTOMER = "customer", _("Customer")
    HELD = "held", _("Held until the customer confirms")
    READY = "ready", _("Owed to shops")
    COMMISSION = "commission", _("IGM's commission")
    TO_REFUND = "to_refund", _("To return to customers")
    REVIEW = "review", _("Received, needs a decision")
    SHOP = "shop", _("Paid to shops")


class Entry(AppendOnlyModel):
    """Pesa ikihama kutoka akaunti moja kwenda nyingine. Kosa linarekebishwa kwa mstari mpya."""

    class Reason(models.TextChoices):
        PRODUCTS = "products", _("Products paid")
        DELIVERY = "delivery", _("Delivery paid")
        COMMISSION = "commission", _("Commission")
        EARNINGS = "earnings", _("Released to the shop")
        CANCELLED = "cancelled", _("Order cancelled")
        PROBLEM = "problem", _("Problem, owed to the customer")
        UNEXPECTED = "unexpected", _("Money the order did not need")
        REFUNDED = "refunded", _("Returned to the customer")
        PAID_OUT = "paid_out", _("Sent to the shop")

    reason = models.CharField(_("reason"), max_length=20, choices=Reason)
    from_account = models.CharField(_("from"), max_length=20, choices=Account)
    to_account = models.CharField(_("to"), max_length=20, choices=Account)
    amount = models.DecimalField(_("amount (TSh)"), max_digits=14, decimal_places=2)
    # Mstari unahusu sehemu ya duka au malipo, sio vyote viwili.
    shop_order = models.ForeignKey(
        "orders.ShopOrder",
        on_delete=models.PROTECT,
        null=True,
        related_name="entries",
        verbose_name=_("shop order"),
    )
    payment = models.ForeignKey(
        "payments.Payment",
        on_delete=models.PROTECT,
        null=True,
        related_name="entries",
        verbose_name=_("payment"),
    )
    created_at = models.DateTimeField(_("time"), auto_now_add=True, db_index=True)

    class Meta:
        verbose_name = _("ledger entry")
        verbose_name_plural = _("ledger")
        ordering = ["-id"]
        constraints = [
            models.CheckConstraint(condition=models.Q(amount__gt=0), name="entry_amount_gt_0"),
            models.CheckConstraint(
                condition=~models.Q(from_account=models.F("to_account")), name="entry_moves_money"
            ),
            models.CheckConstraint(
                condition=models.Q(shop_order__isnull=True) ^ models.Q(payment__isnull=True),
                name="entry_has_one_source",
            ),
            # Kitendo kikirudiwa, pesa isihesabiwe mara mbili.
            models.UniqueConstraint(fields=["shop_order", "reason"], name="entry_once_per_part"),
            models.UniqueConstraint(fields=["payment", "reason"], name="entry_once_per_payment"),
        ]

    def __str__(self):
        return f"{self.get_reason_display()}: {self.amount}"
