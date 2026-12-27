from django import template
from django.urls import reverse
from django.utils.translation import gettext as _

from catalog.models import Product
from orders.attention import LABELS, needing
from payments.models import Payment
from sellers.models import Shop

register = template.Library()


@register.simple_tag
def waiting_for_staff():
    """Kila kinachosubiri staff: (jina, idadi, ukurasa wenye orodha yake)."""
    shops = reverse("admin:sellers_shop_changelist")
    products = reverse("admin:catalog_product_changelist")
    payments = reverse("admin:payments_payment_changelist")
    orders = reverse("admin:orders_shoporder_changelist")
    return [
        (
            _("Shops to review"),
            Shop.objects.filter(status=Shop.Status.PENDING).count(),
            f"{shops}?status__exact=pending",
        ),
        (
            _("Products to review"),
            Product.objects.filter(status=Product.Status.PENDING).count(),
            f"{products}?status__exact=pending",
        ),
        (
            _("Payments to review"),
            Payment.objects.filter(status=Payment.Status.REVIEW).count(),
            f"{payments}?status__exact=review",
        ),
        *(
            (label, needing(kind).count(), f"{orders}?attention={kind}")
            for kind, label in LABELS.items()
        ),
    ]
