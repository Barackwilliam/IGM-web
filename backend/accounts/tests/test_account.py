from django.test import TestCase
from django.urls import reverse

from accounts.models import Role
from accounts.services import register
from audit.models import AuditLog
from delivery.models import Address

PASSWORD = "nyumba-kubwa-7"
NEW_PASSWORD = "mti-mrefu-42"


class AccountPageTests(TestCase):
    def setUp(self):
        self.user = self.new_user("0712345678")
        self.client.force_login(self.user)
        self.url = reverse("account")

    def new_user(self, phone, **details):
        return register(
            role=Role.CUSTOMER, full_name="Neema Paulo", phone=phone, password=PASSWORD, **details
        )

    def change_password(self, old):
        new = {"new_password1": NEW_PASSWORD, "new_password2": NEW_PASSWORD}
        return self.client.post(self.url, {"save": "password", "old_password": old, **new})

    def test_login_is_needed(self):
        self.client.logout()
        self.assertRedirects(self.client.get(self.url), f"{reverse('login')}?next={self.url}")

    def test_change_name_and_email(self):
        details = {"save": "details", "full_name": "Neema P. Mushi", "email": "Neema@Example.com"}
        # Role na simu hazibadilishwi hapa, hata zikitumwa.
        self.client.post(self.url, {**details, "role": "admin", "phone": "0755000111"})
        self.user.refresh_from_db()
        self.assertEqual(self.user.full_name, "Neema P. Mushi")
        self.assertEqual(self.user.email, "neema@example.com")
        self.assertEqual((self.user.role, self.user.phone), (Role.CUSTOMER, "+255712345678"))

    def test_email_of_someone_else_is_refused(self):
        self.new_user("0755000111", email="asha@example.com")
        details = {"save": "details", "full_name": "Neema", "email": "Asha@example.com"}
        self.assertContains(self.client.post(self.url, details), "This email is already in use.")

    def test_change_password(self):
        self.assertEqual(self.change_password("si-hii").status_code, 200)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(PASSWORD))

        self.assertRedirects(self.change_password(PASSWORD), self.url)  # bado ameingia
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(NEW_PASSWORD))
        self.assertTrue(AuditLog.objects.filter(action="user.password_changed").exists())

    def test_addresses_can_be_removed(self):
        address = Address.objects.create(
            customer=self.user, recipient="Neema", phone="0712345678", region="mwanza", street="x1"
        )
        self.assertContains(self.client.get(self.url), "x1")
        url = reverse("orders:forget_address", args=[address.pk])
        self.assertRedirects(self.client.post(url, {"from": "account"}), self.url)
        self.assertFalse(Address.objects.exists())
