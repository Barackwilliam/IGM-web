from django.contrib import admin
from django.utils.html import format_html
from django.utils.translation import gettext_lazy as _

from approval.admin import ReviewAdmin

from .models import Shop


@admin.register(Shop)
class ShopAdmin(ReviewAdmin):
    list_display = ["name", "owner", "type", "region", "status_badge", "submitted_at"]
    list_filter = ["status", "type", "region"]
    search_fields = ["name", "owner__full_name", "owner__phone"]
    list_select_related = ["owner"]
    details = [
        "name", "owner", "phone", "email", "type", "region", "description",
        "map", "show_exact_location", "national_id", "tin",
    ]  # fmt: skip

    @admin.display(description=_("phone"))
    def phone(self, shop):
        return shop.owner.phone

    @admin.display(description=_("email"))
    def email(self, shop):
        return shop.owner.email

    @admin.display(description=_("location"))
    def map(self, shop):
        if not shop.is_on_map:
            return None
        url = "https://www.openstreetmap.org/?mlat={}&mlon={}#map=17/{}/{}"
        pin = (shop.latitude, shop.longitude)
        return format_html(
            '<a href="{}" target="_blank" rel="noopener">{}, {}</a>', url.format(*pin, *pin), *pin
        )

    @admin.display(description=_("national ID (NIDA)"))
    def national_id(self, shop):
        return shop.verification.national_id if hasattr(shop, "verification") else None

    @admin.display(description=_("TIN"))
    def tin(self, shop):
        return shop.verification.tin if hasattr(shop, "verification") else None
