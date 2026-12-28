"""Staff wanafuatilia orders. Wanasoma tu, isipokuwa order inayosubiri uamuzi wa IGM."""

from django import forms
from django.contrib import admin
from django.core.exceptions import ValidationError
from django.urls import reverse
from django.utils.html import format_html, format_html_join
from django.utils.timezone import localtime
from django.utils.translation import gettext_lazy as _

from accounts.models import Role
from accounts.phone import normalize_phone
from accounts.staff_admin import StaffAdmin
from audit.services import record

from .attention import LABELS, Decision, decisions, needing
from .models import Commission, Deadlines, ShopOrder
from .problems import answer, prepare_refund
from .services import cancel_by_staff, complete_by_staff


def _when(moment):
    return localtime(moment).strftime("%d/%m/%Y %H:%M")


class DecisionForm(forms.ModelForm):
    decision = forms.ChoiceField(label=_("Decision"), widget=forms.RadioSelect)
    amount = forms.DecimalField(
        label=_("Amount to return (TSh)"),
        min_value=1,
        decimal_places=0,
        required=False,
        help_text=_("Only when returning money. An administrator must approve it."),
    )
    note = forms.CharField(
        label=_("Explanation"),
        max_length=500,
        widget=forms.Textarea({"rows": 3}),
        help_text=_("The customer and the shop will see it."),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        available = decisions(self.instance)
        self.fields["decision"].choices = [(choice, choice.label) for choice in available]

    def clean(self):
        data = super().clean()
        if data.get("decision") == Decision.REFUND and "amount" not in self.errors:
            if not data.get("amount"):
                self.add_error("amount", _("Write the amount to return."))
            elif data["amount"] > self.instance.total:
                message = _("The amount cannot be more than the customer paid.")
                self.add_error("amount", message)
        return data


class AttentionFilter(admin.SimpleListFilter):
    title = _("needs attention")
    parameter_name = "attention"

    def lookups(self, request, model_admin):
        return LABELS.items()

    def queryset(self, request, queryset):
        if self.value() in LABELS:
            return queryset.filter(pk__in=needing(self.value()))
        return queryset


@admin.register(ShopOrder)
class ShopOrderAdmin(StaffAdmin):
    form = DecisionForm
    list_display = ["order", "shop", "customer", "status_badge", "status_since"]
    list_filter = [AttentionFilter, "status", "order__region"]
    list_select_related = ["order__customer", "shop"]
    search_fields = ["order__number", "order__phone", "order__customer__phone", "shop__name"]
    search_help_text = _("Order number, phone or shop")
    ordering = ["-order__id", "pk"]
    details = [
        "order", "status", "status_since", "shop", "shop_phone", "customer", "receiver", "products",
        "delivery_price", "commission", "order_total", "paid_at", "carrier", "carrier_contact",
        "received_by", "photo", "problem", "conversation", "cancel_reason", "refunded", "refund",
        "steps",
    ]  # fmt: skip

    def get_readonly_fields(self, request, obj=None):
        return self.details

    def get_fields(self, request, obj=None):
        if not self.has_change_permission(request, obj):
            return self.details
        amount = ["amount"] if Decision.REFUND in decisions(obj) else []
        return [*self.details, "decision", *amount, "note"]

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def has_change_permission(self, request, obj=None):
        waiting = obj is None or decisions(obj)
        return bool(waiting) and super().has_change_permission(request, obj)

    def save_model(self, request, obj, form, change):
        staff, data = request.user, form.cleaned_data
        match data["decision"]:
            case Decision.MESSAGE:
                answer(obj, staff, text=data["note"])
            case Decision.REFUND:
                prepare_refund(obj, staff, amount=data["amount"], note=data["note"])
            case Decision.COMPLETE:
                complete_by_staff(obj, staff, data["note"])
            case Decision.CANCEL:
                cancel_by_staff(obj, staff, data["note"])

    def get_search_results(self, request, queryset, search_term):
        try:
            search_term = normalize_phone(search_term)  # 0755... kwenye database ni +255755...
        except ValidationError:
            pass
        return super().get_search_results(request, queryset, search_term)

    @admin.display(description=_("customer"))
    def customer(self, part):
        return f"{part.order.customer} ({part.order.customer.phone})"

    @admin.display(description=_("shop phone"))
    def shop_phone(self, part):
        return part.shop.owner.phone

    @admin.display(description=_("receiver"))
    def receiver(self, part):
        order = part.order
        address = [order.recipient, order.phone, order.street, order.landmark]
        return ", ".join(filter(None, [*address, order.get_region_display()]))

    @admin.display(description=_("products"))
    def products(self, part):
        rows = ((item, item.option, item.total) for item in part.items.all())
        return format_html_join("", "<div>{} {}: TSh {}</div>", rows)

    @admin.display(description=_("total of the whole order (TSh)"))
    def order_total(self, part):
        return part.order.total

    @admin.display(description=_("paid at"))
    def paid_at(self, part):
        return part.order.paid_at and _when(part.order.paid_at)

    @admin.display(description=_("photo of the delivery"))
    def photo(self, part):
        if not part.delivery_photo:
            return None
        url = reverse("orders:photo", args=[part.order.number, part.pk])
        return format_html('<img src="{}" alt="" style="max-width: 20rem">', url)

    @admin.display(description=_("conversation"))
    def conversation(self, part):
        messages = part.messages.select_related("author").prefetch_related("photos")
        rows = (
            (_when(message.created_at), message.sender, message.text, self._photos(part, message))
            for message in messages
        )
        return format_html_join("", "<p>{} <strong>{}</strong><br>{}<br>{}</p>", rows)

    def _photos(self, part, message):
        urls = (
            (reverse("orders:problem_photo", args=[part.order.number, photo.pk]),)
            for photo in message.photos.all()
        )
        link = '<a href="{0}" target="_blank"><img src="{0}" alt="" style="height: 8rem"></a> '
        return format_html_join("", link, urls)

    @admin.display(description=_("refund"))
    def refund(self, part):
        rows = (
            (reverse("admin:refunds_refund_change", args=[refund.pk]), refund.amount, refund)
            for refund in part.refunds.all()
        )
        rows = ((url, amount, refund.get_status_display()) for url, amount, refund in rows)
        return format_html_join("", '<div><a href="{}">TSh {}</a>, {}</div>', rows)

    @admin.display(description=_("history"))
    def steps(self, part):
        rows = (
            (
                _when(step.created_at),
                step.get_to_status_display(),
                step.actor or _("system"),
                step.note,
            )
            for step in part.history.select_related("actor")
        )
        return format_html_join("", "<div>{} {} ({}) {}</div>", rows)


@admin.register(Deadlines, Commission)
class OnlyRowAdmin(StaffAdmin):
    """Ni mpangilio wa jukwaa: staff wanaona, Admin pekee anabadilisha."""

    def has_add_permission(self, request):
        return request.user.role == Role.ADMIN and not self.model.objects.exists()

    def has_change_permission(self, request, obj=None):
        return request.user.is_active and request.user.role == Role.ADMIN

    def has_delete_permission(self, request, obj=None):
        return False

    def save_model(self, request, row, form, change):
        super().save_model(request, row, form, change)
        values = {name: str(value) for name, value in form.cleaned_data.items()}
        record(request.user, f"{self.opts.model_name}.saved", row, values, request)
