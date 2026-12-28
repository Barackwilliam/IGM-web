from datetime import timedelta
from importlib import import_module

from django.apps import apps
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError, transaction
from django.urls import reverse
from django.utils import timezone

from accounts.models import Role, User
from audit.models import AuditLog
from catalog.tests.photos import photo
from ledger.services import receive_unexpected
from ledger.tests.test_ledger import LedgerTestCase
from orders.models import ProblemPhoto, ShopOrder
from orders.problems import answer, prepare_refund, report_problem
from orders.sales import sales_since
from orders.services import advance, cancel_part, confirm_received, mark_paid
from refunds.models import Refund
from refunds.requests import for_unexpected
from refunds.services import approve, mark_sent, reject


class RefundTestCase(LedgerTestCase):
    """Sehemu ya Asha: bidhaa 15,000 + delivery 3,000, commission 1,125 (7.5%)."""

    def setUp(self):
        super().setUp()
        mark_paid(self.order)
        self.admin = User.objects.create_user("0700000009", full_name="Admin", role=Role.ADMIN)
        self.seller = self.part.shop.owner

    def report(self, photos=()):
        self.send(self.part)
        report_problem(
            self.part, self.customer, problem="damaged", text="Kioo kimevunjika", photos=photos
        )
        self.part.refresh_from_db()

    def prepare(self, amount, by=None):
        return prepare_refund(self.part, by or self.staff, amount=amount, note="Imevunjika")

    def part_money(self):
        return self.money(shop_order=self.part)


class CancelledTests(RefundTestCase):
    def test_cancelling_asks_for_the_whole_amount(self):
        cancel_part(self.part, self.customer, "customer")
        refund = Refund.objects.get()
        self.assertEqual((refund.amount, refund.status), (18000, "waiting"))
        self.assertEqual((refund.phone, refund.prepared_by), ("+255755000111", None))

    def test_from_approval_to_sent(self):
        cancel_part(self.part, self.customer, "customer")
        refund = Refund.objects.get()
        with self.assertRaises(PermissionDenied):  # haijaidhinishwa
            mark_sent(refund, self.staff, "TX1")
        with self.assertRaises(PermissionDenied):
            approve(refund, self.staff)
        with self.assertRaises(ValidationError):  # ni pesa ya mteja
            reject(refund, self.admin, "Hapana")
        approve(refund, self.admin)
        self.assertEqual(self.part_money(), {"customer": -18000, "to_refund": 18000})
        mark_sent(refund, self.staff, "TX1")
        self.assertEqual(self.part_money(), {})
        with self.assertRaises(PermissionDenied):
            mark_sent(refund, self.staff, "TX2")
        page = self.client.get(reverse("orders:order", args=[self.order.number]))
        self.assertContains(page, "Transaction number: TX1")

    def test_unpaid_order_has_nothing_to_return(self):
        order = self.place(self.medium)
        self.client.post(reverse("orders:cancel", args=[order.number]))
        self.assertFalse(Refund.objects.exists())

    def test_database_refuses_a_second_refund(self):
        cancel_part(self.part, self.customer, "customer")
        with self.assertRaises(IntegrityError), transaction.atomic():
            Refund.objects.create(
                kind="problem", shop_order=self.part, amount=1, phone="+255755000111"
            )

    def test_money_owed_before_refunds_existed(self):
        cancel_part(self.part, self.customer, "customer")
        before = Refund.objects.values("kind", "shop_order", "amount", "phone").get()
        Refund.objects.all().delete()
        import_module("refunds.migrations.0002_money_already_owed").ask_for_refunds(apps, None)
        self.assertEqual(Refund.objects.values(*before).get(), before)


class ProblemTests(RefundTestCase):
    def test_part_of_the_money_goes_back(self):
        self.report()
        refund = self.prepare(6000)
        self.assertEqual(self.part_money(), {"customer": -18000, "held": 18000})
        approve(refund, self.admin)
        self.part.refresh_from_db()
        self.assertEqual((self.part.status, self.part.commission), ("completed", 675))
        self.assertEqual(
            self.part_money(),
            {"customer": -18000, "to_refund": 6000, "commission": 675, "ready": 11325},
        )
        self.assertEqual(self.part.shop_share, 11325)
        mark_sent(refund, self.staff, "TX9")
        self.assertEqual(self.part_money(), {"customer": -12000, "commission": 675, "ready": 11325})
        since = timezone.now() - timedelta(days=1)
        self.assertEqual(sales_since(self.part.shop, since), 9000)

    def test_all_of_the_money_goes_back(self):
        self.report()
        approve(self.prepare(18000), self.admin)
        self.part.refresh_from_db()
        self.assertEqual(self.part_money(), {"customer": -18000, "to_refund": 18000})
        self.assertEqual((self.part.shop_share, self.part.commission), (0, 0))
        self.assertEqual(sales_since(self.part.shop, timezone.now() - timedelta(days=1)), 0)

    def test_wrong_amounts_are_refused(self):
        self.report()
        for amount in (0, -5, 18001):
            with self.subTest(amount), self.assertRaises(ValidationError):
                self.prepare(amount)

    def test_nobody_approves_their_own_refund(self):
        self.report()
        refund = self.prepare(5000, by=self.admin)
        with self.assertRaises(PermissionDenied):
            approve(refund, self.admin)
        with self.assertRaises(PermissionDenied):
            self.prepare(5000, by=self.seller)

    def test_order_waits_while_admin_decides(self):
        self.report()
        refund = self.prepare(5000)
        with self.assertRaises(ValidationError):
            confirm_received(self.part, self.customer)
        with self.assertRaises(ValidationError):
            self.prepare(6000)
        reject(refund, self.admin, "Picha haionyeshi tatizo")
        self.assertEqual(self.part_money(), {"customer": -18000, "held": 18000})
        self.prepare(3000)  # staff wanaamua upya

    def test_only_a_problem_can_be_refunded(self):
        self.send(self.part)
        with self.assertRaises(ValidationError):
            self.prepare(5000)


class UnexpectedTests(RefundTestCase):
    def test_unexpected_money_goes_back(self):
        payment = self.order.payments.create(
            reference="X1", provider="practice", phone="+255755000119", amount=500, received=500
        )
        receive_unexpected(payment)
        refund = for_unexpected(payment)
        self.assertEqual(self.money(payment=payment), {"customer": -500, "review": 500})
        approve(refund, self.admin)
        mark_sent(refund, self.staff, "TX3")
        self.assertEqual(self.money(payment=payment), {})


class ConversationTests(RefundTestCase):
    def answer_as(self, user, name, *args, **data):
        self.client.force_login(user)
        url = reverse(f"orders:{name}", args=[self.order.number, *args])
        return self.client.post(url, data, follow=True)

    def test_customer_reports_with_photos(self):
        self.send(self.part)
        data = {"problem": "damaged", "text": "Kioo kimevunjika"}
        page = self.answer_as(
            self.customer, "problem", self.part.pk, photos=[photo() for _ in range(4)], **data
        )
        self.assertContains(page, "You can add up to 3 photos.")
        self.answer_as(self.customer, "problem", self.part.pk, photos=[photo(), photo()], **data)
        self.assertEqual(ProblemPhoto.objects.count(), 2)

        url = reverse(
            "orders:problem_photo", args=[self.order.number, ProblemPhoto.objects.first().pk]
        )
        for user, status in (
            (self.customer, 200),
            (self.seller, 200),
            (self.staff, 200),
            (self.other_part.shop.owner, 404),
        ):
            with self.subTest(user.phone):
                self.client.force_login(user)
                self.assertEqual(self.client.get(url).status_code, status)

    def test_everyone_sees_the_answers(self):
        self.report()
        self.answer_as(self.seller, "shop_answer", text="Tunatuma nyingine")
        self.answer_as(self.customer, "answer", self.part.pk, text="Sawa nasubiri")
        answer(self.part, self.staff, text="Tunafuatilia")
        for user, name in ((self.seller, "shop_order"), (self.customer, "order")):
            self.client.force_login(user)
            page = self.client.get(reverse(f"orders:{name}", args=[self.order.number]))
            for text in ("Kioo kimevunjika", "Tunatuma nyingine", "Sawa nasubiri", "Tunafuatilia"):
                self.assertContains(page, text)
        self.assertNotContains(page, "Refunded")

    def test_strangers_cannot_write(self):
        self.report()
        page = self.answer_as(self.other_part.shop.owner, "answer", self.part.pk, text="x")
        self.assertEqual(page.status_code, 404)
        self.answer_as(self.other_part.shop.owner, "shop_answer", text="x")
        self.assertEqual(self.part.messages.count(), 1)

    def test_closed_problem_takes_no_messages(self):
        self.report()
        confirm_received(self.part, self.customer)
        page = self.answer_as(self.customer, "answer", self.part.pk, text="x")
        self.assertContains(page, "This problem is already closed.")

    def test_messages_have_a_limit(self):
        self.report()
        for _ in range(29):
            answer(self.part, self.customer, text="x")
        with self.assertRaises(ValidationError):
            answer(self.part, self.customer, text="x")


class StaffPagesTests(RefundTestCase):
    def order_url(self):
        return reverse("admin:orders_shoporder_change", args=[self.part.pk])

    def refund_url(self):
        return reverse("admin:refunds_refund_change", args=[Refund.objects.first().pk])

    def test_whole_refund_in_admin(self):
        self.report()
        self.client.force_login(self.staff)
        decide = {"decision": "refund", "note": "Imevunjika"}
        for amount, error in (("", "Write the amount"), ("18001", "cannot be more")):
            self.assertContains(
                self.client.post(self.order_url(), {**decide, "amount": amount}), error
            )
        self.client.post(self.order_url(), {**decide, "amount": "6000"})
        self.assertContains(self.client.get(reverse("admin:index")), "Refunds to approve")
        self.assertEqual(
            self.client.post(self.refund_url(), {"answer": "approve"}).status_code, 403
        )

        self.client.force_login(self.admin)
        page = self.client.post(self.refund_url(), {"answer": "reject"})
        self.assertContains(page, "Write why it is rejected.")
        self.client.post(self.refund_url(), {"answer": "approve"})
        self.assertEqual(Refund.objects.get().status, "approved")

        self.client.force_login(self.staff)
        self.assertContains(self.client.get(self.refund_url()), "Send the money first")
        self.client.post(self.refund_url(), {"transaction_number": "TX5"})
        self.assertEqual(Refund.objects.get().status, "sent")
        self.assertEqual(self.client.get(self.refund_url()).status_code, 200)
        actions = AuditLog.objects.filter(action__startswith="refund.").order_by("pk")
        self.assertEqual(
            list(actions.values_list("action", flat=True)),
            ["refund.prepared", "refund.approved", "refund.sent"],
        )

    def test_transaction_number_is_used_once(self):
        for part in (self.part, self.other_part):
            cancel_part(part, self.customer, "customer")
        first, second = Refund.objects.all()
        approve(first, self.admin)
        approve(second, self.admin)
        mark_sent(second, self.staff, "TX5")
        self.client.force_login(self.staff)
        page = self.client.post(self.refund_url(), {"transaction_number": "TX5"})
        self.assertContains(page, "This transaction number is already used.")

    def test_staff_write_to_both(self):
        self.report()
        self.client.force_login(self.staff)
        self.client.post(self.order_url(), {"decision": "message", "note": "Tuma picha"})
        self.assertEqual(self.part.messages.last().text, "Tuma picha")
        self.assertContains(self.client.get(self.order_url()), "Kioo kimevunjika")

    def test_staff_cancel_an_order_the_shop_never_sent(self):
        self.client.force_login(self.staff)
        data = {"decision": "cancel", "note": "Duka halijibu"}
        self.assertEqual(self.client.post(self.order_url(), data).status_code, 403)
        advance(self.part, "accepted", self.seller)
        advance(self.part, "packed", self.seller)
        type(self.order).objects.update(paid_at=timezone.now() - timedelta(days=4))
        stock = self.stock(self.medium)
        self.client.post(self.order_url(), data)
        self.part.refresh_from_db()
        self.assertEqual((self.part.status, self.part.cancel_reason), ("cancelled", "not_sent"))
        self.assertEqual(self.stock(self.medium), stock + 1)
        self.assertEqual(Refund.objects.get().amount, 18000)

    def test_seller_cannot_cancel_what_is_packed(self):
        ShopOrder.objects.filter(pk=self.part.pk).update(status="packed")
        with self.assertRaises(ValidationError):
            cancel_part(self.part, self.seller, "other")
