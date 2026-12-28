"""Uamuzi wa refund: Admin anaidhinisha au kukataa, kisha staff wanatuma na kuandika namba."""

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.utils import timezone
from django.utils.translation import gettext as _

from accounts.models import Role
from audit.services import record
from ledger.services import return_to_customer
from orders.services import settle_problem

from .models import Refund

Status = Refund.Status


def can_decide(refund, user):
    """Admin tu, na asiwe ndiye aliyeiandaa."""
    is_admin = user.is_active and user.role == Role.ADMIN
    return is_admin and refund.status == Status.WAITING and refund.prepared_by_id != user.pk


def can_send(refund, user):
    return user.is_active and user.is_staff and refund.status == Status.APPROVED


@transaction.atomic
def approve(refund, admin):
    refund = _lock(refund)
    if not can_decide(refund, admin):
        raise PermissionDenied
    if refund.kind == Refund.Kind.PROBLEM:
        settle_problem(refund.shop_order, refund.amount, admin, refund.note)
    _decide(refund, admin, Status.APPROVED)


@transaction.atomic
def reject(refund, admin, reason):
    """Ya tatizo tu: staff wanaamua upya. Nyingine ni pesa ya mteja, lazima irudi."""
    refund = _lock(refund)
    if not can_decide(refund, admin):
        raise PermissionDenied
    if refund.kind != Refund.Kind.PROBLEM:
        raise ValidationError(_("This money belongs to the customer, it must be returned."))
    refund.reject_reason = reason
    _decide(refund, admin, Status.REJECTED)


@transaction.atomic
def mark_sent(refund, staff, transaction_number):
    """Staff ameshatuma pesa; namba ya muamala ndiyo ushahidi."""
    refund = _lock(refund)
    if not can_send(refund, staff):
        raise PermissionDenied
    refund.status = Status.SENT
    refund.transaction_number = transaction_number
    refund.sent_at = timezone.now()
    refund.save()
    return_to_customer(refund)
    record(staff, "refund.sent", refund, {"transaction_number": transaction_number})


def _decide(refund, admin, status):
    refund.status = status
    refund.decided_by = admin
    refund.decided_at = timezone.now()
    refund.save()
    details = {"amount": str(refund.amount), "reason": refund.reject_reason}
    record(admin, f"refund.{status}", refund, details)


def _lock(refund):
    return Refund.objects.select_for_update().get(pk=refund.pk)
