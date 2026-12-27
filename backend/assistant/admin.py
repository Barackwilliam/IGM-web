from django.contrib import admin

from accounts.staff_admin import StaffAdmin

from .models import AiRequest


@admin.register(AiRequest)
class AiRequestAdmin(StaffAdmin):
    list_display = ["created_at", "shop", "input_tokens", "output_tokens"]
    list_select_related = ["shop"]
    search_fields = ["shop__name"]
    date_hierarchy = "created_at"
    ordering = ["-created_at"]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
