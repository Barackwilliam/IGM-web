"""Hatua ya pili ya login ya staff: code ya app kama Google Authenticator (RFC 6238)."""

import base64
import hashlib
import hmac
import secrets
import time
from urllib.parse import quote, urlencode

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone
from django.utils.crypto import constant_time_compare, salted_hmac
from django.utils.translation import gettext as _

from audit.services import record

from . import limits
from .models import BackupCode, TwoStep

SECONDS = 30
BACKUP_CODES = 10
SESSION_KEY = "two_step"
SESSION_AGE = 60 * 60 * 12  # staff wanaingia upya kila siku


def is_missing(request):
    """Je, huyu ni staff ambaye hajamaliza hatua ya pili kwenye session hii?"""
    if not settings.STAFF_TWO_STEP or not request.user.is_staff:
        return False
    passed = TwoStep.objects.filter(
        user=request.user, pk=request.session.get(SESSION_KEY), confirmed_at__isnull=False
    )
    return not passed.exists()


def remember(request, device):
    request.session.cycle_key()
    request.session[SESSION_KEY] = device.pk
    request.session.set_expiry(SESSION_AGE)


def secret_of(device):
    """Siri haiko kwenye database: inatokana na `seed` pamoja na SECRET_KEY."""
    digest = salted_hmac("accounts.TwoStep", device.seed, algorithm="sha256").digest()
    return digest[:20]


def readable_secret(device):
    return base64.b32encode(secret_of(device)).decode()


def setup_link(device):
    """Kilichomo kwenye QR code."""
    label = quote(f"IGM:{device.user.phone}")
    query = urlencode({"secret": readable_secret(device), "issuer": "IGM"})
    return f"otpauth://totp/{label}?{query}"


def turn_on(device, code, request=None):
    """Rudisha backup codes; zinaonyeshwa mara hii tu."""
    limits.spend(limits.TWO_STEP, device.user_id)
    with transaction.atomic():
        if not _use_app_code(device, code):
            raise _wrong_code()
        device.confirmed_at = timezone.now()
        device.save(update_fields=["confirmed_at"])
        record(device.user, "user.two_step_on", device.user, request=request)
        codes = [f"{secrets.randbelow(10**10):010}" for _number in range(BACKUP_CODES)]
        BackupCode.objects.bulk_create(
            BackupCode(device=device, code_hash=_hash(device, code)) for code in codes
        )
    limits.forgive(limits.TWO_STEP, device.user_id)
    return codes


def check(device, code, request=None):
    limits.spend(limits.TWO_STEP, device.user_id)
    code = code.replace(" ", "")
    if not _use_app_code(device, code) and not _use_backup_code(device, code, request):
        raise _wrong_code()
    limits.forgive(limits.TWO_STEP, device.user_id)


def turn_off(user, actor=None, request=None):
    """Kwa staff aliyepoteza simu na backup codes: ataanza upya akiingia."""
    with transaction.atomic():
        TwoStep.objects.filter(user=user).delete()
        record(actor, "user.two_step_removed", user, request=request)


def app_code(device, step):
    digest = hmac.digest(secret_of(device), step.to_bytes(8, "big"), hashlib.sha1)
    start = digest[-1] & 0x0F
    number = int.from_bytes(digest[start : start + 4], "big") & 0x7FFFFFFF
    return f"{number % 10**6:06}"


def current_step():
    return int(time.time()) // SECONDS


def _use_app_code(device, code):
    """Saa ya simu inaweza kupishana kwa sekunde 30. Code moja haitumiki mara mbili."""
    now = current_step()
    for step in (now, now - 1, now + 1):
        if constant_time_compare(app_code(device, step), code):
            unused = TwoStep.objects.filter(pk=device.pk, last_step__lt=step)
            return bool(unused.update(last_step=step))
    return False


@transaction.atomic
def _use_backup_code(device, code, request):
    unused = device.backup_codes.filter(code_hash=_hash(device, code), used_at=None)
    if not unused.update(used_at=timezone.now()):
        return False
    left = device.backup_codes.filter(used_at=None).count()
    record(device.user, "user.backup_code_used", device.user, {"left": left}, request=request)
    return True


def _hash(device, code):
    value = f"{device.seed}:{code}"
    return salted_hmac("accounts.BackupCode", value, algorithm="sha256").hexdigest()


def _wrong_code():
    return ValidationError({"code": _("This code is wrong. Check the time on your phone.")})
