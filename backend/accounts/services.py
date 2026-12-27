from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError

from .models import User


def register(*, role, full_name, phone, password, email=None):
    user = User(full_name=full_name, phone=phone, email=email, role=role)
    user.set_password(password)
    user.full_clean()
    try:
        validate_password(password, user)
    except ValidationError as error:
        raise ValidationError({"password": error}) from error
    user.save()
    return user
