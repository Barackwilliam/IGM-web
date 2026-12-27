from django import forms
from django.utils.translation import gettext_lazy as _

from .models import Payment


class PayForm(forms.ModelForm):
    class Meta:
        model = Payment
        fields = ["phone"]
        labels = {"phone": _("Mobile money number")}
        widgets = {
            "phone": forms.TextInput({"class": "input", "type": "tel", "autocomplete": "tel"})
        }
