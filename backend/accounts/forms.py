from django.contrib.admin.forms import AdminAuthenticationForm
from django.contrib.auth.forms import AdminUserCreationForm, AuthenticationForm, UserChangeForm
from django.utils.translation import gettext_lazy as _

from .models import User


class PhoneOrEmailMixin:
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Django inaweka kikomo cha herufi za simu (16), ambacho kingekata email ndefu.
        username = self.fields["username"]
        username.max_length = 254
        username.widget.attrs["maxlength"] = 254
        username.label = _("Phone or email")


class StaffLoginForm(PhoneOrEmailMixin, AdminAuthenticationForm):
    pass


class LoginForm(PhoneOrEmailMixin, AuthenticationForm):
    error_messages = {
        **AuthenticationForm.error_messages,
        "invalid_login": _("Wrong phone, email or password."),
    }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs["class"] = "input"


class UserCreateForm(AdminUserCreationForm):
    class Meta:
        model = User
        fields = ("phone", "full_name", "email", "role")


class UserEditForm(UserChangeForm):
    class Meta:
        model = User
        fields = "__all__"
