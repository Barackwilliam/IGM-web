from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError

from . import limits
from .models import User


def register(*, role, full_name, phone, password, email=None):
    user = User(full_name=full_name, phone=phone, email=email, role=role)
    user.set_password(password)
    user.full_clean()
    check_password_rules(password, user)
    user.save()
    return user


def check_password_rules(password, user):
    try:
        validate_password(password, user)
    except ValidationError as error:
        raise ValidationError({"password": error}) from error


def is_own_password(user, password):
    """Kwa aliyeingia tayari: aliyeshika simu yake asiweze kubahatisha."""
    limits.spend(limits.PASSWORD, user.pk)
    if not user.check_password(password):
        return False
    limits.forgive(limits.PASSWORD, user.pk)
    return True
