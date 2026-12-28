from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models
from django.utils.translation import gettext_lazy as _

from accounts.phone import normalize_phone
from orders.models import OnlyRow
from sellers.models import Shop


class PayoutRules(OnlyRow):
    minimum = models.DecimalField(
        _("smallest payout (TSh)"),
        max_digits=10,
        decimal_places=0,
        default=10000,
        validators=[MinValueValidator(1)],
        help_text=_("A shop with less than this waits until it has enough."),
    )

    class Meta:
        verbose_name = _("payout rules")
        verbose_name_plural = _("payout rules")

    def __str__(self):
        return str(_("Payout rules"))


class PayoutAccount(models.Model):
    """Duka linapopokelea pesa. Likibadilisha ni mstari mpya, ili historia ibaki."""

    class Provider(models.TextChoices):
        MPESA = "mpesa", "M-Pesa"
        AIRTEL = "airtel", "Airtel Money"
        MIXX = "mixx", "Mixx by Yas"
        HALOPESA = "halopesa", "HaloPesa"
        BANK = "bank", _("Bank")

    class Status(models.TextChoices):
        WAITING = "waiting", _("Waiting for approval")
        APPROVED = "approved", _("In use")
        REJECTED = "rejected", _("Rejected")
        REPLACED = "replaced", _("Replaced")

    shop = models.ForeignKey(
        Shop, on_delete=models.PROTECT, related_name="payout_accounts", verbose_name=_("shop")
    )
    provider = models.CharField(_("where?"), max_length=10, choices=Provider)
    bank_name = models.CharField(_("bank name"), max_length=60, blank=True)
    number = models.CharField(_("phone or account number"), max_length=30)
    holder_name = models.CharField(_("name on the account"), max_length=100)
    status = models.CharField(
        _("status"), max_length=10, choices=Status, default=Status.WAITING, db_index=True
    )
    decided_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="+",
        verbose_name=_("decided by"),
    )
    reject_reason = models.TextField(_("why was it rejected?"), max_length=500, blank=True)
    created_at = models.DateTimeField(_("sent at"), auto_now_add=True)
    decided_at = models.DateTimeField(_("decided at"), null=True, blank=True)

    class Meta:
        verbose_name = _("payout number")
        verbose_name_plural = _("payout numbers")
        ordering = ["-id"]
        constraints = [
            models.UniqueConstraint(
                fields=["shop", "status"],
                condition=models.Q(status__in=["waiting", "approved"]),
                name="one_payout_account_per_status",
            ),
        ]

    def __str__(self):
        return f"{self.bank_name or self.get_provider_display()} {self.number}"

    def clean(self):
        if self.provider == self.Provider.BANK:
            self._clean_bank()
        elif self.provider and self.number:
            self.bank_name = ""
            try:
                self.number = normalize_phone(self.number)
            except ValidationError as error:
                raise ValidationError({"number": error}) from None

    def _clean_bank(self):
        self.number = self.number.replace(" ", "").replace("-", "")
        if not self.bank_name:
            raise ValidationError({"bank_name": _("Write the name of the bank.")})
        if not (self.number.isascii() and self.number.isdigit() and 6 <= len(self.number) <= 20):
            raise ValidationError({"number": _("Write the account number, digits only.")})


class Payout(models.Model):
    """Pesa ya duka kwa orders zilizokamilika. Anayeandaa haidhinishi."""

    class Status(models.TextChoices):
        WAITING = "waiting", _("Waiting for approval")
        APPROVED = "approved", _("Approved, not sent yet")
        SENT = "sent", _("Sent")
        REJECTED = "rejected", _("Rejected")
        FAILED = "failed", _("Could not be sent")

    OPEN = [Status.WAITING, Status.APPROVED]

    shop = models.ForeignKey(
        Shop, on_delete=models.PROTECT, related_name="payouts", verbose_name=_("shop")
    )
    account = models.ForeignKey(
        PayoutAccount, on_delete=models.PROTECT, related_name="+", verbose_name=_("send to")
    )
    amount = models.DecimalField(_("amount (TSh)"), max_digits=14, decimal_places=2)
    status = models.CharField(
        _("status"), max_length=10, choices=Status, default=Status.WAITING, db_index=True
    )
    prepared_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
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
    reject_reason = models.TextField(_("what went wrong?"), max_length=500, blank=True)
    transaction_number = models.CharField(_("transaction number"), max_length=100, blank=True)
    created_at = models.DateTimeField(_("prepared at"), auto_now_add=True)
    decided_at = models.DateTimeField(_("decided at"), null=True)
    sent_at = models.DateTimeField(_("sent at"), null=True)

    class Meta:
        verbose_name = _("payout")
        verbose_name_plural = _("payouts")
        ordering = ["-id"]
        constraints = [
            models.CheckConstraint(condition=models.Q(amount__gt=0), name="payout_amount_gt_0"),
            models.UniqueConstraint(
                fields=["shop"],
                condition=models.Q(status__in=["waiting", "approved"]),
                name="one_open_payout_per_shop",
            ),
            models.UniqueConstraint(
                fields=["transaction_number"],
                condition=~models.Q(transaction_number=""),
                name="payout_transaction_once",
                violation_error_message=_("This transaction number is already used."),
            ),
        ]

    def __str__(self):
        return f"{self.shop}: TSh {self.amount:,.0f}"
