from django import forms
from django.contrib import admin
from django.utils.translation import gettext_lazy as _

from .models import Shop
from .services import approve_shop, reject_shop


class ReviewForm(forms.ModelForm):
    APPROVE, REJECT = "approve", "reject"

    decision = forms.ChoiceField(
        label=_("Decision"),
        choices=[(APPROVE, _("Approve")), (REJECT, _("Reject"))],
        widget=forms.RadioSelect,
    )

    class Meta:
        model = Shop
        fields = ["rejection_reason"]

    def clean(self):
        data = super().clean()
        if data.get("decision") == self.REJECT and not data.get("rejection_reason"):
            self.add_error("rejection_reason", _("Tell the seller why the shop was rejected."))
        return data


@admin.register(Shop)
class ShopAdmin(admin.ModelAdmin):
    """Staff wanakagua maduka hapa. Hawahariri taarifa za muuzaji."""

    form = ReviewForm
    list_display = ["name", "owner", "type", "region", "status", "submitted_at"]
    list_filter = ["status", "type", "region"]
    search_fields = ["name", "owner__full_name", "owner__phone"]
    list_select_related = ["owner"]
    ordering = ["submitted_at"]

    details = [
        "name",
        "owner",
        "phone",
        "email",
        "type",
        "region",
        "description",
        "national_id",
        "tin",
        "status",
        "submitted_at",
    ]
    readonly_fields = details

    def get_fields(self, request, obj=None):
        if self.has_change_permission(request, obj):
            return [*self.details, "decision", "rejection_reason"]
        return [*self.details, "rejection_reason"]

    def save_model(self, request, obj, form, change):
        if form.cleaned_data["decision"] == ReviewForm.APPROVE:
            approve_shop(obj, request.user)
        else:
            reject_shop(obj, request.user, form.cleaned_data["rejection_reason"])

    @admin.display(description=_("phone"))
    def phone(self, shop):
        return shop.owner.phone

    @admin.display(description=_("email"))
    def email(self, shop):
        return shop.owner.email

    @admin.display(description=_("national ID (NIDA)"))
    def national_id(self, shop):
        return shop.verification.national_id if hasattr(shop, "verification") else None

    @admin.display(description=_("TIN"))
    def tin(self, shop):
        return shop.verification.tin if hasattr(shop, "verification") else None

    def has_module_permission(self, request):
        return request.user.is_active and request.user.is_staff

    def has_view_permission(self, request, obj=None):
        return self.has_module_permission(request)

    def has_change_permission(self, request, obj=None):
        waiting = obj is None or obj.status == Shop.Status.PENDING
        return waiting and self.has_module_permission(request)

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
