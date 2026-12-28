from django.contrib.auth.base_user import AbstractBaseUser, BaseUserManager
from django.contrib.auth.models import PermissionsMixin
from django.db import models
from django.db.models.functions import Lower
from django.utils import timezone
from django.utils.crypto import get_random_string
from django.utils.translation import gettext_lazy as _

from .phone import PhoneField, normalize_phone


def new_seed():
    return get_random_string(40)


class Role(models.TextChoices):
    CUSTOMER = "customer", _("Customer")
    SELLER = "seller", _("Seller")
    STAFF = "staff", _("IGM staff")
    ADMIN = "admin", _("Administrator")


class UserManager(BaseUserManager):
    use_in_migrations = True

    def create_user(self, phone, password=None, **fields):
        user = self.model(phone=normalize_phone(phone), **fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, phone, password=None, **fields):
        fields["role"] = Role.ADMIN
        return self.create_user(phone, password, **fields)

    def get_by_natural_key(self, phone):
        return self.get(phone=normalize_phone(phone))


class User(AbstractBaseUser, PermissionsMixin):
    """Mtumiaji yeyote wa IGM. Simu ndiyo utambulisho mkuu; email ni hiari."""

    phone = PhoneField(
        _("phone"),
        max_length=16,
        unique=True,
        error_messages={"unique": _("This phone number is already in use.")},
    )
    email = models.EmailField(_("email"), null=True, blank=True)  # noqa: DJ001 (unique ikiwepo)
    full_name = models.CharField(_("full name"), max_length=150)
    role = models.CharField(_("role"), max_length=16, choices=Role, default=Role.CUSTOMER)
    is_active = models.BooleanField(_("active"), default=True)
    phone_verified_at = models.DateTimeField(_("phone verified at"), null=True, blank=True)
    date_joined = models.DateTimeField(_("date joined"), default=timezone.now, editable=False)

    objects = UserManager()

    USERNAME_FIELD = "phone"
    EMAIL_FIELD = "email"
    REQUIRED_FIELDS = ["full_name"]

    class Meta:
        verbose_name = _("user")
        verbose_name_plural = _("users")
        constraints = [
            models.UniqueConstraint(
                Lower("email"),
                name="user_email_unique_ci",
                violation_error_message=_("This email is already in use."),
            ),
            models.CheckConstraint(
                condition=models.Q(role__in=Role.values), name="user_role_valid"
            ),
            # Role ndiyo chanzo kimoja cha ukweli: superuser aliyejificha hawezi kuwepo.
            models.CheckConstraint(
                condition=models.Q(role=Role.ADMIN, is_superuser=True)
                | (~models.Q(role=Role.ADMIN) & models.Q(is_superuser=False)),
                name="user_superuser_iff_admin",
            ),
        ]

    def __str__(self):
        return self.full_name or self.phone

    def _sync(self):
        self.email = (self.email or "").strip().lower() or None
        self.is_superuser = self.role == Role.ADMIN

    def clean(self):
        # Sio super().clean(): ile inageuza simu na email kwa namna ya username.
        self._sync()

    def save(self, *args, **kwargs):
        self._sync()
        update_fields = kwargs.get("update_fields")
        if update_fields is not None and "role" in update_fields:
            kwargs["update_fields"] = {*update_fields, "is_superuser"}
        super().save(*args, **kwargs)

    @property
    def is_staff(self):
        """Anaruhusiwa kuingia kwenye Django admin."""
        return self.role in (Role.STAFF, Role.ADMIN)

    def get_full_name(self):
        return self.full_name

    def get_short_name(self):
        return self.full_name.split(" ")[0]


class Attempt(models.Model):
    """Jaribio moja la kitu chenye kikomo (limits.py). Key haionyeshi simu wala IP."""

    key = models.CharField(max_length=64)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        indexes = [models.Index(fields=["key", "created_at"], name="attempt_key_idx")]

    def __str__(self):
        return self.key


class PhoneCode(models.Model):
    """Code iliyotumwa kwa SMS. Code yenyewe haihifadhiwi, hash yake tu."""

    class Purpose(models.TextChoices):
        VERIFY = "verify", _("Confirm phone")
        RESET = "reset", _("Reset password")

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="phone_codes")
    phone = PhoneField(max_length=16)
    purpose = models.CharField(max_length=8, choices=Purpose)
    code_hash = models.CharField(max_length=64)
    tries = models.PositiveSmallIntegerField(default=0)
    created_at = models.DateTimeField(default=timezone.now)
    used_at = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return f"{self.purpose} {self.phone}"


class TwoStep(models.Model):
    """App ya staff inayotoa code za login. Bila `confirmed_at` bado haijaunganishwa."""

    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="two_step")
    seed = models.CharField(max_length=64, default=new_seed)
    last_step = models.BigIntegerField(default=0)
    confirmed_at = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return str(self.user)


class BackupCode(models.Model):
    """Inatumika mara moja, staff akiwa hana simu yake."""

    device = models.ForeignKey(TwoStep, on_delete=models.CASCADE, related_name="backup_codes")
    code_hash = models.CharField(max_length=64)
    used_at = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return str(self.device)
