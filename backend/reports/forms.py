from django import forms
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from .period import Period

MAX_DAYS = 2 * 366


class PeriodForm(forms.Form):
    first = forms.DateField(label=_("From"), widget=forms.DateInput({"type": "date"}))
    last = forms.DateField(label=_("To"), widget=forms.DateInput({"type": "date"}))

    def clean(self):
        data = super().clean()
        first, last = data.get("first"), data.get("last")
        if not (first and last):
            return data
        last = min(last, timezone.localdate())
        if first > last:
            raise forms.ValidationError(_("The first day must come before the last day."))
        data["period"] = Period(first, last)
        if data["period"].days > MAX_DAYS:
            raise forms.ValidationError(_("Choose two years or less."))
        return data
