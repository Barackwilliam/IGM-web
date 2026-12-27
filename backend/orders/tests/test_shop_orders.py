from django.core.exceptions import ValidationError
from django.core.management import CommandError, call_command
from django.test import override_settings
from django.urls import reverse

from accounts.models import User
from orders.models import Order, StatusChange
from orders.services import cancel_unpaid, mark_paid

from .test_orders import OrderTestCase


class ShopOrderTestCase(OrderTestCase):
    def setUp(self):
        super().setUp()
        self.order = self.place(self.medium, self.second_shop_variant())
        self.part = self.order.shop_orders.get(shop=self.shop)
        self.other_part = self.order.shop_orders.exclude(shop=self.shop).get()
        self.client.force_login(self.shop.owner)

    def url(self, name="shop_order"):
        return reverse(f"orders:{name}", args=[self.order.number])

    def press(self, name, **data):
        response = self.client.post(self.url(name), data, follow=True)
        self.part.refresh_from_db()
        return response


class PaymentTests(ShopOrderTestCase):
    def test_paying_twice_changes_nothing(self):
        mark_paid(self.order)
        paid_at = self.order.paid_at
        mark_paid(Order.objects.get())
        self.assertEqual(Order.objects.get().paid_at, paid_at)
        self.assertEqual(StatusChange.objects.filter(to_status="paid").count(), 2)

    def test_paid_order_does_not_expire(self):
        mark_paid(self.order)
        cancel_unpaid(self.order)
        self.part.refresh_from_db()
        self.assertEqual((self.part.status, self.stock(self.medium)), ("paid", 4))

    def test_cancelled_order_cannot_be_paid(self):
        cancel_unpaid(self.order)
        with self.assertRaises(ValidationError):
            mark_paid(self.order)
        self.assertIsNone(Order.objects.get().paid_at)

    def test_pretending_to_pay_is_for_development_only(self):
        with self.assertRaises(CommandError):
            call_command("pretend_to_pay", self.order.number)
        with override_settings(DEBUG=True):
            call_command("pretend_to_pay", self.order.number, verbosity=0)
        self.assertIsNotNone(Order.objects.get().paid_at)


class SellerTests(ShopOrderTestCase):
    def test_unpaid_order_is_hidden(self):
        self.assertNotContains(self.client.get(reverse("orders:shop_list")), self.order.number)
        self.assertEqual(self.client.get(self.url()).status_code, 404)
        self.assertEqual(self.press("accept").status_code, 404)

    def test_from_paid_to_sent(self):
        mark_paid(self.order)
        self.assertContains(self.client.get(reverse("sellers:home")), "1 new order")
        self.assertContains(self.client.get(reverse("orders:shop_list")), self.order.number)
        self.press("accept")
        self.press("accept")  # kubonyeza mara mbili
        self.press("pack")
        self.assertContains(self.press("send", carrier=""), "This field is required.")
        self.press("send", carrier="Basi la Kaskazini", carrier_contact="0755 111 222")

        self.assertEqual(self.part.status, "on_the_way")
        steps = self.part.history.filter(actor=self.shop.owner)
        self.assertEqual(
            list(steps.values_list("to_status", flat=True)), ["accepted", "packed", "on_the_way"]
        )
        self.other_part.refresh_from_db()
        self.assertEqual(self.other_part.status, "paid")

        self.client.force_login(self.customer)
        page = self.client.get(reverse("orders:order", args=[self.order.number]))
        self.assertContains(page, "Basi la Kaskazini")

    def test_steps_cannot_be_skipped(self):
        mark_paid(self.order)
        self.assertContains(self.press("pack"), "This order cannot move to that step.")
        self.press("send", carrier="Basi", carrier_contact="1")
        self.assertEqual((self.part.status, self.part.carrier), ("paid", ""))

    def test_seller_sees_only_own_part(self):
        mark_paid(self.order)
        page = self.client.get(self.url())
        self.assertContains(page, "+255755000111")
        self.assertNotContains(page, self.other_part.shop.name)
        self.assertNotContains(page, "TSh 40,000")  # jumla ya order nzima

        self.client.force_login(self.new_shop("0712000077", "Duka la tatu", "retail").owner)
        self.assertEqual(self.client.get(self.url()).status_code, 404)
        for name in ("accept", "pack", "send", "shop_cancel"):
            with self.subTest(name):
                data = {"carrier": "Basi", "carrier_contact": "1", "reason": "other"}
                self.assertEqual(self.press(name, **data).status_code, 404)
        self.assertEqual(self.part.status, "paid")

    def test_customer_has_no_shop_pages(self):
        mark_paid(self.order)
        self.client.force_login(User.objects.get(pk=self.customer.pk))
        self.assertRedirects(self.client.get(self.url()), reverse("sellers:open_shop"))

    def test_cancelling_returns_stock_once(self):
        mark_paid(self.order)
        self.assertContains(self.press("shop_cancel"), "This field is required.")
        for _ in range(2):
            self.press("shop_cancel", reason="cannot_deliver")
        self.assertEqual((self.part.status, self.stock(self.medium)), ("cancelled", 5))
        self.other_part.refresh_from_db()
        self.assertEqual(self.other_part.status, "paid")

    def test_sold_out_product_is_not_sold_again(self):
        mark_paid(self.order)
        self.press("shop_cancel", reason="sold_out")
        self.assertEqual((self.part.status, self.stock(self.medium)), ("cancelled", 4))

    def test_packed_order_cannot_be_cancelled(self):
        mark_paid(self.order)
        self.press("accept")
        self.press("pack")
        self.assertNotContains(self.client.get(self.url()), "I cannot send this order")
        self.press("shop_cancel", reason="other")
        self.assertEqual((self.part.status, self.stock(self.medium)), ("packed", 4))
