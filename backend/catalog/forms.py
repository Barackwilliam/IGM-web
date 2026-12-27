from decimal import Decimal

from django import forms
from django.utils.translation import gettext_lazy as _

from sellers.models import Shop

from .models import Category

INPUT = {"class": "input"}
NUMBER = {**INPUT, "inputmode": "numeric", "autocomplete": "off"}


class PriceField(forms.DecimalField):
    """Inakubali 350,000. Shilingi haina senti, kwa hiyo 15.000 inakataliwa badala ya kuwa 15."""

    def __init__(self, **kwargs):
        super().__init__(
            min_value=1, max_digits=10, decimal_places=0, widget=forms.TextInput(NUMBER), **kwargs
        )

    def to_python(self, value):
        value = str(value or "").replace(",", "").replace(" ", "")
        if "." in value:
            raise forms.ValidationError(_("Write the full price, for example 15,000."))
        return super().to_python(value)

    def prepare_value(self, value):
        return f"{value:,.0f}" if isinstance(value, Decimal) else value


class DetailsForm(forms.Form):
    name = forms.CharField(label=_("Product name"), max_length=120, widget=forms.TextInput(INPUT))
    description = forms.CharField(
        label=_("Description"),
        max_length=5000,
        widget=forms.Textarea({"class": "input py-3", "rows": 5}),
    )
    category = forms.ModelChoiceField(
        label=_("Category"),
        queryset=Category.objects.leaves(),
        empty_label=_("Choose a category"),
        widget=forms.Select(INPUT),
    )


class MinOrderForm(forms.Form):
    """Duka la rejareja halina kiwango cha chini, kwa hiyo field haionekani."""

    min_order_quantity = forms.IntegerField(
        label=_("Smallest order"), min_value=2, widget=forms.TextInput(NUMBER)
    )

    def __init__(self, *args, shop, **kwargs):
        super().__init__(*args, **kwargs)
        if shop.type == Shop.Type.RETAIL:
            del self.fields["min_order_quantity"]


class ProductForm(MinOrderForm, DetailsForm):
    checked = forms.BooleanField(
        label=_("I have checked this and it describes my product."),
        widget=forms.CheckboxInput({"class": "mt-0.5 size-5.5 flex-none accent-brand"}),
    )


class PriceStockForm(forms.Form):
    price = PriceField(label=_("Price (TSh)"))
    stock = forms.IntegerField(label=_("How many?"), min_value=0, widget=forms.TextInput(NUMBER))


class OptionForm(PriceStockForm):
    size = forms.CharField(
        label=_("Size"), max_length=30, required=False, widget=forms.TextInput(INPUT)
    )
    color = forms.CharField(
        label=_("Colour"), max_length=30, required=False, widget=forms.TextInput(INPUT)
    )


OptionFormSet = forms.formset_factory(
    OptionForm, extra=0, min_num=1, max_num=50, validate_min=True, validate_max=True
)
