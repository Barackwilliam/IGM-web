from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError, transaction
from django.urls import reverse

from accounts.models import Role, User
from audit.models import AuditLog
from ledger.tests.test_ledger import LedgerTestCase
from orders.models import ShopOrder
from orders.services import confirm_received, mark_paid
from payouts.accounts import approve_account, reject_account, submit_account
from payouts.models import Payout, PayoutAccount, PayoutRules
from payouts.services import (
    approve,
    mark_failed,
    mark_sent,
    prepare_payouts,
    reject,
    shops_owed,
    why_not,
)


class PayoutTestCase(LedgerTestCase):
    """Order ya Asha imekamilika: 16,875 ni yake. Ya Juma bado imeshikiliwa."""

    def setUp(self):
        super().setUp()
        mark_paid(self.order)
        self.send(self.part)
        confirm_received(self.part, self.customer)
        self.shop = self.part.shop
        self.seller = self.shop.owner
        self.seller.set_password("Duka-la-Asha-77")
        self.seller.save()
        self.admin = User.objects.create_user("0700000009", full_name="Admin", role=Role.ADMIN)

    def submit(self, number="0712000333", **extra):
        details = {"provider": "mpesa", "holder_name": "Asha Juma", **extra}
        return submit_account(self.shop, number=number, **details)

    def account(self):
        account = self.submit()
        approve_account(account, self.admin)
        return account

    def payout(self):
        self.account()
        return prepare_payouts(self.staff)[0]

    def reason(self):
        return why_not(shops_owed().get(pk=self.shop.pk))


class AccountTests(PayoutTestCase):
    def test_only_admin_approves(self):
        account = self.submit()
        self.assertEqual(account.number, "+255712000333")
        for user in (self.staff, self.seller):
            with self.assertRaises(PermissionDenied):
                approve_account(account, user)
        approve_account(account, self.admin)
        self.assertTrue(AuditLog.objects.filter(action="payout_account.approved").exists())

    def test_old_number_stays_until_the_new_one_is_approved(self):
        old = self.account()
        first, second = self.submit("0712000444"), self.submit("0712000555")
        statuses = PayoutAccount.objects.in_bulk()
        self.assertEqual(statuses[old.pk].status, "approved")
        self.assertEqual(statuses[first.pk].status, "replaced")
        self.assertEqual(prepare_payouts(self.staff), [])  # namba mpya inakaguliwa
        approve_account(second, self.admin)
        old.refresh_from_db()
        self.assertEqual(old.status, "replaced")
        self.assertEqual(prepare_payouts(self.staff)[0].account, second)

    def test_rejected_number_leaves_the_old_one_in_use(self):
        old = self.account()
        reject_account(self.submit("0712000444"), self.admin, "Jina si lako")
        self.assertEqual(prepare_payouts(self.staff)[0].account, old)

    def test_number_cannot_change_during_a_payout(self):
        self.payout()
        new = self.submit("0712000444")
        with self.assertRaises(ValidationError):
            approve_account(new, self.admin)
        self.client.force_login(self.admin)
        url = reverse("admin:payouts_payoutaccount_change", args=[new.pk])
        page = self.client.post(url, {"answer": "approve", "reject_reason": ""})
        self.assertContains(page, "Finish the payout of this shop first.")

    def test_bank_needs_a_name_and_digits(self):
        for details in ({"bank_name": ""}, {"bank_name": "CRDB", "number": "abc123"}):
            with self.assertRaises(ValidationError):
                self.submit(**{"number": "0150 1234 5678", "provider": "bank", **details})
        account = self.submit("0150-1234 5678", provider="bank", bank_name="CRDB")
        self.assertEqual(str(account), "CRDB 015012345678")

    def test_seller_page_asks_for_the_password(self):
        self.client.force_login(self.seller)
        url = reverse("payouts:account")
        data = {"provider": "mpesa", "number": "0712000333", "holder_name": "Asha Juma"}
        page = self.client.post(url, {**data, "password": "siyo"})
        self.assertContains(page, "That is not your password.")
        self.assertFalse(PayoutAccount.objects.exists())
        page = self.client.post(url, {**data, "password": "Duka-la-Asha-77"}, follow=True)
        self.assertContains(page, "IGM is checking M-Pesa +255712000333.")

    def test_wrong_number_is_explained(self):
        self.client.force_login(self.seller)
        data = {"provider": "mpesa", "number": "123", "holder_name": "Asha"}
        page = self.client.post(reverse("payouts:account"), {**data, "password": "Duka-la-Asha-77"})
        self.assertContains(page, "Enter a valid Tanzanian phone number")


class PayoutTests(PayoutTestCase):
    def test_only_completed_orders_are_paid(self):
        self.assertEqual([shop.owed for shop in shops_owed()], [16875])
        payout = self.payout()
        self.assertEqual((payout.shop, payout.amount), (self.shop, 16875))
        self.assertEqual(list(payout.orders.all()), [self.part])

    def test_why_a_shop_is_not_paid(self):
        self.assertEqual(self.reason(), "It has not given a number")
        self.account()
        self.assertEqual(self.reason(), "")
        PayoutRules(minimum=20000).save()
        self.assertEqual(self.reason(), "Below the smallest payout")
        self.assertEqual(prepare_payouts(self.staff), [])
        self.seller.is_active = False
        self.seller.save()
        self.assertEqual(self.reason(), "The owner's account is closed")

    def test_from_approval_to_sent(self):
        payout = self.payout()
        with self.assertRaises(PermissionDenied):  # haijaidhinishwa
            mark_sent(payout, self.staff, "TX1")
        with self.assertRaises(PermissionDenied):
            approve(payout, self.staff)
        approve(payout, self.admin)
        self.assertEqual(self.money(shop_order=self.part)["ready"], 16875)
        mark_sent(payout, self.staff, "TX1")
        self.assertEqual(
            self.money(shop_order=self.part),
            {"customer": -18000, "commission": 1125, "shop": 16875},
        )
        with self.assertRaises(PermissionDenied):
            mark_sent(payout, self.staff, "TX2")
        self.assertEqual(prepare_payouts(self.staff), [])

    def test_the_preparer_cannot_approve(self):
        self.account()
        payout = prepare_payouts(self.admin)[0]
        with self.assertRaises(PermissionDenied):
            approve(payout, self.admin)

    def test_seller_or_customer_cannot_prepare(self):
        self.account()
        for user in (self.seller, self.customer):
            with self.assertRaises(PermissionDenied):
                prepare_payouts(user)

    def test_rejected_or_failed_money_can_be_prepared_again(self):
        reject(self.payout(), self.admin, "Subiri")
        payout = prepare_payouts(self.staff)[0]
        approve(payout, self.admin)
        mark_failed(payout, self.staff, "Namba imefungwa")
        self.assertEqual(self.money(shop_order=self.part)["ready"], 16875)
        self.assertEqual(prepare_payouts(self.staff)[0].amount, 16875)

    def test_preparing_twice_makes_one_payout(self):
        payout = self.payout()
        self.assertEqual(prepare_payouts(self.staff), [])
        with self.assertRaises(IntegrityError), transaction.atomic():
            Payout.objects.create(
                shop=self.shop, account=payout.account, amount=1, prepared_by=self.staff
            )


class PageTests(PayoutTestCase):
    def test_seller_sees_only_their_own_payouts(self):
        payout = self.payout()
        self.client.force_login(self.seller)
        page = self.client.get(reverse("ledger:shop"))
        self.assertContains(page, "TSh 16,875 is on its way to +255712000333.")
        url = reverse("payouts:payout", args=[payout.pk])
        self.assertEqual(self.client.get(url).status_code, 404)  # bado haijatumwa
        approve(payout, self.admin)
        mark_sent(payout, self.staff, "TX1")
        self.assertContains(self.client.get(url), "TX1")
        self.assertContains(self.client.get(url), self.order.number)
        self.assertContains(self.client.get(reverse("payouts:list")), "TX1")
        self.client.force_login(self.other_part.shop.owner)
        self.assertEqual(self.client.get(url).status_code, 404)
        self.assertNotContains(self.client.get(reverse("payouts:list")), "TX1")

    def test_staff_go_through_the_admin(self):
        self.account()
        listing = reverse("admin:payouts_payout_changelist")
        self.client.force_login(self.staff)
        self.assertContains(self.client.get(listing), "Prepare 1 payout, TSh 16,875")
        prepare = reverse("admin:payouts_prepare")
        self.assertEqual(self.client.get(prepare).status_code, 405)
        self.client.post(prepare)
        payout = Payout.objects.get()
        chosen = {"action": "approve_selected", "_selected_action": [payout.pk]}
        self.client.post(listing, chosen)
        payout.refresh_from_db()
        self.assertEqual(payout.status, "waiting")  # staff si Admin

        self.client.force_login(self.admin)
        self.assertContains(self.client.get(reverse("admin:index")), "Payouts to approve")
        self.client.post(listing, chosen)
        payout.refresh_from_db()
        self.assertEqual(payout.status, "approved")

        self.client.force_login(self.staff)
        url = reverse("admin:payouts_payout_change", args=[payout.pk])
        self.assertContains(self.client.get(url), self.order.number)
        page = self.client.post(url, {"result": "sent", "transaction_number": ""})
        self.assertContains(page, "This is needed.")
        self.client.post(url, {"result": "sent", "transaction_number": "TX9"})
        payout.refresh_from_db()
        self.assertEqual((payout.status, payout.transaction_number), ("sent", "TX9"))
        ledger = self.client.get(reverse("admin:ledger_entry_changelist"))
        self.assertEqual(ledger.context["at_provider"], 40000 - 16875)

    def test_customer_cannot_open_the_admin_page(self):
        self.client.force_login(self.customer)
        self.client.post(reverse("admin:payouts_prepare"))
        self.assertFalse(Payout.objects.exists())
        self.assertFalse(ShopOrder.objects.exclude(payout=None).exists())
