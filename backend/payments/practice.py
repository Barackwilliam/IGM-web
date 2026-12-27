"""Provider wa kujengea: hakuna pesa. Hatumiki nje ya dev na tests."""

from datetime import timedelta

from django.utils import timezone

from .models import Payment
from .provider import Provider, Result

ANSWERS_AFTER = timedelta(seconds=4)


class Practice(Provider):
    """Namba ya simu ikiishia na 1 = hana salio, 2 = hajibu, nyingine = amelipa."""

    name = "practice"
    is_practice = True

    def start(self, payment):
        pass

    def check(self, payment):
        if payment.phone.endswith("2") or timezone.now() < payment.created_at + ANSWERS_AFTER:
            return Result(Payment.Status.WAITING)
        if payment.phone.endswith("1"):
            return Result(Payment.Status.FAILED, failure=Payment.Failure.LOW_BALANCE)
        return Result(
            Payment.Status.PAID,
            received=payment.amount,
            provider_reference=f"PRACTICE-{payment.pk}",
        )

    def read_message(self, request):
        return request.POST.get("reference")
