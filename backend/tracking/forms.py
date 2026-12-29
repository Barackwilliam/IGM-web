from django import forms

from config.places import LATITUDES, LONGITUDES


class PlaceForm(forms.Form):
    latitude = forms.DecimalField(max_digits=9, decimal_places=6, validators=LATITUDES)
    longitude = forms.DecimalField(max_digits=9, decimal_places=6, validators=LONGITUDES)
