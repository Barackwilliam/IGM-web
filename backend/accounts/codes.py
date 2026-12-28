"""Code za SMS: kuthibitisha simu na kurudisha password iliyosahaulika."""

import secrets
from datetime import timedelta

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone
from django.utils.crypto import constant_time_compare, salted_hmac
from django.utils.translation import gettext as _

from audit.services import record
from notifications.sms import NotSent, get_sender

from . import limits
from .models import PhoneCode, Role, User
from .services import check_password_rules

VALID_FOR = timedelta(minutes=10)
MAX_TRIES = 5
Purpose = PhoneCode.Purpose


def send_verification_code(user, phone=None, request=None):
    """`phone` mpya inakuwa ya user akiithibitisha tu; hadi hapo anaingia kwa ya zamani."""
    phone = phone or user.phone
    _check_free(phone, user)
    limits.spend(limits.CODES_BY_USER, user.pk)
    _spend_sms(phone, request)
    return _send(user, phone, Purpose.VERIFY)


def send_reset_code(phone, request=None):
    """None = hakuna account ya kurudisha; ukurasa hausemi hivyo."""
    _spend_sms(phone, request)
    user = _can_reset().filter(phone=phone).first()
    return _send(user, phone, Purpose.RESET) if user else None


def waiting_code(user):
    """Code ya kuthibitisha simu ambayo bado inaweza kutumika."""
    return _usable(user, Purpose.VERIFY).first()


def confirm_phone(user, code, request=None):
    with transaction.atomic():
        used = _use(user, Purpose.VERIFY, code)
        if used:
            _check_free(used.phone, user)
            changed = used.phone != user.phone
            user.phone, user.phone_verified_at = used.phone, timezone.now()
            user.save(update_fields=["phone", "phone_verified_at"])
            action = "user.phone_changed" if changed else "user.phone_verified"
            record(user, action, user, request=request)
    if not used:
        raise _wrong_code()


def reset_password(phone, code, password, request=None):
    user = _can_reset().filter(phone=phone).first()
    if user:
        check_password_rules(password, user)  # kabla ya code, ili isipotee
    with transaction.atomic():
        used = user and _use(user, Purpose.RESET, code)
        if used:
            user.set_password(password)
            user.phone_verified_at = user.phone_verified_at or timezone.now()
            user.save(update_fields=["password", "phone_verified_at"])
            record(user, "user.password_forgotten", user, request=request)
    if not used:
        raise _wrong_code()
    return user


def require_verified_phone(user):
    if not user.phone_verified_at:
        raise ValidationError(_("Confirm your phone number first."), code="phone_not_verified")


def _can_reset():
    """Password ya staff inabadilishwa na Admin, sio kwa SMS inayoweza kuibwa."""
    return User.objects.filter(is_active=True).exclude(role__in=[Role.STAFF, Role.ADMIN])


def _check_free(phone, user):
    if User.objects.filter(phone=phone).exclude(pk=user.pk).exists():
        raise ValidationError(_("This phone number is already in use."))


def _spend_sms(phone, request):
    limits.spend(limits.CODES_FROM_NETWORK, limits.network_of(request))
    limits.spend(limits.CODE_AGAIN, phone)
    limits.spend(limits.CODES_TO_PHONE, phone)


def _send(user, phone, purpose):
    code = f"{secrets.randbelow(10**6):06}"
    row = PhoneCode(user=user, phone=phone, purpose=purpose)
    row.code_hash = _hash(row, code)
    row.save()
    text = _("%(code)s is your IGM code. Never share it, not even with IGM.") % {"code": code}
    try:
        get_sender().send(phone, text)
    except NotSent as error:
        row.delete()
        raise ValidationError(_("We could not send the SMS. Try again later.")) from error
    return code


def _usable(user, purpose):
    """Code ya mwisho tu; zilizotangulia hazifanyi kazi tena."""
    last = PhoneCode.objects.filter(user=user, purpose=purpose).order_by("-pk").values("pk")[:1]
    return PhoneCode.objects.filter(
        pk=last,
        used_at=None,
        tries__lt=MAX_TRIES,
        created_at__gt=timezone.now() - VALID_FOR,
    )


def _use(user, purpose, code):
    """Kosa linahesabiwa pia, kwa hiyo mwitaji atoe error baada ya transaction."""
    row = _usable(user, purpose).select_for_update().first()
    if not row:
        return None
    row.tries += 1
    is_right = constant_time_compare(row.code_hash, _hash(row, code))
    if is_right:
        row.used_at = timezone.now()
    row.save(update_fields=["tries", "used_at"])
    return row if is_right else None


def _hash(row, code):
    value = f"{row.user_id}:{row.purpose}:{row.phone}:{code}"
    return salted_hmac("accounts.PhoneCode", value, algorithm="sha256").hexdigest()


def _wrong_code():
    return ValidationError({"code": _("This code is wrong or has expired.")})
