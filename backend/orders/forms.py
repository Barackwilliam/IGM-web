from django import forms
from django.utils.translation import gettext_lazy as _

from catalog.images import prepare_proof
from delivery.models import Address

from .models import ProblemMessage, ShopOrder

INPUT = {"class": "input"}
SHOP_REASONS = [
    choice
    for choice in ShopOrder.CancelReason.choices
    if choice[0] not in (ShopOrder.CancelReason.CUSTOMER, ShopOrder.CancelReason.NOT_SENT)
]


class QuantityForm(forms.Form):
    quantity = forms.IntegerField(min_value=1, max_value=1_000_000)


class CheckoutForm(forms.ModelForm):
    checkout_key = forms.UUIDField(widget=forms.HiddenInput)
    seen_total = forms.DecimalField(widget=forms.HiddenInput, required=False)

    class Meta:
        model = Address
        fields = [*Address.FIELDS, "latitude", "longitude"]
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
            "latitude": forms.HiddenInput,
            "longitude": forms.HiddenInput,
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
        choices=[("", _("Choose a reason")), *SHOP_REASONS],
        widget=forms.Select(INPUT),
    )


class DeliverForm(forms.Form):
    received_by = forms.CharField(
        label=_("Who received it?"), max_length=100, required=False, widget=forms.TextInput(INPUT)
    )
    delivery_photo = forms.FileField(required=False)

    def clean_delivery_photo(self):
        upload = self.cleaned_data["delivery_photo"]
        return prepare_proof(upload) if upload else ""

    def clean(self):
        data = super().clean()
        if not self.errors and not (data["received_by"] or data["delivery_photo"]):
            raise forms.ValidationError(_("Write who received it, or add a photo."))
        return data


class ProblemPhotosInput(forms.FileInput):
    allow_multiple_selected = True


class ProblemPhotosField(forms.FileField):
    """Picha za tatizo, zimesafishwa: hazina GPS ya aliyepiga."""

    widget = ProblemPhotosInput

    def clean(self, uploads, initial=None):
        uploads = [super(ProblemPhotosField, self).clean(upload) for upload in uploads or []]
        if len(uploads) > ProblemMessage.MAX_PHOTOS:
            raise forms.ValidationError(_("You can add up to 3 photos."))
        return [prepare_proof(upload) for upload in uploads]


class AnswerForm(forms.Form):
    text = forms.CharField(
        label=_("Write a message"),
        max_length=1000,
        widget=forms.Textarea({**INPUT, "rows": 3}),
    )
    photos = ProblemPhotosField(required=False)


class ProblemForm(AnswerForm):
    problem = forms.ChoiceField(
        label=_("What is wrong?"),
        choices=[("", _("Choose a problem")), *ShopOrder.Problem.choices],
        widget=forms.Select(INPUT),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["text"].label = _("Tell us what happened")
