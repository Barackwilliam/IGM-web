from django import forms
from django.contrib import admin
from django.db import models
from django.shortcuts import redirect
from django.urls import path, reverse
from django.utils.html import format_html_join, mark_safe
from django.utils.translation import gettext_lazy as _
from django.utils.translation import ngettext
from django.views.decorators.http import require_POST

from accounts.models import Role
from approval.money_admin import Answer, DecisionForm, MoneyAdmin, SentForm
from catalog.templatetags.money import tsh
from orders.admin import OnlyRowAdmin

from . import accounts, services
from .models import Payout, PayoutAccount, PayoutRules

admin.site.register(PayoutRules, OnlyRowAdmin)


class AccountDecisionForm(DecisionForm):
    def clean(self):
        data = super().clean()
        busy = accounts.has_open_payout(self.instance.shop)
        if data.get("answer") == Answer.APPROVE and busy:
            self.add_error("answer", _("Finish the payout of this shop first."))
        return data


@admin.register(PayoutAccount)
class PayoutAccountAdmin(MoneyAdmin):
    """Admin analinganisha jina la akaunti na la mwenye duka, kisha anaidhinisha."""

    list_display = ["shop", "provider", "number", "holder_name", "status_badge", "created_at"]
    list_filter = ["status", "provider"]
    list_select_related = ["shop"]
    search_fields = ["shop__name", "number", "holder_name"]
    details = [
        "shop", "owner", "provider", "bank_name", "number", "holder_name", "in_use", "status",
        "created_at", "decided_by", "decided_at",
    ]  # fmt: skip
    outcome = ["reject_reason"]
    decision_form = AccountDecisionForm

    def can_decide(self, account, user):
        return accounts.can_decide(account, user)

    def approve(self, account, user):
        accounts.approve_account(account, user)

    def reject(self, account, user, reason):
        accounts.reject_account(account, user, reason)

    @admin.display(description=_("owner"))
    def owner(self, account):
        return f"{account.shop.owner.full_name} ({account.shop.owner.phone})"

    @admin.display(description=_("number in use now"))
    def in_use(self, account):
        return account.shop.payout_accounts.filter(status=PayoutAccount.Status.APPROVED).first()


class Result(models.TextChoices):
    SENT = "sent", _("The money was sent")
    FAILED = "failed", _("It could not be sent")


class PayoutSentForm(SentForm):
    result = forms.ChoiceField(
        label=_("Result"), widget=forms.RadioSelect, choices=Result, initial=Result.SENT
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["transaction_number"].required = False
        reason = self.fields["reject_reason"]
        reason.help_text = _("Only when it could not be sent.")
        reason.widget.attrs["rows"] = 3

    def clean(self):
        data = super().clean()
        failed = data.get("result") == Result.FAILED
        needed = "reject_reason" if failed else "transaction_number"
        if not data.get(needed):
            self.add_error(needed, _("This is needed."))
        if failed and data.get("transaction_number"):
            self.add_error("transaction_number", _("Leave this empty if it was not sent."))
        return data


@admin.register(Payout)
class PayoutAdmin(MoneyAdmin):
    list_display = ["shop", "money", "account", "status_badge", "created_at", "sent_at"]
    list_filter = ["status", "created_at"]
    list_select_related = ["shop", "account"]
    search_fields = ["shop__name", "account__number", "transaction_number"]
    actions = ["approve_selected"]
    details = [
        "shop", "money", "account", "holder", "order_list", "status", "prepared_by",
        "created_at", "decided_by", "decided_at",
    ]  # fmt: skip
    sent_form = PayoutSentForm
    sent_fields = ["result", "transaction_number", "reject_reason"]

    def can_decide(self, payout, user):
        return services.can_decide(payout, user)

    def can_send(self, payout, user):
        return services.can_send(payout, user)

    def approve(self, payout, user):
        services.approve(payout, user)

    def reject(self, payout, user, reason):
        services.reject(payout, user, reason)

    def finish(self, payout, user, data):
        if data["result"] == Result.FAILED:
            services.mark_failed(payout, user, data["reject_reason"])
        else:
            services.mark_sent(payout, user, data["transaction_number"])

    @admin.display(description=_("name on the account"))
    def holder(self, payout):
        return payout.account.holder_name

    @admin.display(description=_("orders"))
    def order_list(self, payout):
        parts = payout.orders.select_related("order").prefetch_related("items")
        rows = (
            (
                reverse("admin:orders_shoporder_change", args=[part.pk]),
                part.order.number,
                tsh(part.shop_share),
            )
            for part in parts
        )
        return format_html_join(mark_safe("<br>"), '<a href="{}">{}</a>: {}', rows)

    def get_urls(self):
        prepare = self.admin_site.admin_view(require_POST(self.prepare_page))
        return [path("prepare/", prepare, name="payouts_prepare"), *super().get_urls()]

    def prepare_page(self, request):
        count = len(services.prepare_payouts(request.user))
        text = ngettext("%d payout prepared.", "%d payouts prepared.", count) % count
        self.message_user(request, text)
        return redirect("admin:payouts_payout_changelist")

    def changelist_view(self, request, extra_context=None):
        owed = [(shop, services.why_not(shop)) for shop in services.shops_owed()]
        can_pay = [shop.owed for shop, reason in owed if not reason]
        context = {"owed": owed, "can_pay": len(can_pay), "can_pay_total": sum(can_pay)}
        return super().changelist_view(request, {**context, **(extra_context or {})})

    def get_actions(self, request):
        return super().get_actions(request) if request.user.role == Role.ADMIN else {}

    @admin.action(description=_("Approve the chosen payouts"))
    def approve_selected(self, request, payouts):
        chosen = [payout for payout in payouts if services.can_decide(payout, request.user)]
        for payout in chosen:
            services.approve(payout, request.user)
        text = ngettext("%d payout approved.", "%d payouts approved.", len(chosen)) % len(chosen)
        self.message_user(request, text)
