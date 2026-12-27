from django.contrib import admin

from accounts.staff_admin import StaffAdmin
from audit.services import record

from .models import DeliveryRate


@admin.register(DeliveryRate)
class DeliveryRateAdmin(StaffAdmin):
    list_display = ["region", "same_region", "other_region"]

    def save_model(self, request, rate, form, change):
        super().save_model(request, rate, form, change)
        prices = {"same": str(rate.same_region), "other": str(rate.other_region)}
        record(request.user, "delivery_rate.saved", rate, prices, request)

    def delete_model(self, request, rate):
        record(request.user, "delivery_rate.deleted", rate, {"region": rate.region}, request)
        super().delete_model(request, rate)

    def delete_queryset(self, request, rates):
        for rate in rates:
            self.delete_model(request, rate)
