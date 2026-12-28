import uuid
from datetime import timedelta
from threading import Barrier, Thread
from unittest.mock import patch

from django.db import connection
from django.test import Client, TransactionTestCase, override_settings, skipUnlessDBFeature
from django.urls import reverse
from django.utils import timezone

from accounts.models import User
from accounts.tests.people import verified_user
from orders.cart import add_to_cart
from orders.models import Order
from orders.services import cancel_expired_orders, cancel_unpaid
from orders.tests.test_orders import OrderTestCase
from payments.models import Payment
from payments.practice import Practice
from payments.provider import NoAnswer, Refused, Result
from payments.services import check_payment, check_waiting_payments, start_payment
from sellers.models import Shop

PHONE, NO_BALANCE, SILENT = "+255755000119", "+255755000111", "+255755000112"


class PaymentTestCase(OrderTestCase):
    def setUp(self):
        super().setUp()
        self.order = self.place(self.medium)

    def url(self, name, *args):
        return reverse(f"payments:{name}", args=[self.order.number, *args])

    def pay(self, phone=PHONE, answered=True):
        """Kama mteja: anatuma fomu, kisha jibu la simu linafika."""
        self.response = self.client.post(self.url("pay"), {"phone": phone})
        if answered:
            self.wait(seconds=10)
        return self.order.payments.first()

    def wait(self, **time):
        payment = self.order.payments.first()
        payment.created_at -= timedelta(**time)
        payment.save()

    def open(self, payment, **headers):
        return self.client.get(self.url("waiting", payment.reference), headers=headers)

    def status(self):
        return self.order.shop_orders.get().status


class CustomerTests(PaymentTestCase):
    def test_checkout_leads_to_payment(self):
        add_to_cart(self.cart, self.large)
        response = self.checkout()
        self.assertRedirects(response, reverse("payments:pay", args=[Order.objects.first().number]))

    def test_paying(self):
        payment = self.pay(answered=False)
        self.assertRedirects(self.response, self.url("waiting", payment.reference))
        self.assertEqual((payment.amount, self.status()), (self.order.total, "awaiting_payment"))
        self.wait(seconds=10)
        self.assertRedirects(self.open(payment), reverse("orders:order", args=[self.order.number]))
        payment.refresh_from_db()
        self.assertEqual((payment.status, self.status()), ("paid", "paid"))
        self.assertRedirects(  # imeshalipwa: hakuna cha kulipa tena
            self.client.get(self.url("pay")), reverse("orders:order", args=[self.order.number])
        )

    def test_failed_payment_can_be_tried_again(self):
        payment = self.pay(NO_BALANCE)
        response = self.open(payment, HX_Request="true")
        self.assertEqual(response.headers["HX-Redirect"], self.url("pay"))
        self.assertContains(self.client.get(self.url("pay")), "not enough money")
        self.assertEqual(self.status(), "awaiting_payment")
        self.open(self.pay())
        self.assertEqual(self.status(), "paid")

    def test_double_click_sends_one_request(self):
        self.pay(SILENT, answered=False)
        self.pay(SILENT, answered=False)
        self.assertEqual(self.order.payments.count(), 1)
        self.wait(minutes=3)
        self.assertContains(self.open(self.order.payments.first()), "Try again")
        self.pay(SILENT, answered=False)
        self.assertEqual(self.order.payments.count(), 2)

    def test_attempts_are_limited(self):
        for _ in range(5):
            check_payment(self.pay(NO_BALANCE))
        self.client.post(self.url("pay"), {"phone": PHONE})
        self.assertContains(
            self.client.post(self.url("pay"), {"phone": PHONE}), "tried too many times"
        )
        self.assertEqual(self.order.payments.count(), 5)

    def test_bad_phone(self):
        response = self.client.post(self.url("pay"), {"phone": "123"})
        self.assertContains(response, "valid Tanzanian phone number")

    def test_other_people_cannot_open_it(self):
        payment = self.pay()
        self.client.force_login(User.objects.create_user("0755000222", full_name="Mwingine"))
        self.assertEqual(self.client.get(self.url("pay")).status_code, 404)
        self.assertEqual(self.open(payment).status_code, 404)

    @override_settings(PAYMENT_PROVIDER="")
    def test_closed_without_provider(self):
        order_url = reverse("orders:order", args=[self.order.number])
        self.assertRedirects(self.client.post(self.url("pay"), {"phone": PHONE}), order_url)
        self.assertContains(self.client.get(order_url), "Paying online is not ready yet.")
        self.assertEqual(self.client.post(reverse("payments:message")).status_code, 400)


class MoneyTests(PaymentTestCase):
    def test_products_stay_held_while_paying(self):
        Order.objects.update(pay_before=timezone.now() + timedelta(seconds=30))
        self.pay()
        self.order.refresh_from_db()
        self.assertGreater(self.order.pay_before, timezone.now() + timedelta(minutes=4))

    def test_late_money_goes_to_staff(self):
        payment = self.pay()
        Order.objects.update(pay_before=timezone.now() - timedelta(seconds=1))
        self.assertEqual(cancel_expired_orders(), 1)
        self.assertEqual(check_payment(payment).status, "review")
        self.assertEqual((self.status(), self.stock(self.medium)), ("cancelled", 5))
        page = self.client.get(reverse("orders:order", args=[self.order.number]))
        self.assertContains(page, "We received money that this order did not need")

        self.client.force_login(self.staff)
        self.assertContains(self.client.get(reverse("admin:index")), "Refunds to approve")
        url = reverse("admin:payments_payment_change", args=[payment.pk])
        self.assertContains(self.client.get(url), payment.reference)
        self.assertEqual(self.client.post(url, {"status": "paid"}).status_code, 403)

    def test_paying_twice_goes_to_staff(self):
        first = self.pay(SILENT)
        self.wait(minutes=3)
        self.assertEqual(check_payment(self.pay()).status, "paid")
        Payment.objects.filter(pk=first.pk).update(phone=PHONE)  # jibu la kwanza linafika baadaye
        first.refresh_from_db()
        self.assertEqual(check_payment(first).status, "review")

    def test_wrong_amount_does_not_pay_the_order(self):
        payment = self.pay()
        wrong = Result(Payment.Status.PAID, received=payment.amount - 1000)
        with patch.object(Practice, "check", return_value=wrong):
            payment = check_payment(payment)
        self.assertEqual((payment.status, payment.received), ("review", self.order.total - 1000))
        self.assertEqual(self.status(), "awaiting_payment")

    def test_message_is_not_trusted(self):
        payment = self.pay(answered=False)
        outside = Client(enforce_csrf_checks=True)
        data = {"reference": payment.reference, "status": "paid"}
        self.assertEqual(outside.post(reverse("payments:message"), data).status_code, 200)
        self.assertEqual(self.status(), "awaiting_payment")
        self.wait(seconds=10)
        for _ in range(2):
            outside.post(reverse("payments:message"), data)
        self.assertEqual(self.status(), "paid")
        self.assertEqual(self.order.shop_orders.get().history.filter(to_status="paid").count(), 1)
        self.assertEqual(outside.post(reverse("payments:message"), {}).status_code, 400)

    def test_money_after_we_were_told_it_failed(self):
        payment = self.pay(NO_BALANCE)
        check_payment(payment)
        payment.refresh_from_db()
        paid = Result(Payment.Status.PAID, received=payment.amount)
        with patch.object(Practice, "check", return_value=paid):
            payment = check_payment(payment)
        self.assertEqual((payment.status, payment.failure, self.status()), ("paid", "", "paid"))

    def test_refused_and_unanswered_start(self):
        with patch.object(Practice, "start", side_effect=Refused):
            self.assertEqual(self.pay().status, "failed")
        with patch.object(Practice, "start", side_effect=NoAnswer):
            payment = self.pay()
        self.assertEqual(payment.status, "waiting")
        with patch.object(Practice, "check", side_effect=NoAnswer):
            self.assertEqual(check_payment(payment).status, "waiting")

    def test_customer_who_closed_the_page(self):
        self.pay()
        self.assertEqual(check_waiting_payments(), 1)
        self.assertEqual(self.status(), "paid")

    def test_cancelled_order_cannot_be_paid(self):
        cancel_unpaid(self.order, self.customer)
        self.client.post(self.url("pay"), {"phone": PHONE})
        self.assertEqual(self.order.payments.count(), 0)


@skipUnlessDBFeature("has_select_for_update")
class SameMomentTests(TransactionTestCase):
    """Maombi mawili kwa wakati mmoja. Postgres tu: SQLite haina lock za mistari."""

    def setUp(self):
        owner = verified_user("0712345678", full_name="Asha")
        shop = Shop.objects.create(owner=owner, name="Asha", region="mwanza", status="approved")
        self.order = Order.objects.create(
            number="ABCDEFG",
            customer=verified_user("0755000111", full_name="Juma"),
            total=18000,
            checkout_key=uuid.uuid4(),
            pay_before=timezone.now() + timedelta(minutes=15),
        )
        self.part = self.order.shop_orders.create(shop=shop, delivery_price=3000)

    def together(self, *calls):
        start = Barrier(len(calls))

        def run(function, *args):
            start.wait()
            try:
                function(*args)
            finally:
                connection.close()

        threads = [Thread(target=run, args=call) for call in calls]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()

    def answered(self, attempt):
        return self.order.payments.create(
            reference=f"ABCDEFG{attempt:02}",
            provider="practice",
            phone=PHONE,
            amount=18000,
            created_at=timezone.now() - timedelta(minutes=1),
        )

    def test_double_press_sends_one_request(self):
        self.together(*[(start_payment, self.order, PHONE)] * 2)
        self.assertEqual(self.order.payments.count(), 1)

    def test_one_payment_confirmed_twice(self):
        payment = self.answered(1)
        self.together(*[(check_payment, payment)] * 2)
        self.assertEqual(self.order.payments.get().status, "paid")
        self.assertEqual(self.part.history.filter(to_status="paid").count(), 1)

    def test_two_payments_for_one_order(self):
        self.together(*((check_payment, self.answered(attempt)) for attempt in (1, 2)))
        statuses = self.order.payments.values_list("status", flat=True)
        self.assertEqual(sorted(statuses), ["paid", "review"])
