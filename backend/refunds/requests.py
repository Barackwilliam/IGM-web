"""Maombi ya refund. Orders na payments wanaita hizi; uamuzi uko `services.py`."""

from .models import Refund

Kind = Refund.Kind


def for_cancelled(part):
    """Sehemu iliyolipiwa imefutwa: pesa yote inarudi, delivery ikiwemo."""
    return _ask(Kind.CANCELLED, part.total, _paying_phone(part.order), shop_order=part)


def for_problem(part, amount, staff, note):
    phone = _paying_phone(part.order)
    return _ask(Kind.PROBLEM, amount, phone, shop_order=part, prepared_by=staff, note=note)


def for_unexpected(payment):
    if payment.received:
        return _ask(Kind.UNEXPECTED, payment.received, payment.phone, payment=payment)


def is_waiting(part):
    """Uamuzi wa pesa hii uko kwa Admin, kwa hiyo wengine wasubiri."""
    return part.refunds.filter(status=Refund.Status.WAITING).exists()


def _ask(kind, amount, phone, **details):
    return Refund.objects.create(kind=kind, amount=amount, phone=phone, **details)


def _paying_phone(order):
    """Pesa inarudi kwenye namba iliyolipa."""
    payment = order.payments.filter(status="paid").first()
    return payment.phone if payment else order.customer.phone
