from django.contrib import admin

from accounts.staff_admin import StaffAdmin

from .models import Payment


@admin.register(Payment)
class PaymentAdmin(StaffAdmin):
    """Kusoma tu: malipo yanaandikwa na mfumo, hakuna anayeyabadilisha."""

    list_display = ["reference", "phone", "money", "received", "status_badge", "created_at"]
    list_filter = ["status", "provider", "created_at"]
    search_fields = ["reference", "provider_reference", "phone", "order__customer__phone"]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
