from django import template
from django.urls import reverse
from django.utils.translation import gettext as _

from catalog.models import Product
from orders.attention import LABELS, needing
from payouts.models import Payout, PayoutAccount
from payouts.services import shops_owed, why_not
from refunds.models import Refund
from sellers.models import Shop

register = template.Library()


@register.simple_tag
def waiting_for_staff():
    """Kila kinachosubiri staff: (icon, jina, idadi, ukurasa wenye orodha yake)."""
    shops = reverse("admin:sellers_shop_changelist")
    products = reverse("admin:catalog_product_changelist")
    refunds = reverse("admin:refunds_refund_changelist")
    payouts = reverse("admin:payouts_payout_changelist")
    orders = reverse("admin:orders_shoporder_changelist")
    everything = [
        (
            "shop",
            _("Shops to review"),
            Shop.objects.filter(status=Shop.Status.PENDING).count(),
            f"{shops}?status__exact=pending",
        ),
        (
            "box",
            _("Products to review"),
            Product.objects.filter(status=Product.Status.PENDING).count(),
            f"{products}?status__exact=pending",
        ),
        (
            "money",
            _("Refunds to approve"),
            Refund.objects.filter(status=Refund.Status.WAITING).count(),
            f"{refunds}?status__exact=waiting",
        ),
        (
            "money",
            _("Refunds to send"),
            Refund.objects.filter(status=Refund.Status.APPROVED).count(),
            f"{refunds}?status__exact=approved",
        ),
        (
            "card",
            _("Payout numbers to approve"),
            PayoutAccount.objects.filter(status=PayoutAccount.Status.WAITING).count(),
            f"{reverse('admin:payouts_payoutaccount_changelist')}?status__exact=waiting",
        ),
        ("money", _("Shops to pay"), sum(not why_not(shop) for shop in shops_owed()), payouts),
        (
            "money",
            _("Payouts to approve"),
            Payout.objects.filter(status=Payout.Status.WAITING).count(),
            f"{payouts}?status__exact=waiting",
        ),
        (
            "money",
            _("Payouts to send"),
            Payout.objects.filter(status=Payout.Status.APPROVED).count(),
            f"{payouts}?status__exact=approved",
        ),
        *(
            ("truck", label, needing(kind).count(), f"{orders}?attention={kind}")
            for kind, label in LABELS.items()
        ),
    ]
    # Zenye kazi kwanza.
    return sorted(everything, key=lambda row: not row[2])
