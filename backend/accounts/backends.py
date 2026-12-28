from django.contrib.auth import get_user_model
from django.contrib.auth.backends import ModelBackend
from django.core.exceptions import ValidationError

from .phone import normalize_phone


class PhoneOrEmailBackend(ModelBackend):
    """Login kwa simu au email, kwa password moja."""

    def authenticate(self, request, username=None, password=None, **kwargs):
        user_model = get_user_model()
        identifier = username or kwargs.get(user_model.USERNAME_FIELD)
        if not identifier or password is None:
            return None

        user = find_user(identifier)
        if user is None:
            # Muda uwe ule ule, ili mtu asijue kama akaunti ipo au haipo.
            user_model().set_password(password)
            return None
        if user.check_password(password) and self.user_can_authenticate(user):
            return user
        return None


def find_user(identifier):
    users, identifier = get_user_model().objects, identifier.strip()
    if "@" in identifier:
        return users.filter(email=identifier.lower()).first()
    try:
        return users.filter(phone=normalize_phone(identifier)).first()
    except ValidationError:
        return None
