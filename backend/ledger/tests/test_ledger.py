from datetime import timedelta
from decimal import Decimal

from django.db import IntegrityError, transaction
from django.urls import reverse

from accounts.models import Role, User
from ledger.models import Account, Entry
from ledger.services import balances
from orders.models import Commission, Order, ShopOrder
from orders.services import advance, cancel_part, confirm_received, mark_paid
from orders.tests.test_orders import OrderTestCase
from payments.models import Payment
from payments.services import check_payment, start_payment

Status = ShopOrder.Status


class LedgerTestCase(OrderTestCase):
    """Order ya 28,000 + delivery: Asha 15,000 + 3,000, Juma Jumla 10,000 + 12,000."""

    def setUp(self):
        super().setUp()
        Commission(percent=Decimal("7.5")).save()
        self.order = self.place(self.medium, self.second_shop_variant())
        self.part = self.order.shop_orders.get(shop=self.product.shop)
        self.other_part = self.order.shop_orders.exclude(pk=self.part.pk).get()

    def money(self, **filters):
        """Akaunti zenye pesa tu, bila zilizo sifuri."""
        found = balances(Entry.objects.filter(**filters))
        return {account.value: int(amount) for account, amount in found.items() if amount}

    def send(self, part):
        for status in (Status.ACCEPTED, Status.PACKED, Status.ON_THE_WAY):
            advance(part, status, part.shop.owner)


class MovesTests(LedgerTestCase):
    def test_nothing_is_written_before_payment(self):
        self.assertEqual(self.money(), {})

    def test_paid_money_is_held(self):
        for _ in range(2):
            mark_paid(self.order)
        self.assertEqual(self.money(), {"customer": -40000, "held": 40000})
        self.assertEqual(self.order.total, 40000)

    def test_delivered_money_is_still_held(self):
        mark_paid(self.order)
        self.send(self.part)
        advance(self.part, Status.DELIVERED, self.part.shop.owner, received_by="Neema")
        self.assertEqual(self.money(), {"customer": -40000, "held": 40000})

    def test_confirming_releases_one_shop(self):
        mark_paid(self.order)
        self.send(self.part)
        for _ in range(2):
            confirm_received(self.part, self.customer)
        # 7.5% ya 15,000 ni 1,125; delivery haikatwi.
        self.assertEqual(
            self.money(),
            {"customer": -40000, "held": 22000, "commission": 1125, "ready": 16875},
        )
        self.assertEqual(self.money(shop_order=self.part)["ready"], self.part.shop_share)

    def test_cancelled_part_is_owed_to_the_customer(self):
        mark_paid(self.order)
        cancel_part(self.part, self.customer, "customer")
        self.assertEqual(self.money(), {"customer": -40000, "held": 22000, "to_refund": 18000})
        page = self.client.get(reverse("orders:order", args=[self.order.number]))
        self.assertContains(page, "IGM will return TSh 18,000 to +255755000111.")

    def test_money_the_order_does_not_need(self):
        Order.objects.update(pay_before=self.order.pay_before - timedelta(hours=1))
        payment = start_payment(self.order, "+255755000119")
        Payment.objects.update(created_at=payment.created_at - timedelta(minutes=1))
        payment.refresh_from_db()
        for part in (self.part, self.other_part):
            ShopOrder.objects.filter(pk=part.pk).update(status=Status.CANCELLED)
        for _ in range(2):
            check_payment(payment)
        self.assertEqual(self.money(), {"customer": -40000, "review": 40000})


class CommissionTests(LedgerTestCase):
    def test_new_percent_does_not_touch_placed_orders(self):
        Commission(percent=20).save()
        self.part.refresh_from_db()
        self.assertEqual((self.part.commission, self.other_part.commission), (1125, 750))

    def test_rounds_to_whole_shillings(self):
        self.assertEqual(Commission(percent=Decimal("7.5")).on(Decimal(1990)), 149)

    def test_only_admin_changes_it(self):
        url = reverse("admin:orders_commission_change", args=[1])
        self.client.force_login(self.staff)
        self.assertEqual(self.client.post(url, {"percent": 1}).status_code, 403)
        admin = User.objects.create_user("0700000009", full_name="Admin", role=Role.ADMIN)
        self.client.force_login(admin)
        self.client.post(url, {"percent": 90})
        self.assertEqual(Commission.current().percent, Decimal("7.5"))
        self.client.post(url, {"percent": "10.5"})
        self.assertEqual(Commission.current().percent, Decimal("10.5"))


class HistoryTests(LedgerTestCase):
    def test_entries_are_never_changed(self):
        mark_paid(self.order)
        entry = Entry.objects.first()
        for change in (entry.save, entry.delete, Entry.objects.all().delete):
            with self.assertRaises(TypeError):
                change()

    def test_database_refuses_the_same_move_twice(self):
        mark_paid(self.order)
        with self.assertRaises(IntegrityError), transaction.atomic():
            Entry.objects.create(
                reason="products",
                from_account=Account.CUSTOMER,
                to_account=Account.HELD,
                amount=1,
                shop_order=self.part,
            )


class PagesTests(LedgerTestCase):
    def test_seller_sees_only_their_money(self):
        mark_paid(self.order)
        self.send(self.part)
        confirm_received(self.part, self.customer)
        self.client.force_login(self.part.shop.owner)
        page = self.client.get(reverse("ledger:shop"))
        self.assertEqual((page.context["held"], page.context["ready"]), (0, 16875))
        self.client.force_login(self.other_part.shop.owner)
        page = self.client.get(reverse("ledger:shop"))
        self.assertEqual((page.context["held"], page.context["ready"]), (21250, 0))
        self.assertEqual(len(page.context["page"]), 1)
        page = self.client.get(reverse("orders:shop_order", args=[self.order.number]))
        self.assertContains(page, "TSh 21,250")

    def test_unpaid_sale_is_not_shown(self):
        self.client.force_login(self.part.shop.owner)
        self.assertContains(self.client.get(reverse("ledger:shop")), "Your sales will appear here.")

    def test_customer_is_told_the_money_is_held(self):
        mark_paid(self.order)
        page = self.client.get(reverse("orders:order", args=[self.order.number]))
        self.assertContains(page, "IGM holds your money")

    def test_staff_see_where_the_money_is(self):
        mark_paid(self.order)
        url = reverse("admin:ledger_entry_changelist")
        self.assertEqual(self.client.get(url).status_code, 302)  # mteja haingii
        self.client.force_login(self.staff)
        page = self.client.get(url, {"q": self.order.number})
        self.assertEqual(page.context["from_customers"], 40000)
        self.assertEqual(page.context["cl"].result_count, 4)
        self.assertEqual(self.client.get(reverse("admin:ledger_entry_add")).status_code, 403)
