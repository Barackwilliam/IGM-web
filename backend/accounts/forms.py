from django import forms
from django.contrib.admin.forms import AdminAuthenticationForm
from django.contrib.auth.forms import (
    AdminUserCreationForm,
    AuthenticationForm,
    PasswordChangeForm,
    UserChangeForm,
)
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


class SignUpForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ["full_name", "phone", "password"]
        labels = {
            "full_name": _("Your name"),
            "phone": _("Phone number"),
            "password": _("Password"),
        }
        widgets = {
            "full_name": forms.TextInput({"class": "input", "autocomplete": "name"}),
            "phone": forms.TextInput(
                {
                    "class": "input",
                    "type": "tel",
                    "autocomplete": "tel",
                    "placeholder": "0712 345 678",
                }
            ),
            "password": forms.PasswordInput({"class": "input", "autocomplete": "new-password"}),
        }


class DetailsForm(forms.ModelForm):
    """Simu haimo: kuibadilisha kunahitaji kuthibitisha namba mpya."""

    class Meta:
        model = User
        fields = ["full_name", "email"]
        labels = {"full_name": _("Your name"), "email": _("Email")}
        widgets = {
            "full_name": forms.TextInput({"class": "input", "autocomplete": "name"}),
            "email": forms.EmailInput({"class": "input", "autocomplete": "email"}),
        }


class PasswordForm(PasswordChangeForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs.pop("autofocus", None)
            field.widget.attrs["class"] = "input"


class UserCreateForm(AdminUserCreationForm):
    class Meta:
        model = User
        fields = ("phone", "full_name", "email", "role")


class UserEditForm(UserChangeForm):
    class Meta:
        model = User
        fields = "__all__"
