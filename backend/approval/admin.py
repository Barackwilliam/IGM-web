from django import forms
from django.utils.translation import gettext_lazy as _

from accounts.staff_admin import StaffAdmin

from .models import NeedsApproval
from .services import approve, reject


class ReviewForm(forms.ModelForm):
    APPROVE, REJECT = "approve", "reject"

    decision = forms.ChoiceField(
        label=_("Decision"),
        choices=[(APPROVE, _("Approve")), (REJECT, _("Reject"))],
        widget=forms.RadioSelect,
    )
    # Toleo ambalo staff aliliona alipofungua ukurasa.
    version = forms.CharField(widget=forms.HiddenInput)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance.submitted_at:
            self.initial["version"] = self.instance.submitted_at.isoformat()

    def clean(self):
        data = super().clean()
        if data.get("version") != self.initial.get("version"):
            raise forms.ValidationError(
                _("The seller changed this while you were reviewing. Reload the page.")
            )
        if data.get("decision") == self.REJECT and not data.get("rejection_reason"):
            self.add_error("rejection_reason", _("Tell the seller the reason for rejecting."))
        return data


class ReviewAdmin(StaffAdmin):
    """Staff wanasoma `details` na kuamua. Hawahariri taarifa za muuzaji."""

    form = ReviewForm
    details = []
    ordering = ["submitted_at"]

    def get_readonly_fields(self, request, obj=None):
        return [*self.details, "status", "submitted_at"]

    def get_fields(self, request, obj=None):
        fields = self.get_readonly_fields(request, obj)
        if self.has_change_permission(request, obj):
            fields += ["decision", "version"]
        return [*fields, "rejection_reason"]

    def save_model(self, request, obj, form, change):
        if form.cleaned_data["decision"] == ReviewForm.APPROVE:
            approve(obj, request.user)
        else:
            reject(obj, request.user, form.cleaned_data["rejection_reason"])

    def has_change_permission(self, request, obj=None):
        waiting = obj is None or obj.status == NeedsApproval.Status.PENDING
        return waiting and super().has_change_permission(request, obj)

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
