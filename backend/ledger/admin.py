from django.contrib import admin

from accounts.staff_admin import StaffAdmin

from .models import Account, Entry
from .services import balances


@admin.register(Entry)
class EntryAdmin(StaffAdmin):
    """Kusoma tu: mistari inaandikwa na mfumo pale pesa inapohama."""

    list_display = ["created_at", "source", "reason", "from_account", "to_account", "amount"]
    list_filter = ["reason", "to_account", "created_at"]
    list_select_related = ["shop_order__order", "shop_order__shop", "payment"]
    search_fields = ["shop_order__order__number", "shop_order__shop__name", "payment__reference"]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def changelist_view(self, request, extra_context=None):
        money = balances(Entry.objects.all())
        # Iliyotoka kwa wateja, ukitoa iliyoshatumwa kwa maduka.
        at_provider = -money.pop(Account.CUSTOMER) - money.pop(Account.SHOP)
        context = {
            "balances": [(account.label, amount) for account, amount in money.items()],
            "at_provider": at_provider,
        }
        return super().changelist_view(request, {**context, **(extra_context or {})})

    @admin.display(description=Entry._meta.get_field("shop_order").verbose_name)
    def source(self, entry):
        return entry.shop_order or entry.payment
