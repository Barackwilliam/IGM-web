from django import forms
from django.contrib.admin.forms import AdminAuthenticationForm
from django.contrib.auth.forms import (
    AdminUserCreationForm,
    AuthenticationForm,
    PasswordChangeForm,
    UserChangeForm,
)
from django.utils.translation import gettext_lazy as _

from . import limits
from .backends import find_user
from .models import User
from .phone import normalize_phone
from .services import is_own_password


class PhoneOrEmailMixin:
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Django inaweka kikomo cha herufi za simu (16), ambacho kingekata email ndefu.
        username = self.fields["username"]
        username.max_length = 254
        username.widget.attrs["maxlength"] = 254
        username.label = _("Phone or email")

    def clean(self):
        """Jaribio linahesabiwa kabla ya password kukaguliwa, na linafutwa akifanikiwa."""
        typed = self.cleaned_data.get("username", "").strip().lower()
        user = find_user(typed)
        account = user.pk if user else typed
        network = limits.network_of(self.request)
        here = f"{account} {network}"
        attempts = [
            limits.spend(limits.LOGIN_FROM_NETWORK, network),
            limits.spend(limits.LOGIN_FROM_HERE, here),
            limits.spend(limits.LOGIN_TO_ACCOUNT, account),
        ]
        cleaned = super().clean()
        if self.user_cache:
            limits.forgive(limits.LOGIN_FROM_HERE, here)
            for attempt in attempts:
                if attempt and attempt.pk:
                    attempt.delete()
        return cleaned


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

    def clean_old_password(self):
        password = self.cleaned_data["old_password"]
        if not is_own_password(self.user, password):
            raise forms.ValidationError(self.error_messages["password_incorrect"])
        return password


def _phone_field(label):
    widget = SignUpForm.Meta.widgets["phone"]
    return forms.CharField(label=label, max_length=20, widget=widget)


class PhoneForm(forms.Form):
    phone = _phone_field(_("Phone number"))

    def clean_phone(self):
        return normalize_phone(self.cleaned_data["phone"])


class ChangePhoneForm(PhoneForm):
    """Nywila inaombwa kwa sababu simu ndiyo inayorudisha account."""

    phone = _phone_field(_("New phone number"))
    password = forms.CharField(
        label=_("Your password"),
        widget=forms.PasswordInput({"class": "input", "autocomplete": "current-password"}),
    )

    def __init__(self, *args, user, **kwargs):
        super().__init__(*args, **kwargs)
        self.user = user

    def clean_password(self):
        password = self.cleaned_data["password"]
        if not is_own_password(self.user, password):
            raise forms.ValidationError(_("That is not your password."))
        return password


class CodeForm(forms.Form):
    code = forms.CharField(
        label=_("Code"),
        max_length=6,
        widget=forms.TextInput(
            {"class": "input code", "inputmode": "numeric", "autocomplete": "one-time-code"}
        ),
    )


class StaffCodeForm(forms.Form):
    """Ina nafasi ya code ya app (6) na ya akiba (10)."""

    code = forms.CharField(
        label=_("Code"),
        max_length=12,
        widget=forms.TextInput(
            {
                "class": "input text-xl font-semibold tracking-widest",
                "inputmode": "numeric",
                "autocomplete": "one-time-code",
            }
        ),
    )


class NewPasswordForm(CodeForm):
    password = forms.CharField(
        label=_("New password"),
        widget=forms.PasswordInput({"class": "input", "autocomplete": "new-password"}),
    )


class UserCreateForm(AdminUserCreationForm):
    class Meta:
        model = User
        fields = ("phone", "full_name", "email", "role")


class UserEditForm(UserChangeForm):
    class Meta:
        model = User
        fields = "__all__"
