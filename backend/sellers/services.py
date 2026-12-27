"""Safari ya muuzaji: account -> duka -> maombi. Uamuzi wa IGM uko approval/services.py."""

from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.utils.translation import gettext as _

from accounts.models import Role, User
from approval.services import submit

from .models import SellerVerification, Shop


def register_seller(*, full_name, phone, email, password):
    if not email:
        raise ValidationError({"email": _("Enter your email address.")})

    user = User(full_name=full_name, phone=phone, email=email, role=Role.SELLER)
    user.set_password(password)
    user.full_clean()
    try:
        validate_password(password, user)
    except ValidationError as error:
        raise ValidationError({"password": error}) from error
    user.save()
    return user


@transaction.atomic
def open_shop(
    owner,
    *,
    name,
    type,
    region,
    description="",
    latitude=None,
    longitude=None,
    show_exact_location=False,
):
    if owner.is_staff:
        raise PermissionDenied("IGM staff cannot own a shop.")

    shop = Shop(
        owner=owner,
        name=name.strip(),
        type=type,
        region=region,
        description=description,
        latitude=latitude,
        longitude=longitude,
        show_exact_location=show_exact_location,
    )
    shop.full_clean()
    shop.save()

    if owner.role == Role.CUSTOMER:
        owner.role = Role.SELLER
        owner.save(update_fields=["role"])
    return shop


def set_location(shop, *, latitude, longitude, show_exact_location):
    shop.latitude = latitude
    shop.longitude = longitude
    shop.show_exact_location = show_exact_location
    shop.full_clean()
    shop.save(update_fields=["latitude", "longitude", "show_exact_location"])


@transaction.atomic
def submit_for_review(shop, *, national_id, tin=""):
    verification = SellerVerification.objects.filter(shop=shop).first()
    verification = verification or SellerVerification(shop=shop)
    verification.national_id = _digits(national_id)
    verification.tin = _digits(tin)
    verification.full_clean()
    verification.save()
    return submit(shop, actor=shop.owner)


def _digits(value):
    return value.replace("-", "").replace(" ", "")
