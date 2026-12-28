"""Kulipa maduka: staff wanaandaa, Admin mwingine anaidhinisha, kisha staff wanatuma."""

from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import Q, Sum
from django.utils import timezone
from django.utils.translation import gettext as _

from accounts.models import Role
from audit.services import record
from ledger.models import Entry
from ledger.services import pay_shop
from sellers.models import Shop

from .models import Payout, PayoutAccount, PayoutRules

Status = Payout.Status


def shops_owed():
    """Maduka yenye pesa tayari ambayo haijaandaliwa; `owed` ni kiasi chake."""
    ready = Q(orders__payout=None, orders__entries__reason=Entry.Reason.EARNINGS)
    shops = Shop.objects.annotate(owed=Sum("orders__entries__amount", filter=ready))
    return shops.filter(owed__gt=0).select_related("owner").order_by("name")


def why_not(shop):
    """Kwa nini duka hili haliwezi kulipwa sasa. Tupu = linaweza."""
    accounts = set(shop.payout_accounts.values_list("status", flat=True))
    if not shop.owner.is_active:
        return _("The owner's account is closed")
    if PayoutAccount.Status.WAITING in accounts:
        return _("Its new number is waiting for approval")
    if PayoutAccount.Status.APPROVED not in accounts:
        return _("It has not given a number")
    if shop.payouts.filter(status__in=Payout.OPEN).exists():
        return _("It has a payout in progress")
    if shop.owed < PayoutRules.current().minimum:
        return _("Below the smallest payout")
    return ""


def prepare_payouts(staff):
    """Payout moja kwa kila duka linaloweza kulipwa, kwa orders zake zote zilizo tayari."""
    if not (staff.is_active and staff.is_staff):
        raise PermissionDenied
    prepared = [_prepare(shop.pk, staff) for shop in shops_owed()]
    return [payout for payout in prepared if payout]


@transaction.atomic
def _prepare(shop_id, staff):
    Shop.objects.select_for_update().get(pk=shop_id)
    shop = shops_owed().filter(pk=shop_id).first()
    if not shop or why_not(shop):
        return None
    payout = Payout.objects.create(
        shop=shop,
        account=shop.payout_accounts.get(status=PayoutAccount.Status.APPROVED),
        amount=shop.owed,
        prepared_by=staff,
    )
    shop.orders.filter(payout=None, entries__reason=Entry.Reason.EARNINGS).update(payout=payout)
    record(staff, "payout.prepared", payout, {"amount": str(payout.amount)})
    return payout


def can_decide(payout, user):
    """Admin tu, na asiwe ndiye aliyeiandaa."""
    is_admin = user.is_active and user.role == Role.ADMIN
    return is_admin and payout.status == Status.WAITING and payout.prepared_by_id != user.pk


def can_send(payout, user):
    return user.is_active and user.is_staff and payout.status == Status.APPROVED


@transaction.atomic
def approve(payout, admin):
    payout = _lock(payout, can_decide, admin)
    _decide(payout, admin, Status.APPROVED)


@transaction.atomic
def reject(payout, admin, reason):
    payout = _lock(payout, can_decide, admin)
    payout.reject_reason = reason
    _decide(payout, admin, Status.REJECTED)
    _release_orders(payout)


@transaction.atomic
def mark_sent(payout, staff, transaction_number):
    """Staff ameshatuma pesa; namba ya muamala ndiyo ushahidi."""
    payout = _lock(payout, can_send, staff)
    payout.status = Status.SENT
    payout.transaction_number = transaction_number
    payout.sent_at = timezone.now()
    payout.save()
    for part in payout.orders.all():
        pay_shop(part)
    record(staff, "payout.sent", payout, {"transaction_number": transaction_number})


@transaction.atomic
def mark_failed(payout, staff, reason):
    """Pesa haikutumwa (mfano namba imefungwa): inarudi kuwa tayari kuandaliwa upya."""
    payout = _lock(payout, can_send, staff)
    payout.status = Status.FAILED
    payout.reject_reason = reason
    payout.save()
    _release_orders(payout)
    record(staff, "payout.failed", payout, {"reason": reason})


def _decide(payout, admin, status):
    payout.status = status
    payout.decided_by = admin
    payout.decided_at = timezone.now()
    payout.save()
    details = {"amount": str(payout.amount), "reason": payout.reject_reason}
    record(admin, f"payout.{status}", payout, details)


def _release_orders(payout):
    payout.orders.update(payout=None)


def _lock(payout, allowed, user):
    payout = Payout.objects.select_for_update().get(pk=payout.pk)
    if not allowed(payout, user):
        raise PermissionDenied
    return payout
