from django.contrib.auth import authenticate
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse

from accounts.models import Role, User
from accounts.phone import normalize_phone
from audit.models import AuditLog

PASSWORD = "Siri-ya-majaribio-1"


def make_user(phone, role=Role.CUSTOMER, **fields):
    return User.objects.create_user(phone, PASSWORD, full_name="Asha Juma", role=role, **fields)


class PhoneTests(TestCase):
    def test_formats_become_one(self):
        for raw in ("0712345678", "712345678", "255712345678", "+255 712-345-678"):
            with self.subTest(raw):
                self.assertEqual(normalize_phone(raw), "+255712345678")

    def test_invalid_numbers_rejected(self):
        for raw in ("", None, "0212345678", "071234567", "07123456789", "abc", "+254712345678"):
            with self.subTest(raw), self.assertRaises(ValidationError):
                normalize_phone(raw)


class UserModelTests(TestCase):
    def test_same_phone_in_other_format_is_duplicate(self):
        make_user("0712345678")
        with self.assertRaises(IntegrityError), transaction.atomic():
            make_user("+255712345678")

    def test_email_unique_ignoring_case_and_optional(self):
        make_user("0712345678", email="Asha@Example.com")
        with self.assertRaises(IntegrityError), transaction.atomic():
            make_user("0712345679", email="asha@example.com")
        make_user("0712345670", email="")
        make_user("0712345671")

    def test_role_controls_superuser_and_staff(self):
        user = make_user("0712345678")
        self.assertFalse(user.is_staff or user.is_superuser)
        user.role = Role.ADMIN
        user.save(update_fields=["role"])
        user.refresh_from_db()
        self.assertTrue(user.is_staff and user.is_superuser)

    def test_database_refuses_hidden_superuser(self):
        user = make_user("0712345678")
        with self.assertRaises(IntegrityError), transaction.atomic():
            User.objects.filter(pk=user.pk).update(is_superuser=True)


class LoginTests(TestCase):
    def setUp(self):
        self.user = make_user("0712345678", email="asha@example.com")

    def test_login_by_phone_or_email(self):
        for identifier in ("0712 345 678", "+255712345678", " ASHA@example.com "):
            with self.subTest(identifier):
                self.assertEqual(authenticate(username=identifier, password=PASSWORD), self.user)

    def test_bad_login_rejected(self):
        for identifier, password in (
            ("0712345678", "si-sahihi"),
            ("0799999999", PASSWORD),
            ("takataka", PASSWORD),
            ("", PASSWORD),
        ):
            with self.subTest(identifier):
                self.assertIsNone(authenticate(username=identifier, password=password))

    def test_inactive_user_rejected(self):
        self.user.is_active = False
        self.user.save()
        self.assertIsNone(authenticate(username="0712345678", password=PASSWORD))


class AdminTests(TestCase):
    def setUp(self):
        self.admin = make_user("0700000001", Role.ADMIN, email="msimamizi.mkuu@example.com")
        self.staff = make_user("0700000002", Role.STAFF)
        self.customer = make_user("0700000003")

    def edit(self, target, **changes):
        data = {
            "phone": target.phone,
            "full_name": target.full_name,
            "email": target.email or "",
            "role": target.role,
            "is_active": "on",
            **changes,
        }
        return self.client.post(reverse("admin:accounts_user_change", args=[target.pk]), data)

    def test_login_page_accepts_long_email(self):
        url = reverse("admin:login")
        self.assertContains(self.client.get(url), 'maxlength="254"')
        response = self.client.post(url, {"username": self.admin.email, "password": PASSWORD})
        self.assertEqual(response.status_code, 302)

    def test_customer_and_seller_cannot_enter(self):
        for user in (self.customer, make_user("0700000004", Role.SELLER)):
            self.client.force_login(user)
            self.assertEqual(self.client.get(reverse("admin:index")).status_code, 302)

    def test_admin_changes_role_and_it_is_logged(self):
        self.client.force_login(self.admin)
        self.assertEqual(self.edit(self.customer, role=Role.STAFF).status_code, 302)
        self.customer.refresh_from_db()
        self.assertEqual(self.customer.role, Role.STAFF)
        log = AuditLog.objects.get(action="user.updated")
        self.assertEqual(log.actor, self.admin)
        self.assertEqual(log.data["role"], {"from": "customer", "to": "staff"})

    def test_admin_creates_user_with_local_phone_format(self):
        self.client.force_login(self.admin)
        response = self.client.post(
            reverse("admin:accounts_user_add"),
            {
                "phone": "0711 222 333",
                "full_name": "Juma Ali",
                "role": Role.SELLER,
                "usable_password": "true",
                "password1": PASSWORD,
                "password2": PASSWORD,
            },
        )
        self.assertEqual(response.status_code, 302)
        self.assertTrue(User.objects.filter(phone="+255711222333").exists())
        self.assertTrue(AuditLog.objects.filter(action="user.created").exists())

    def test_password_reset_is_logged_without_password(self):
        self.client.force_login(self.admin)
        response = self.client.post(
            reverse("admin:auth_user_password_change", args=[self.customer.pk]),
            {
                "usable_password": "true",
                "password1": "Mpya-kabisa-99",
                "password2": "Mpya-kabisa-99",
            },
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(AuditLog.objects.get(action="user.password_reset").data, {})

    def test_staff_with_django_permissions_still_cannot_escalate(self):
        from django.contrib.auth.models import Permission

        self.staff.user_permissions.set(
            Permission.objects.filter(content_type__app_label="accounts")
        )
        self.client.force_login(self.staff)
        self.assertEqual(self.edit(self.staff, role=Role.ADMIN).status_code, 403)
        url = reverse("admin:auth_user_password_change", args=[self.admin.pk])
        self.assertEqual(self.client.post(url, {}).status_code, 403)
        self.staff.refresh_from_db()
        self.assertEqual(self.staff.role, Role.STAFF)

    def test_accounts_cannot_be_deleted(self):
        self.client.force_login(self.admin)
        url = reverse("admin:accounts_user_delete", args=[self.customer.pk])
        self.assertEqual(self.client.post(url, {"post": "yes"}).status_code, 403)
