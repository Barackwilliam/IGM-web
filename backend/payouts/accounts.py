"""Namba ya kupokelea pesa: muuzaji anaiweka, Admin anaidhinisha."""

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.utils import timezone
from django.utils.translation import gettext as _

from accounts.models import Role
from audit.services import record
from sellers.models import Shop

from .models import Payout, PayoutAccount

Status = PayoutAccount.Status


@transaction.atomic
def submit_account(shop, *, provider, number, holder_name, bank_name=""):
    """Namba ya zamani inaendelea hadi mpya ikubaliwe; iliyokuwa inasubiri inaachwa."""
    Shop.objects.select_for_update().get(pk=shop.pk)
    account = PayoutAccount(
        shop=shop,
        provider=provider,
        number=number,
        holder_name=holder_name,
        bank_name=bank_name,
    )
    shop.payout_accounts.filter(status=Status.WAITING).update(status=Status.REPLACED)
    account.full_clean()
    account.save()
    record(shop.owner, "payout_account.submitted", account, {"provider": provider})
    return account


def can_decide(account, user):
    is_admin = user.is_active and user.role == Role.ADMIN
    return is_admin and account.status == Status.WAITING


def has_open_payout(shop):
    return shop.payouts.filter(status__in=Payout.OPEN).exists()


@transaction.atomic
def approve_account(account, admin):
    account = _lock(account, admin)
    if has_open_payout(account.shop):
        raise ValidationError(_("Finish the payout of this shop first."))
    account.shop.payout_accounts.filter(status=Status.APPROVED).update(status=Status.REPLACED)
    _decide(account, admin, Status.APPROVED)


@transaction.atomic
def reject_account(account, admin, reason):
    account = _lock(account, admin)
    account.reject_reason = reason
    _decide(account, admin, Status.REJECTED)


def _lock(account, admin):
    Shop.objects.select_for_update().get(pk=account.shop_id)
    account = PayoutAccount.objects.get(pk=account.pk)
    if not can_decide(account, admin):
        raise PermissionDenied
    return account


def _decide(account, admin, status):
    account.status = status
    account.decided_by = admin
    account.decided_at = timezone.now()
    account.save()
    record(admin, f"payout_account.{status}", account, {"reason": account.reject_reason})
