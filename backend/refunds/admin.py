from django import forms
from django.contrib import admin
from django.db import models
from django.urls import reverse
from django.utils.html import format_html
from django.utils.translation import gettext_lazy as _

from accounts.staff_admin import StaffAdmin

from .models import Refund
from .services import approve, can_decide, can_send, mark_sent, reject


class Answer(models.TextChoices):
    APPROVE = "approve", _("Approve. The money can be sent")
    REJECT = "reject", _("Reject. Staff will decide again")


class ApprovalForm(forms.ModelForm):
    answer = forms.ChoiceField(label=_("Decision"), widget=forms.RadioSelect)

    class Meta:
        model = Refund
        fields = ["reject_reason"]
        help_texts = {"reject_reason": _("Only when rejecting. Staff will see it.")}
        widgets = {"reject_reason": forms.Textarea({"rows": 3})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        can_reject = self.instance.kind == Refund.Kind.PROBLEM
        self.fields["answer"].choices = Answer.choices if can_reject else Answer.choices[:1]

    def clean(self):
        data = super().clean()
        if data.get("answer") == Answer.REJECT and not data.get("reject_reason"):
            self.add_error("reject_reason", _("Write why it is rejected."))
        return data


class SentForm(forms.ModelForm):
    class Meta:
        model = Refund
        fields = ["transaction_number"]
        help_texts = {
            "transaction_number": _("Send the money first, then write the number you were given.")
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["transaction_number"].required = True


@admin.register(Refund)
class RefundAdmin(StaffAdmin):
    """Admin anaidhinisha, staff wanatuma. Hakuna anayebadilisha kiasi baada ya kuandaliwa."""

    list_display = ["source", "kind", "amount", "phone", "status", "created_at"]
    list_filter = ["status", "kind", "created_at"]
    list_select_related = ["shop_order__order", "shop_order__shop", "payment"]
    search_fields = ["shop_order__order__number", "payment__reference", "phone"]
    search_fields += ["transaction_number"]
    details = [
        "source_link", "kind", "amount", "phone", "note", "status", "prepared_by", "created_at",
        "decided_by", "decided_at",
    ]  # fmt: skip

    def get_readonly_fields(self, request, obj=None):
        waiting = [] if can_decide(obj, request.user) else ["reject_reason"]
        sending = [] if can_send(obj, request.user) else ["transaction_number", "sent_at"]
        return [*self.details, *waiting, *sending]

    def get_fields(self, request, obj=None):
        if can_decide(obj, request.user):
            can_reject = obj.kind == Refund.Kind.PROBLEM
            return [*self.details, "answer", *(["reject_reason"] if can_reject else [])]
        if can_send(obj, request.user):
            return [*self.details, "transaction_number"]
        return [*self.details, "reject_reason", "transaction_number", "sent_at"]

    def get_form(self, request, obj=None, **kwargs):
        if can_decide(obj, request.user):
            kwargs["form"] = ApprovalForm
        elif can_send(obj, request.user):
            kwargs["form"] = SentForm
        return super().get_form(request, obj, **kwargs)

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def has_change_permission(self, request, obj=None):
        if obj is None:
            return super().has_change_permission(request)
        return can_decide(obj, request.user) or can_send(obj, request.user)

    def save_model(self, request, refund, form, change):
        data = form.cleaned_data
        if "transaction_number" in data:
            mark_sent(refund, request.user, data["transaction_number"])
        elif data["answer"] == Answer.APPROVE:
            approve(refund, request.user)
        else:
            reject(refund, request.user, data["reject_reason"])

    @admin.display(description=_("order"))
    def source_link(self, refund):
        page = "orders_shoporder" if refund.shop_order else "payments_payment"
        url = reverse(f"admin:{page}_change", args=[refund.source.pk])
        return format_html('<a href="{}">{}</a>', url, refund.source)
