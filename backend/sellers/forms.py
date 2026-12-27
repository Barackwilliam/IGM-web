from django import forms
from django.utils.translation import gettext_lazy as _

from accounts.models import User

from .models import SellerVerification, Shop

INPUT = {"class": "input"}
RADIO = {"class": "mt-0.5 size-5 flex-none accent-brand"}


class SignUpForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ["full_name", "phone", "email", "password"]
        labels = {
            "full_name": _("Your name"),
            "phone": _("Phone number"),
            "email": _("Email"),
            "password": _("Password"),
        }
        widgets = {
            "full_name": forms.TextInput({**INPUT, "autocomplete": "name"}),
            "phone": forms.TextInput(
                {**INPUT, "type": "tel", "autocomplete": "tel", "placeholder": "0712 345 678"}
            ),
            "email": forms.EmailInput({**INPUT, "autocomplete": "email"}),
            "password": forms.PasswordInput({**INPUT, "autocomplete": "new-password"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["email"].required = True


class LocationForm(forms.ModelForm):
    show_exact_location = forms.TypedChoiceField(
        label=_("What can customers see?"),
        choices=[
            (True, _("Exact place: I have a shop they can visit")),
            (False, _("Area only: I sell from home")),
        ],
        coerce=lambda value: value == "True",
        widget=forms.RadioSelect(RADIO),
    )

    class Meta:
        model = Shop
        fields = ["latitude", "longitude", "show_exact_location"]
        widgets = {"latitude": forms.HiddenInput, "longitude": forms.HiddenInput}


class ShopForm(LocationForm):
    class Meta(LocationForm.Meta):
        fields = ["name", "type", "region", *LocationForm.Meta.fields]
        labels = {"name": _("Shop name"), "type": _("How do you sell?"), "region": _("Region")}
        widgets = {
            **LocationForm.Meta.widgets,
            "name": forms.TextInput(INPUT),
            "type": forms.RadioSelect(RADIO),
            "region": forms.Select(INPUT),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["type"].choices = [
            (Shop.Type.RETAIL, _("Retail: one item or more")),
            (Shop.Type.WHOLESALE, _("Wholesale: large quantities")),
        ]


class VerificationForm(forms.Form):
    """Urefu unakaguliwa na `submit_for_review` baada ya kuondoa nafasi na vistari."""

    national_id = forms.CharField(
        label=_("NIDA number"),
        max_length=40,
        widget=forms.TextInput({**INPUT, "inputmode": "numeric", "autocomplete": "off"}),
    )
    tin = forms.CharField(
        label=SellerVerification._meta.get_field("tin").verbose_name,
        max_length=20,
        required=False,
        widget=forms.TextInput({**INPUT, "inputmode": "numeric", "autocomplete": "off"}),
    )
