"""Mzunguko wa idhini: rasimu -> inasubiri -> imekubaliwa au imekataliwa."""

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.utils import timezone
from django.utils.translation import gettext as _

from audit.services import record

from .models import NeedsApproval

Status = NeedsApproval.Status


@transaction.atomic
def submit(item, actor):
    item = _lock(item, allowed=[Status.DRAFT, Status.REJECTED])
    item.status = Status.PENDING
    item.submitted_at = timezone.now()
    item.rejection_reason = ""
    item.save()
    _record(actor, "submitted", item)
    return item


@transaction.atomic
def approve(item, reviewer):
    _require_staff(reviewer)
    item = _lock(item, allowed=[Status.PENDING])
    item.status = Status.APPROVED
    item.save()
    _record(reviewer, "approved", item)
    return item


@transaction.atomic
def reject(item, reviewer, reason):
    _require_staff(reviewer)
    reason = reason.strip()
    if not reason:
        raise ValidationError(_("Tell the seller the reason for rejecting."))

    item = _lock(item, allowed=[Status.PENDING])
    item.status = Status.REJECTED
    item.rejection_reason = reason
    item.save()
    _record(reviewer, "rejected", item, {"reason": reason})
    return item


def _lock(item, allowed):
    """Soma upya na ufunge, ili staff wawili wasiamue kwa wakati mmoja."""
    item = type(item).objects.select_for_update().get(pk=item.pk)
    if item.status not in allowed:
        raise ValidationError(_("This is not possible in the current status."))
    return item


def _require_staff(user):
    if not (user.is_active and user.is_staff):
        raise PermissionDenied("Only IGM staff can review.")


def _record(actor, verb, item, data=None):
    record(actor, f"{item._meta.model_name}.{verb}", item, data)
