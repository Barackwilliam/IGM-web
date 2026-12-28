from django.contrib import admin
from django.urls import reverse
from django.utils.html import format_html
from django.utils.translation import gettext_lazy as _

from approval.money_admin import MoneyAdmin

from . import services
from .models import Refund


@admin.register(Refund)
class RefundAdmin(MoneyAdmin):
    list_display = ["source", "kind", "money", "phone", "status_badge", "created_at"]
    list_filter = ["status", "kind", "created_at"]
    list_select_related = ["shop_order__order", "shop_order__shop", "payment"]
    search_fields = ["shop_order__order__number", "payment__reference", "phone"]
    search_fields += ["transaction_number"]
    details = [
        "source_link", "kind", "money", "phone", "note", "status", "prepared_by", "created_at",
        "decided_by", "decided_at",
    ]  # fmt: skip

    def can_decide(self, refund, user):
        return services.can_decide(refund, user)

    def can_reject(self, refund):
        return refund.kind == Refund.Kind.PROBLEM

    def can_send(self, refund, user):
        return services.can_send(refund, user)

    def approve(self, refund, user):
        services.approve(refund, user)

    def reject(self, refund, user, reason):
        services.reject(refund, user, reason)

    def finish(self, refund, user, data):
        services.mark_sent(refund, user, data["transaction_number"])

    @admin.display(description=_("order"))
    def source_link(self, refund):
        page = "orders_shoporder" if refund.shop_order else "payments_payment"
        url = reverse(f"admin:{page}_change", args=[refund.source.pk])
        return format_html('<a href="{}">{}</a>', url, refund.source)
