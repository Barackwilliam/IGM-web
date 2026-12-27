"""Orders zinazohitaji macho ya staff: zilizochelewa na zenye matatizo."""

from datetime import timedelta

from django.db.models import Q
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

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


def staff_can_complete(shop_order):
    """Tatizo, au mteja aliyekaa kimya baada ya kufikishiwa. Kabla ya hapo uamuzi ni wa mteja."""
    rules = _rules()
    waiting = ShopOrder.objects.filter(rules["problem"] | rules["confirm"])
    return waiting.filter(pk=shop_order.pk).exists()


def _rules():
    limits, now = Deadlines.current(), timezone.now()
    accept_by = now - timedelta(hours=limits.accept_hours)
    send_by = now - timedelta(days=limits.send_days)
    deliver_by = now - timedelta(days=limits.deliver_days)
    confirm_by = now - timedelta(days=limits.confirm_days)
    return {
        "problem": Q(status=Status.PROBLEM),
        "accept": Q(status=Status.PAID, order__paid_at__lt=accept_by),
        "send": Q(status__in=[Status.ACCEPTED, Status.PACKED], order__paid_at__lt=send_by),
        "deliver": Q(status=Status.ON_THE_WAY, status_since__lt=deliver_by),
        "confirm": Q(status=Status.DELIVERED, status_since__lt=confirm_by),
    }
