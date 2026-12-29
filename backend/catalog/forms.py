from decimal import Decimal

from django import forms
from django.urls import reverse_lazy
from django.utils.translation import gettext_lazy as _

from sellers.models import Shop
from sellers.regions import Region

from .models import Category, Product, ProductVariant
from .templatetags.money import tsh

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
        widget=forms.Textarea({"class": "input", "rows": 5}),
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
        widget=forms.CheckboxInput({"class": "size-6 flex-none accent-brand"}),
    )


class PriceStockForm(forms.Form):
    price = PriceField(label=_("Price (TSh)"))
    stock = forms.IntegerField(label=_("How many?"), min_value=0, widget=forms.TextInput(NUMBER))


class ExistingOptionForm(PriceStockForm):
    seen_stock = forms.IntegerField(min_value=0, required=False, widget=forms.HiddenInput)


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


class SearchForm(forms.Form):
    """Utafutaji wa mteja. Kichujio chenye thamani isiyojulikana kinapuuzwa."""

    CHIP = {"class": "chip"}
    SORTS = {
        "new": ["-id"],
        "cheap": ["lowest_price", "-id"],
        "expensive": ["-highest_price", "-id"],
    }
    MAX_PRICES = [20_000, 50_000, 100_000, 500_000]

    q = forms.CharField(
        required=False,
        max_length=100,
        widget=forms.TextInput(
            attrs={
                "type": "search",
                "class": "input search-input",
                "form": "filters",
                "enterkeyhint": "search",
                "data-results": reverse_lazy("store:search"),
                "data-recent": _("Your last searches"),
                "placeholder": _("What are you looking for?"),
                "aria-label": _("What are you looking for?"),
            }
        ),
    )
    region = forms.ChoiceField(
        required=False,
        choices=[("", _("Every region")), *Region.choices],
        widget=forms.Select(attrs={**CHIP, "aria-label": _("Region")}),
    )
    category = forms.ModelChoiceField(
        Category.objects.none(),
        required=False,
        empty_label=_("Every category"),
        widget=forms.Select(attrs={**CHIP, "aria-label": _("Category")}),
    )
    max_price = forms.TypedChoiceField(
        required=False,
        coerce=int,
        empty_value=None,
        widget=forms.Select(attrs={**CHIP, "aria-label": _("Price")}),
    )
    type = forms.ChoiceField(
        required=False,
        choices=[("", _("Retail and wholesale")), *Shop.Type.choices],
        widget=forms.Select(attrs={**CHIP, "aria-label": _("Shop type")}),
    )
    sort = forms.ChoiceField(
        required=False,
        choices=[
            ("", _("Best match")),
            ("new", _("Newest first")),
            ("cheap", _("Lowest price first")),
            ("expensive", _("Highest price first")),
        ],
        widget=forms.Select(attrs={**CHIP, "form": "filters", "aria-label": _("Sort by")}),
    )
    shop = forms.ModelChoiceField(
        Shop.objects.filter(status=Shop.Status.APPROVED, owner__is_active=True),
        required=False,
        widget=forms.HiddenInput,
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["category"].queryset = Category.objects.groups_with_products()
        self.fields["max_price"].choices = [
            ("", _("Any price")),
            *((price, _("Up to %(price)s") % {"price": tsh(price)}) for price in self.MAX_PRICES),
        ]
        self.full_clean()

    @property
    def chosen_shop(self):
        return self.cleaned_data.get("shop")

    @property
    def has_choices(self):
        return any(self.cleaned_data.values())

    def results(self, text=None):
        """`text` ni maneno yaliyosahihishwa, kama aliyoandika mteja hayakupata kitu."""
        chosen = self.cleaned_data
        text = chosen.get("q", "") if text is None else text
        products = Product.objects.visible().search(text)
        if chosen.get("region"):
            products = products.filter(shop__region=chosen["region"])
        if chosen.get("category"):
            products = products.in_category(chosen["category"])
        if chosen.get("max_price"):
            affordable = ProductVariant.objects.filter(price__lte=chosen["max_price"])
            products = products.filter(pk__in=affordable.values("product"))
        if chosen.get("type"):
            products = products.filter(shop__type=chosen["type"])
        if chosen.get("shop"):
            products = products.filter(shop=chosen["shop"])
        if chosen.get("sort"):
            return products.for_cards().order_by(*self.SORTS[chosen["sort"]])
        return products.best_match_first(text) if text else products.for_cards()
