from django.contrib import admin
from django.utils.html import format_html
from django.utils.translation import gettext_lazy as _


class StaffAdmin(admin.ModelAdmin):
    """Ukurasa wa admin unaofunguliwa kwa role (staff au admin), sio ruhusa za Django."""

    @admin.display(description=_("status"), ordering="status")
    def status_badge(self, row):
        label = row.get_status_display()
        return format_html('<span class="badge badge-{}">{}</span>', row.status, label)

    @admin.display(description=_("amount"), ordering="amount")
    def money(self, row):
        return f"TSh {row.amount:,.0f}"

    def _is_staff(self, request):
        return request.user.is_active and request.user.is_staff

    def has_module_permission(self, request):
        return self._is_staff(request)

    def has_view_permission(self, request, obj=None):
        return self._is_staff(request)

    def has_add_permission(self, request):
        return self._is_staff(request)

    def has_change_permission(self, request, obj=None):
        return self._is_staff(request)

    def has_delete_permission(self, request, obj=None):
        return self._is_staff(request)
