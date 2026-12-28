"""Orders zinazohitaji macho ya staff: zilizochelewa na zenye matatizo."""

from datetime import timedelta

from django.db.models import Q, TextChoices
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from refunds.requests import is_waiting

from .models import Deadlines, ShopOrder

Status = ShopOrder.Status
LABELS = {
    "problem": _("Problems to decide"),
    "accept": _("Not accepted in time"),
    "send": _("Not sent in time"),
    "deliver": _("Too long on the way"),
    "confirm": _("Delivered, not confirmed"),
}


def needing(kind):
    return ShopOrder.objects.filter(_rules()[kind])


class Decision(TextChoices):
    MESSAGE = "message", _("Write to the customer and the shop")
    REFUND = "refund", _("Return money to the customer")
    COMPLETE = "complete", _("Complete the order and pay the shop")
    CANCEL = "cancel", _("Cancel the order and return the money")


def decisions(shop_order):
    """Staff wanaweza kuamua nini sasa. Kabla ya muda kupita, uamuzi ni wa mteja na duka."""
    if shop_order.status == Status.PROBLEM:
        if is_waiting(shop_order):  # Admin bado hajaamua refund
            return [Decision.MESSAGE]
        return [Decision.MESSAGE, Decision.REFUND, Decision.COMPLETE]
    if _is_late(shop_order, "confirm"):
        return [Decision.COMPLETE]
    if _is_late(shop_order, "accept", "send"):
        return [Decision.CANCEL]
    return []


def _is_late(shop_order, *kinds):
    return any(needing(kind).filter(pk=shop_order.pk).exists() for kind in kinds)


def _rules():
    limits, now = Deadlines.current(), timezone.now()
    accept_by = now - timedelta(hours=limits.accept_hours)
    send_by = now - timedelta(days=limits.send_days)
    deliver_by = now - timedelta(days=limits.deliver_days)
    confirm_by = now - timedelta(days=limits.confirm_days)
    return {
        "problem": Q(status=Status.PROBLEM) & ~Q(refunds__status="waiting"),
        "accept": Q(status=Status.PAID, order__paid_at__lt=accept_by),
        "send": Q(status__in=[Status.ACCEPTED, Status.PACKED], order__paid_at__lt=send_by),
        "deliver": Q(status=Status.ON_THE_WAY, status_since__lt=deliver_by),
        "confirm": Q(status=Status.DELIVERED, status_since__lt=confirm_by),
    }
