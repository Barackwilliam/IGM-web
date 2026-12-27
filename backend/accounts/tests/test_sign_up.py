from django.test import TestCase
from django.urls import reverse

from accounts.models import Role, User

DETAILS = {
    "full_name": "Juma Bakari",
    "phone": "0755 000 111",
    "password": "Siri-ya-majaribio-1",
}


class CustomerSignUpTests(TestCase):
    def sign_up(self, **data):
        return self.client.post(reverse("sign_up"), {**DETAILS, **data})

    def test_customer_signs_up_and_is_logged_in(self):
        response = self.sign_up(role="admin", email="juma@example.com")
        self.assertRedirects(response, reverse("store:home"))
        customer = User.objects.get()
        self.assertEqual((customer.phone, customer.role), ("+255755000111", Role.CUSTOMER))
        self.assertIsNone(customer.email)
        self.assertEqual(int(self.client.session["_auth_user_id"]), customer.pk)

    def test_returns_only_to_our_own_pages(self):
        for next_url, expected in (
            (reverse("orders:list"), reverse("orders:list")),
            ("https://evil.example/", reverse("store:home")),
            ("//evil.example/", reverse("store:home")),
        ):
            with self.subTest(next_url):
                User.objects.all().delete()
                self.client.logout()
                response = self.sign_up(next=next_url)
                self.assertRedirects(response, expected, fetch_redirect_response=False)

    def test_errors_are_shown(self):
        self.sign_up()
        self.client.logout()
        self.assertContains(self.sign_up(), "This phone number is already in use.")
        self.assertContains(
            self.sign_up(phone="0755000222", password="12345678"), "This password is too common."
        )

    def test_login_opens_the_right_home(self):
        User.objects.create_user(full_name="Juma", phone="0755000111", password="Siri-ya-1")
        response = self.client.post(
            reverse("login"), {"username": "0755000111", "password": "Siri-ya-1"}
        )
        self.assertRedirects(response, reverse("store:home"))
