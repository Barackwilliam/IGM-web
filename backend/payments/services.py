"""Kulipa order. Pesa inahesabika imeingia pale tu provider anapothibitisha tukimuuliza sisi."""

import logging
from datetime import timedelta

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone
from django.utils.translation import gettext as _

from ledger.services import receive_unexpected
from orders.services import hold_for_payment, mark_paid
from refunds.requests import for_unexpected

from .models import Payment
from .provider import NoAnswer, Refused, get_provider

Status = Payment.Status
logger = logging.getLogger(__name__)

MAX_ATTEMPTS = 5  # kila jaribio linamtumia mtu ombi kwenye simu
ANSWER_WITHIN = timedelta(minutes=2)  # baada ya hapo mteja anaruhusiwa kujaribu tena


def start_payment(order, phone):
    provider = get_provider()
    payment, is_new = _new_attempt(order, phone, provider)
    if not is_new:
        return payment
    try:
        provider.start(payment)
    except Refused:
        _fail(payment, Payment.Failure.OTHER)
    except NoAnswer:
        logger.warning("Payment %s: no answer when starting", payment)
    return payment


def check_payment(payment):
    """Muulize provider, kisha andika jibu. Ni salama kuiita mara nyingi."""
    if payment.status in (Status.PAID, Status.REVIEW):
        return payment
    try:
        result = get_provider().check(payment)
    except NoAnswer:
        logger.warning("Payment %s: no answer when checking", payment)
        return payment
    if result.status == Status.PAID:
        return _receive(payment, result)
    if result.status == Status.FAILED:
        return _fail(payment, result.failure)
    return payment


def check_waiting_payments():
    """Za wateja waliofunga ukurasa kabla ya jibu kufika."""
    waiting = list(Payment.objects.filter(status=Status.WAITING))
    return sum(check_payment(payment).status != Status.WAITING for payment in waiting)


def is_slow(payment):
    return timezone.now() > payment.created_at + ANSWER_WITHIN


@transaction.atomic
def _new_attempt(order, phone, provider):
    """Rudisha (payment, is_new). Kubonyeza mara mbili kunarudisha jaribio lililopo."""
    hold_for_payment(order)
    last = order.payments.first()
    if last and last.status == Status.WAITING and not is_slow(last):
        return last, False
    attempt = order.payments.count() + 1
    if attempt > MAX_ATTEMPTS:
        raise ValidationError(_("You have tried too many times. Place the order again."))
    payment = Payment.objects.create(
        order=order,
        reference=f"{order.number}{attempt:02}",
        provider=provider.name,
        phone=phone,
        amount=order.total,
    )
    return payment, True


@transaction.atomic
def _receive(payment, result):
    payment = _lock(payment)
    if payment.status in (Status.PAID, Status.REVIEW):
        return payment
    payment.received = result.received
    payment.provider_reference = result.provider_reference
    is_right = result.received == payment.amount and _pay_order(payment.order)
    if not is_right:
        logger.warning("Payment %s: money received but the order does not need it", payment)
        receive_unexpected(payment)
        for_unexpected(payment)
    return _finish(payment, Status.PAID if is_right else Status.REVIEW)


@transaction.atomic
def _fail(payment, failure):
    payment = _lock(payment)
    if payment.status != Status.WAITING:
        return payment
    return _finish(payment, Status.FAILED, failure or Payment.Failure.OTHER)


def _pay_order(order):
    try:
        return mark_paid(order)
    except ValidationError:  # ilifutwa kabla pesa haijafika
        return False


def _lock(payment):
    return Payment.objects.select_for_update().get(pk=payment.pk)


def _finish(payment, status, failure=""):
    payment.status = status
    payment.failure = failure
    payment.finished_at = timezone.now()
    payment.save()
    return payment
