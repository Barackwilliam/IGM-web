from django.contrib import admin
from django.utils.html import format_html
from django.utils.translation import gettext_lazy as _

from accounts.staff_admin import StaffAdmin
from approval.admin import ReviewAdmin

from .models import Category, Product, ProductImage, ProductVariant


@admin.register(Category)
class CategoryAdmin(StaffAdmin):
    list_display = ["__str__", "name_en", "name_sw"]
    list_select_related = ["parent"]
    search_fields = ["name_en", "name_sw"]


class ReadOnlyInline(admin.TabularInline):
    can_delete = False

    def has_view_permission(self, request, obj=None):
        return True

    def has_add_permission(self, request, obj=None):
        return False

    def has_change_permission(self, request, obj=None):
        return False


class VariantInline(ReadOnlyInline):
    model = ProductVariant
    fields = readonly_fields = ["size", "color", "price", "stock"]


class ImageInline(ReadOnlyInline):
    model = ProductImage
    fields = readonly_fields = ["position", "preview"]

    @admin.display(description=_("photo"))
    def preview(self, image):
        return format_html(
            '<a href="{}" target="_blank"><img src="{}" height="160" alt=""></a>',
            image.image.url,
            image.thumbnail.url,
        )


@admin.register(Product)
class ProductAdmin(ReviewAdmin):
    list_display = ["name", "shop", "category", "status_badge", "submitted_at"]
    list_filter = ["status", "shop__type"]
    search_fields = ["name", "shop__name"]
    list_select_related = ["shop", "category__parent"]
    details = ["name", "shop", "category", "description", "min_order_quantity"]
    inlines = [ImageInline, VariantInline]
