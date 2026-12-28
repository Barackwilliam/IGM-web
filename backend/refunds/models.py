from django.conf import settings
from django.db import models
from django.utils.translation import gettext_lazy as _

from accounts.phone import PhoneField


class Refund(models.Model):
    """Pesa ya kumrudishia mteja. Anayeandaa haidhinishi, na inatumwa baada ya idhini tu."""

    class Kind(models.TextChoices):
        CANCELLED = "cancelled", _("Order cancelled")
        PROBLEM = "problem", _("Problem with the order")
        UNEXPECTED = "unexpected", _("Money the order did not need")

    class Status(models.TextChoices):
        WAITING = "waiting", _("Waiting for approval")
        APPROVED = "approved", _("Approved, not sent yet")
        SENT = "sent", _("Sent")
        REJECTED = "rejected", _("Rejected")

    kind = models.CharField(_("reason"), max_length=20, choices=Kind)
    status = models.CharField(
        _("status"), max_length=10, choices=Status, default=Status.WAITING, db_index=True
    )
    # Inahusu sehemu ya duka, au malipo ambayo order haikuyahitaji.
    shop_order = models.ForeignKey(
        "orders.ShopOrder",
        on_delete=models.PROTECT,
        null=True,
        related_name="refunds",
        verbose_name=_("shop order"),
    )
    payment = models.ForeignKey(
        "payments.Payment",
        on_delete=models.PROTECT,
        null=True,
        related_name="refunds",
        verbose_name=_("payment"),
    )
    phone = PhoneField(_("send to"), max_length=16)
    amount = models.DecimalField(_("amount (TSh)"), max_digits=14, decimal_places=2)
    note = models.TextField(_("explanation"), max_length=500, blank=True)
    # Tupu = mfumo wenyewe, order ikifutwa au pesa ikizidi.
    prepared_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        related_name="+",
        verbose_name=_("prepared by"),
    )
    decided_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        related_name="+",
        verbose_name=_("decided by"),
    )
    reject_reason = models.TextField(_("why was it rejected?"), max_length=500, blank=True)
    transaction_number = models.CharField(_("transaction number"), max_length=100, blank=True)
    created_at = models.DateTimeField(_("prepared at"), auto_now_add=True)
    decided_at = models.DateTimeField(_("decided at"), null=True)
    sent_at = models.DateTimeField(_("sent at"), null=True)

    class Meta:
        verbose_name = _("refund")
        verbose_name_plural = _("refunds")
        ordering = ["-id"]
        constraints = [
            models.CheckConstraint(condition=models.Q(amount__gt=0), name="refund_amount_gt_0"),
            models.CheckConstraint(
                condition=models.Q(shop_order__isnull=True) ^ models.Q(payment__isnull=True),
                name="refund_has_one_source",
            ),
            # Pesa ileile isirudishwe mara mbili. Iliyokataliwa inaweza kuandaliwa upya.
            models.UniqueConstraint(
                fields=["shop_order"],
                condition=~models.Q(status="rejected"),
                name="refund_once_per_part",
            ),
            models.UniqueConstraint(
                fields=["payment"],
                condition=~models.Q(status="rejected"),
                name="refund_once_per_payment",
            ),
            models.UniqueConstraint(
                fields=["transaction_number"],
                condition=~models.Q(transaction_number=""),
                name="refund_transaction_once",
                violation_error_message=_("This transaction number is already used."),
            ),
        ]

    def __str__(self):
        return f"{self.source}: TSh {self.amount:,.0f}"

    @property
    def source(self):
        return self.shop_order or self.payment
