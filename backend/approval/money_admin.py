"""Ukurasa wa staff wa pesa inayotoka: Admin anaamua, kisha staff wanatuma."""

from django import forms
from django.db import models
from django.utils.translation import gettext_lazy as _

from accounts.staff_admin import StaffAdmin


class Answer(models.TextChoices):
    APPROVE = "approve", _("Approve")
    REJECT = "reject", _("Reject")


class DecisionForm(forms.ModelForm):
    answer = forms.ChoiceField(label=_("Decision"), widget=forms.RadioSelect, choices=Answer)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if reason := self.fields.get("reject_reason"):
            reason.help_text = _("Only when rejecting.")
            reason.widget.attrs["rows"] = 3
        else:
            self.fields["answer"].choices = Answer.choices[:1]

    def clean(self):
        data = super().clean()
        if data.get("answer") == Answer.REJECT and not data.get("reject_reason"):
            self.add_error("reject_reason", _("Write why it is rejected."))
        return data


class SentForm(forms.ModelForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        number = self.fields["transaction_number"]
        number.required = True
        number.help_text = _("Send the money first, then write the number you were given.")


class MoneyAdmin(StaffAdmin):
    """Hakuna anayebadilisha kiasi baada ya kuandaliwa. Vitendo vyenyewe viko kwenye services."""

    details = []
    outcome = ["reject_reason", "transaction_number", "sent_at"]
    decision_form = DecisionForm
    sent_form = SentForm
    sent_fields = ["transaction_number"]

    def can_decide(self, row, user):
        raise NotImplementedError

    def can_reject(self, row):
        return True

    def can_send(self, row, user):
        return False

    def get_fields(self, request, obj=None):
        if self.can_decide(obj, request.user):
            return [*self.details, "answer", *(["reject_reason"] if self.can_reject(obj) else [])]
        if self.can_send(obj, request.user):
            return [*self.details, *self.sent_fields]
        return [*self.details, *self.outcome]

    def get_readonly_fields(self, request, obj=None):
        if self.has_change_permission(request, obj):
            return self.details
        return [*self.details, *self.outcome]

    def get_form(self, request, obj=None, **kwargs):
        if self.can_decide(obj, request.user):
            kwargs["form"] = self.decision_form
        elif self.can_send(obj, request.user):
            kwargs["form"] = self.sent_form
        return super().get_form(request, obj, **kwargs)

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def has_change_permission(self, request, obj=None):
        if obj is None:
            return super().has_change_permission(request)
        return self.can_decide(obj, request.user) or self.can_send(obj, request.user)

    def save_model(self, request, row, form, change):
        data = form.cleaned_data
        if data.get("answer") == Answer.APPROVE:
            self.approve(row, request.user)
        elif data.get("answer") == Answer.REJECT:
            self.reject(row, request.user, data["reject_reason"])
        else:
            self.finish(row, request.user, data)
