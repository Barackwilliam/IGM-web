"""Safari ya muuzaji: account -> duka -> maombi -> uamuzi wa IGM."""

from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.utils import timezone
from django.utils.translation import gettext as _

from accounts.models import Role, User
from audit.services import record

from .models import SellerVerification, Shop


def register_seller(*, full_name, phone, email, password):
    if not email:
        raise ValidationError({"email": _("Enter your email address.")})

    user = User(full_name=full_name, phone=phone, email=email, role=Role.SELLER)
    user.set_password(password)
    user.full_clean()
    validate_password(password, user)
    user.save()
    return user


@transaction.atomic
def open_shop(owner, *, name, type, region, description=""):
    if owner.is_staff:
        raise PermissionDenied("IGM staff cannot own a shop.")

    shop = Shop(owner=owner, name=name.strip(), type=type, region=region, description=description)
    shop.full_clean()
    shop.save()

    if owner.role == Role.CUSTOMER:
        owner.role = Role.SELLER
        owner.save(update_fields=["role"])
    return shop


@transaction.atomic
def submit_for_review(shop, *, national_id, tin=""):
    shop = _lock(shop, allowed=[Shop.Status.DRAFT, Shop.Status.REJECTED])

    verification = SellerVerification.objects.filter(shop=shop).first()
    verification = verification or SellerVerification(shop=shop)
    verification.national_id = _digits(national_id)
    verification.tin = _digits(tin)
    verification.full_clean()
    verification.save()

    shop.status = Shop.Status.PENDING
    shop.submitted_at = timezone.now()
    shop.rejection_reason = ""
    shop.save()
    record(shop.owner, "shop.submitted", shop)
    return shop


@transaction.atomic
def approve_shop(shop, reviewer):
    _require_staff(reviewer)
    shop = _lock(shop, allowed=[Shop.Status.PENDING])
    shop.status = Shop.Status.APPROVED
    shop.save()
    record(reviewer, "shop.approved", shop)
    return shop


@transaction.atomic
def reject_shop(shop, reviewer, reason):
    _require_staff(reviewer)
    if not reason.strip():
        raise ValidationError(_("Tell the seller why the shop was rejected."))

    shop = _lock(shop, allowed=[Shop.Status.PENDING])
    shop.status = Shop.Status.REJECTED
    shop.rejection_reason = reason.strip()
    shop.save()
    record(reviewer, "shop.rejected", shop, {"reason": shop.rejection_reason})
    return shop


def _lock(shop, allowed):
    """Soma duka upya na ulifunge, ili staff wawili wasiamue kwa wakati mmoja."""
    shop = Shop.objects.select_for_update().get(pk=shop.pk)
    if shop.status not in allowed:
        raise ValidationError(_("This is not possible while the shop is in its current status."))
    return shop


def _require_staff(user):
    if not (user.is_active and user.is_staff):
        raise PermissionDenied("Only IGM staff can review shops.")


def _digits(value):
    return value.replace("-", "").replace(" ", "")
