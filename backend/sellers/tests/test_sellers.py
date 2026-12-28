from django.core.exceptions import PermissionDenied, ValidationError
from django.test import TestCase
from django.urls import reverse

from accounts.models import Role, User
from accounts.tests.people import verify
from approval.services import approve, reject
from audit.models import AuditLog
from sellers.models import Shop
from sellers.services import open_shop, register_seller, set_location, submit_for_review

PASSWORD = "Siri-ya-majaribio-1"
NIDA = "19900101-12345-12345-12"


class SellerTestCase(TestCase):
    def setUp(self):
        self.seller = register_seller(
            full_name="Asha Juma", phone="0712345678", email="asha@example.com", password=PASSWORD
        )
        verify(self.seller)
        self.staff = User.objects.create_user("0700000002", full_name="Staff", role=Role.STAFF)

    def open_shop(self, owner=None, name="Asha Fashion"):
        return open_shop(owner or self.seller, name=name, type="retail", region="mwanza")

    def pending_shop(self):
        return submit_for_review(self.open_shop(), national_id=NIDA)


class RegisterTests(SellerTestCase):
    def test_account_is_ready_to_use(self):
        self.assertEqual(self.seller.role, Role.SELLER)
        self.assertEqual(self.seller.phone, "+255712345678")
        self.assertTrue(self.seller.check_password(PASSWORD))

    def test_bad_details_rejected(self):
        good = {
            "full_name": "Juma",
            "phone": "0711111111",
            "email": "juma@example.com",
            "password": PASSWORD,
        }
        for bad in (
            {"email": ""},
            {"email": "ASHA@example.com"},
            {"phone": "0712 345 678"},
            {"phone": "123"},
            {"password": "123"},
            {"full_name": ""},
        ):
            with self.subTest(bad), self.assertRaises(ValidationError):
                register_seller(**{**good, **bad})


class OpenShopTests(SellerTestCase):
    def test_new_shop_is_draft(self):
        self.assertEqual(self.open_shop().status, Shop.Status.DRAFT)

    def test_customer_becomes_seller(self):
        customer = User.objects.create_user("0711111111", full_name="Juma")
        self.open_shop(customer)
        customer.refresh_from_db()
        self.assertEqual(customer.role, Role.SELLER)

    def test_one_shop_per_seller(self):
        self.open_shop()
        with self.assertRaises(ValidationError):
            self.open_shop(name="Duka la pili")

    def test_shop_name_is_unique(self):
        self.open_shop()
        other = User.objects.create_user("0711111111", full_name="Juma")
        with self.assertRaises(ValidationError):
            self.open_shop(other, name="ASHA fashion")

    def test_staff_cannot_open_shop(self):
        with self.assertRaises(PermissionDenied):
            self.open_shop(self.staff)


class ReviewTests(SellerTestCase):
    def test_submit_then_approve(self):
        shop = self.pending_shop()
        self.assertEqual(shop.status, Shop.Status.PENDING)
        self.assertEqual(shop.verification.national_id, "19900101123451234512")

        self.assertEqual(approve(shop, self.staff).status, Shop.Status.APPROVED)
        self.assertEqual(AuditLog.objects.get(action="shop.approved").actor, self.staff)

    def test_rejected_shop_can_be_submitted_again(self):
        shop = reject(self.pending_shop(), self.staff, "NIDA haisomeki")
        self.assertEqual(shop.rejection_reason, "NIDA haisomeki")

        shop = submit_for_review(shop, national_id=NIDA, tin="123-456-789")
        self.assertEqual((shop.status, shop.rejection_reason), (Shop.Status.PENDING, ""))
        self.assertEqual(shop.verification.tin, "123456789")

    def test_bad_national_id_leaves_shop_as_draft(self):
        shop = self.open_shop()
        with self.assertRaises(ValidationError):
            submit_for_review(shop, national_id="123")
        shop.refresh_from_db()
        self.assertEqual(shop.status, Shop.Status.DRAFT)

    def test_shop_is_decided_once(self):
        shop = self.pending_shop()
        approve(shop, self.staff)
        with self.assertRaises(ValidationError):
            reject(shop, self.staff, "Nimebadili mawazo")

    def test_draft_cannot_be_approved(self):
        with self.assertRaises(ValidationError):
            approve(self.open_shop(), self.staff)

    def test_seller_cannot_approve(self):
        with self.assertRaises(PermissionDenied):
            approve(self.pending_shop(), self.seller)


class AdminReviewTests(SellerTestCase):
    def setUp(self):
        super().setUp()
        self.shop = self.pending_shop()
        self.url = reverse("admin:sellers_shop_change", args=[self.shop.pk])
        self.client.force_login(self.staff)

    def status_after(self, **data):
        version = self.shop.submitted_at.isoformat()
        self.client.post(self.url, {"version": version, **data})
        self.shop.refresh_from_db()
        return self.shop.status

    def test_staff_sees_details_and_approves(self):
        self.assertContains(self.client.get(self.url), "19900101123451234512")
        self.assertEqual(self.status_after(decision="approve"), Shop.Status.APPROVED)
        self.assertEqual(self.client.get(self.url).status_code, 200)

    def test_staff_can_open_shop_on_map(self):
        set_location(self.shop, latitude="-2.5164", longitude="32.9175", show_exact_location=False)
        self.assertContains(self.client.get(self.url), "mlat=-2.516400&amp;mlon=32.917500")

    def test_reject_needs_reason(self):
        self.assertEqual(self.status_after(decision="reject"), Shop.Status.PENDING)
        self.assertEqual(
            self.status_after(decision="reject", rejection_reason="Jina si sahihi"),
            Shop.Status.REJECTED,
        )

    def test_staff_cannot_edit_shop_details(self):
        self.status_after(decision="approve", name="Jina jingine")
        self.assertEqual(self.shop.name, "Asha Fashion")

    def test_seller_has_no_access(self):
        self.client.force_login(self.seller)
        self.assertEqual(self.client.get(self.url).status_code, 302)
