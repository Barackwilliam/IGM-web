from django.contrib import admin

from accounts.staff_admin import StaffAdmin
from approval.admin import ReviewAdmin

from .models import Category, Product, ProductVariant


@admin.register(Category)
class CategoryAdmin(StaffAdmin):
    list_display = ["__str__", "name_en", "name_sw"]
    list_select_related = ["parent"]
    search_fields = ["name_en", "name_sw"]


class VariantInline(admin.TabularInline):
    model = ProductVariant
    fields = readonly_fields = ["size", "color", "price", "stock"]
    can_delete = False

    def has_view_permission(self, request, obj=None):
        return True

    def has_add_permission(self, request, obj=None):
        return False

    def has_change_permission(self, request, obj=None):
        return False


@admin.register(Product)
class ProductAdmin(ReviewAdmin):
    list_display = ["name", "shop", "category", "status", "submitted_at"]
    list_filter = ["status", "shop__type"]
    search_fields = ["name", "shop__name"]
    list_select_related = ["shop", "category__parent"]
    details = ["name", "shop", "category", "description", "min_order_quantity"]
    inlines = [VariantInline]
