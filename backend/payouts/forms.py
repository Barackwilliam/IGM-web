from django import forms
from django.utils.translation import gettext_lazy as _

from accounts.services import is_own_password

from .models import PayoutAccount

INPUT = {"class": "input"}


class AccountForm(forms.ModelForm):
    """Nywila inaombwa ili aliyeshika simu ya muuzaji asielekeze pesa kwake."""

    password = forms.CharField(
        label=_("Your password"),
        widget=forms.PasswordInput({**INPUT, "autocomplete": "current-password"}),
    )

    class Meta:
        model = PayoutAccount
        fields = ["provider", "bank_name", "number", "holder_name"]
        labels = {
            "provider": _("Where should we send your money?"),
            "bank_name": _("Bank name"),
            "number": _("Phone or account number"),
            "holder_name": _("Name on the account"),
        }
        widgets = {
            "provider": forms.Select(INPUT),
            "bank_name": forms.TextInput(INPUT),
            "number": forms.TextInput({**INPUT, "inputmode": "tel", "autocomplete": "off"}),
            "holder_name": forms.TextInput({**INPUT, "autocomplete": "name"}),
        }

    def __init__(self, *args, owner, **kwargs):
        super().__init__(*args, **kwargs)
        self.owner = owner
        self.fields["provider"].choices = PayoutAccount.Provider.choices  # bila chaguo tupu

    def clean_password(self):
        password = self.cleaned_data["password"]
        if not is_own_password(self.owner, password):
            raise forms.ValidationError(_("That is not your password."))
        return password
