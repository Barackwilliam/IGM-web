"""Tatizo la order: mteja analiripoti, kisha yeye, duka na IGM wanaandikiana hadi liamuliwe."""

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.utils.translation import gettext as _

from audit.services import record
from refunds import requests as refunds

from .models import ProblemMessage, ProblemPhoto, ShopOrder
from .services import change_status

Status = ShopOrder.Status


@transaction.atomic
def report_problem(shop_order, customer, *, problem, text, photos):
    """Pesa inaendelea kushikiliwa hadi tatizo liishe. Kubonyeza mara mbili hakurudii kitu."""
    part = _lock(shop_order)
    if part.status != Status.PROBLEM:
        change_status(part, Status.PROBLEM, customer, problem=problem)
        _write(part, customer, text, photos)


@transaction.atomic
def answer(shop_order, author, *, text, photos=()):
    """`author` awe mteja, duka hilo au staff: anayeita ndiye anayehakikisha."""
    part = _lock(shop_order)
    if part.status != Status.PROBLEM:
        raise ValidationError(_("This problem is already closed."))
    if part.messages.count() >= ProblemMessage.MAX_PER_PART:
        raise ValidationError(_("There are too many messages here. IGM will call you."))
    _write(part, author, text, photos)


@transaction.atomic
def prepare_refund(shop_order, staff, *, amount, note):
    """Staff anapendekeza kiasi. Pesa haihami hadi Admin aidhinishe."""
    if not (staff.is_active and staff.is_staff):
        raise PermissionDenied
    part = _lock(shop_order)
    if part.status != Status.PROBLEM or refunds.is_waiting(part):
        raise ValidationError(_("This order is not waiting for a decision."))
    if not 0 < amount <= part.total:
        raise ValidationError(_("The amount cannot be more than the customer paid."))
    refund = refunds.for_problem(part, amount, staff, note)
    record(staff, "refund.prepared", refund, {"amount": str(amount), "note": note})
    return refund


def _write(part, author, text, photos):
    message = ProblemMessage.objects.create(shop_order=part, author=author, text=text)
    for photo in photos:
        ProblemPhoto.objects.create(message=message, photo=photo)


def _lock(shop_order):
    return ShopOrder.objects.select_for_update().get(pk=shop_order.pk)
