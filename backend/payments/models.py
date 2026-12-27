from django.db import models
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from accounts.phone import PhoneField
from orders.models import Order


class Payment(models.Model):
    """Jaribio moja la kulipa order. Likishindikana, mteja anaanza jingine."""

    class Status(models.TextChoices):
        WAITING = "waiting", _("Waiting")
        PAID = "paid", _("Paid")
        FAILED = "failed", _("Failed")
        # Pesa imeingia lakini order haiihitaji: imefutwa, imeshalipwa, au kiasi hakilingani.
        REVIEW = "review", _("Received, needs a decision")

    class Failure(models.TextChoices):
        LOW_BALANCE = "low_balance", _("There is not enough money in the account.")
        DECLINED = "declined", _("The payment was declined.")
        NOT_ANSWERED = "not_answered", _("The PIN was not entered in time.")
        OTHER = "other", _("The payment did not go through.")

    order = models.ForeignKey(
        Order, on_delete=models.PROTECT, related_name="payments", verbose_name=_("order")
    )
    # Namba yetu, inayotumwa kwa provider: namba ya order + namba ya jaribio.
    reference = models.CharField(_("reference"), max_length=20, unique=True)
    provider = models.CharField(_("provider"), max_length=30)
    provider_reference = models.CharField(_("provider's number"), max_length=100, blank=True)
    phone = PhoneField(_("phone number"), max_length=16)
    amount = models.DecimalField(_("amount (TSh)"), max_digits=14, decimal_places=2)
    received = models.DecimalField(
        _("received (TSh)"), max_digits=14, decimal_places=2, null=True, blank=True
    )
    status = models.CharField(
        _("status"), max_length=10, choices=Status, default=Status.WAITING, db_index=True
    )
    failure = models.CharField(_("why it failed"), max_length=20, choices=Failure, blank=True)
    created_at = models.DateTimeField(_("started at"), default=timezone.now)
    finished_at = models.DateTimeField(_("finished at"), null=True, blank=True)

    class Meta:
        verbose_name = _("payment")
        verbose_name_plural = _("payments")
        ordering = ["-id"]
        constraints = [
            models.UniqueConstraint(
                fields=["order"],
                condition=models.Q(status="paid"),
                name="order_paid_once",
                violation_error_message=_("This order is already paid."),
            ),
        ]

    def __str__(self):
        return self.reference
