from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as DjangoUserAdmin
from django.db import transaction
from django.utils.translation import gettext_lazy as _

from audit.services import record

from .forms import UserCreateForm, UserEditForm
from .models import Role, User

SENSITIVE_FIELDS = {"role", "is_active", "phone", "email", "groups", "user_permissions"}


@admin.register(User)
class UserAdmin(DjangoUserAdmin):
    form = UserEditForm
    add_form = UserCreateForm
    ordering = ("-date_joined",)
    list_display = ("full_name", "phone", "email", "role", "is_active", "date_joined")
    list_filter = ("role", "is_active")
    search_fields = ("full_name", "phone", "email")
    readonly_fields = ("last_login", "date_joined", "phone_verified_at")
    fieldsets = (
        (None, {"fields": ("phone", "password")}),
        (_("Personal info"), {"fields": ("full_name", "email", "phone_verified_at")}),
        (_("Permissions"), {"fields": ("role", "is_active", "groups", "user_permissions")}),
        (_("Dates"), {"fields": ("last_login", "date_joined")}),
    )
    add_fieldsets = (
        (
            None,
            {
                "fields": (
                    "phone",
                    "full_name",
                    "email",
                    "role",
                    "usable_password",
                    "password1",
                    "password2",
                )
            },
        ),
    )

    # Staff wanaweza kuona watumiaji (wakipewa ruhusa), lakini Admin pekee ndiye
    # anayebadilisha akaunti, role au password. Vinginevyo staff angeweza kujipandisha.
    def has_add_permission(self, request):
        return request.user.is_active and request.user.role == Role.ADMIN

    def has_change_permission(self, request, obj=None):
        return request.user.is_active and request.user.role == Role.ADMIN

    # Akaunti hazifutwi: zinazimwa, ili historia ya orders na malipo ibaki.
    def has_delete_permission(self, request, obj=None):
        return False

    def save_related(self, request, form, formsets, change):
        super().save_related(request, form, formsets, change)
        user = form.instance
        if not change:
            record(request.user, "user.created", user, {"role": user.role}, request=request)
            return
        changed = SENSITIVE_FIELDS.intersection(form.changed_data)
        if changed:
            data = {"fields": sorted(changed)}
            if "role" in changed:
                data["role"] = {"from": form.initial["role"], "to": user.role}
            if "is_active" in changed:
                data["is_active"] = user.is_active
            record(request.user, "user.updated", user, data, request=request)

    @transaction.atomic
    def user_change_password(self, request, id, form_url=""):
        response = super().user_change_password(request, id, form_url)
        if request.method == "POST" and response.status_code == 302:
            user = self.get_object(request, id)
            record(request.user, "user.password_reset", user, request=request)
        return response
