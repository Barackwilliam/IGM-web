from django.test import TestCase
from django.urls import reverse

from accounts.models import Role, User
from accounts.tests.people import verify
from approval.services import reject
from sellers.models import Shop
from sellers.services import open_shop, register_seller, submit_for_review

PASSWORD = "Siri-ya-majaribio-1"
NIDA = "19900101-12345-12345-12"
SIGN_UP = {
    "full_name": "Asha Juma",
    "phone": "0712 345 678",
    "email": "asha@example.com",
    "password": PASSWORD,
}
SHOP = {
    "name": "Asha Fashion",
    "type": "retail",
    "region": "mwanza",
    "latitude": "-2.516400",
    "longitude": "32.917500",
    "show_exact_location": "False",
}


class PageTestCase(TestCase):
    def go(self, page, **data):
        url = reverse(page)
        return self.client.post(url, data) if data else self.client.get(url)

    def log_in_seller(self, with_shop=True):
        self.seller = verify(register_seller(**SIGN_UP))
        self.client.force_login(self.seller)
        if with_shop:
            self.shop = open_shop(self.seller, name="Asha Fashion", type="retail", region="mwanza")


class SignUpPageTests(PageTestCase):
    def test_from_sign_up_to_sent_for_review(self):
        self.assertRedirects(self.go("sellers:sign_up", **SIGN_UP), reverse("sellers:open_shop"))
        self.assertRedirects(self.go("sellers:open_shop", **SHOP), reverse("sellers:home"))
        self.assertRedirects(
            self.go("sellers:verify"), f"{reverse('verify_phone')}?next={reverse('sellers:verify')}"
        )
        verify(User.objects.get())
        self.assertRedirects(self.go("sellers:verify", national_id=NIDA), reverse("sellers:home"))

        shop = Shop.objects.get()
        self.assertEqual((shop.owner.phone, shop.status), ("+255712345678", "pending"))
        self.assertEqual((str(shop.latitude), shop.show_exact_location), ("-2.516400", False))
        self.assertContains(self.go("sellers:home"), "IGM is checking your shop.")

    def test_errors_are_shown_on_the_form(self):
        register_seller(**SIGN_UP)
        other = {**SIGN_UP, "phone": "0711111111", "email": "juma@example.com"}
        for change, message in (
            ({"phone": "0712345678"}, "This phone number is already in use."),
            ({"email": "ASHA@example.com"}, "This email is already in use."),
            ({"phone": "123"}, "Enter a valid Tanzanian phone number"),
            ({"password": "12345678"}, "This password is too common."),
            ({"email": ""}, "This field is required."),
        ):
            with self.subTest(change):
                self.assertContains(self.go("sellers:sign_up", **{**other, **change}), message)
        self.assertEqual(User.objects.count(), 1)

    def test_role_cannot_be_chosen(self):
        self.go("sellers:sign_up", **SIGN_UP, role="admin", is_superuser="1")
        self.assertEqual(User.objects.get().role, Role.SELLER)


class OpenShopPageTests(PageTestCase):
    def setUp(self):
        self.log_in_seller(with_shop=False)

    def test_home_leads_to_open_shop(self):
        self.assertRedirects(self.go("sellers:home"), reverse("sellers:open_shop"))

    def test_pin_is_optional(self):
        self.go("sellers:open_shop", **{**SHOP, "latitude": "", "longitude": ""})
        self.assertFalse(Shop.objects.get().is_on_map)

    def test_bad_details_rejected(self):
        for change in (
            {"latitude": "51.5", "longitude": "-0.12"},
            {"longitude": ""},
            {"latitude": "NaN"},
            {"show_exact_location": ""},
            {"type": "other"},
        ):
            with self.subTest(change):
                response = self.go("sellers:open_shop", **{**SHOP, **change})
                self.assertContains(response, 'class="error"')
        self.assertFalse(Shop.objects.exists())

    def test_second_shop_leads_home(self):
        self.go("sellers:open_shop", **SHOP)
        self.go("sellers:open_shop", **{**SHOP, "name": "Duka la pili"})
        self.assertEqual(Shop.objects.get().name, "Asha Fashion")


class ShopPagesTests(PageTestCase):
    def setUp(self):
        self.log_in_seller()

    def test_change_location(self):
        self.go("sellers:location", latitude="-6.8", longitude="39.28", show_exact_location="True")
        self.shop.refresh_from_db()
        self.assertTrue(self.shop.is_on_map and self.shop.show_exact_location)

    def test_bad_nida_is_explained(self):
        response = self.go("sellers:verify", national_id="123")
        self.assertContains(response, "A NIDA number has 20 digits.")

    def test_seller_sees_reason_and_sends_again(self):
        staff = User.objects.create_user("0700000002", full_name="Staff", role=Role.STAFF)
        shop = submit_for_review(self.shop, national_id=NIDA)
        self.assertRedirects(self.go("sellers:verify"), reverse("sellers:home"))

        reject(shop, staff, "Jina <b>si</b> sahihi")
        self.assertContains(self.go("sellers:home"), "Jina &lt;b&gt;si&lt;/b&gt; sahihi")
        self.go("sellers:verify", national_id=NIDA)
        self.shop.refresh_from_db()
        self.assertEqual(self.shop.status, Shop.Status.PENDING)

    def test_nida_is_never_shown_back(self):
        submit_for_review(self.shop, national_id=NIDA)
        self.assertNotContains(self.go("sellers:home"), "19900101")


class AccessTests(PageTestCase):
    def test_visitor_must_log_in(self):
        for name in ("home", "open_shop", "location", "verify"):
            with self.subTest(name):
                url = reverse(f"sellers:{name}")
                self.assertRedirects(self.client.get(url), f"{reverse('login')}?next={url}")

    def test_staff_cannot_open_shop(self):
        staff = User.objects.create_user("0700000002", full_name="Staff", role=Role.STAFF)
        self.client.force_login(staff)
        self.assertEqual(self.go("sellers:open_shop", **SHOP).status_code, 403)

    def test_language_can_be_changed(self):
        self.client.post(reverse("set_language"), {"language": "sw", "next": "/sell/"})
        self.assertContains(self.go("sellers:sign_up"), "Fungua akaunti")


class LoginPageTests(PageTestCase):
    def log_in(self, username, password=PASSWORD):
        return self.go("login", username=username, password=password)

    def test_phone_or_email_works(self):
        register_seller(**SIGN_UP)
        for username in ("0712345678", "asha@example.com"):
            with self.subTest(username):
                response = self.log_in(username)
                self.assertRedirects(response, reverse("sellers:home"), target_status_code=302)
                self.client.post(reverse("logout"))

    def test_wrong_password_explained(self):
        register_seller(**SIGN_UP)
        self.assertContains(self.log_in("0712345678", "si-hii"), "Wrong phone, email or password.")

    def test_staff_goes_to_admin(self):
        User.objects.create_user("0700000002", PASSWORD, full_name="Staff", role=Role.STAFF)
        self.assertRedirects(self.log_in("0700000002"), reverse("admin:index"))
