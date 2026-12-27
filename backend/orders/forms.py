from django import forms
from django.utils.translation import gettext_lazy as _

from delivery.models import Address

from .models import ShopOrder

INPUT = {"class": "input"}


class QuantityForm(forms.Form):
    quantity = forms.IntegerField(min_value=1, max_value=1_000_000)


class CheckoutForm(forms.ModelForm):
    checkout_key = forms.UUIDField(widget=forms.HiddenInput)
    seen_total = forms.DecimalField(widget=forms.HiddenInput, required=False)

    class Meta:
        model = Address
        fields = Address.FIELDS
        labels = {
            "recipient": _("Who receives it?"),
            "phone": _("Phone number"),
            "region": _("Region"),
            "street": _("Area and street"),
            "landmark": _("Near what?"),
        }
        widgets = {
            "recipient": forms.TextInput({**INPUT, "autocomplete": "name"}),
            "phone": forms.TextInput({**INPUT, "type": "tel", "autocomplete": "tel"}),
            "street": forms.TextInput({**INPUT, "autocomplete": "street-address"}),
            "landmark": forms.TextInput(INPUT),
        }

    def __init__(self, *args, rates, **kwargs):
        super().__init__(*args, **kwargs)
        regions = [("", _("Choose a region"))]
        regions += [(rate.region, rate.get_region_display()) for rate in rates]
        self.fields["region"] = forms.ChoiceField(
            label=_("Region"), choices=regions, widget=forms.Select(INPUT)
        )


class SendForm(forms.ModelForm):
    class Meta:
        model = ShopOrder
        fields = ["carrier", "carrier_contact"]
        labels = {
            "carrier": _("Who carries it?"),
            "carrier_contact": _("Their phone or tracking number"),
        }
        widgets = {
            "carrier": forms.TextInput({**INPUT, "placeholder": _("Bus, courier or driver")}),
            "carrier_contact": forms.TextInput(INPUT),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.required = True


class CancelForm(forms.Form):
    reason = forms.ChoiceField(
        label=_("Why can you not send it?"),
        choices=[("", _("Choose a reason")), *ShopOrder.CancelReason.choices],
        widget=forms.Select(INPUT),
    )
