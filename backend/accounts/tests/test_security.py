from datetime import timedelta

from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.test import RequestFactory, SimpleTestCase, TestCase, override_settings
from django.urls import reverse

from accounts import two_step
from accounts.codes import send_verification_code
from accounts.limits import CODE_AGAIN, LOGIN_FROM_NETWORK, SIGN_UP, network_of
from accounts.models import Attempt, PhoneCode, Role, TwoStep, User
from accounts.tests.people import verified_user
from audit.models import AuditLog
from config.ip import client_ip

PASSWORD = "Siri-ya-majaribio-1"
NEW_PASSWORD = "Siri-mpya-kabisa-2"


def wait(**time):
    """Rudisha nyuma muda wa kila jaribio na code, kana kwamba muda umepita."""
    for model in (Attempt, PhoneCode):
        for row in model.objects.all():
            row.created_at -= timedelta(**time)
            row.save()


def wrong(code):
    return f"{(int(code) + 1) % 10**6:06}"


class PageTests(TestCase):
    def setUp(self):
        self.juma = User.objects.create_user(
            "0755000111", PASSWORD, full_name="Juma", email="juma@example.com"
        )

    def post(self, page, **data):
        return self.client.post(reverse(page), data)

    def log_in(self, username="0755000111", password=PASSWORD, page="login", **extra):
        data = {"username": username, "password": password}
        return self.client.post(reverse(page), data, **extra)

    @property
    def code(self):
        return self.client.session["practice_code"]


class LoginLimitTests(PageTests):
    def test_five_mistakes_then_wait(self):
        for username in (
            "0755000111",
            "+255 755 000 111",
            "juma@example.com",
            "0755000111",
            "0755000111",
        ):
            self.assertContains(self.log_in(username, "siyo"), "Wrong phone, email or password.")
        self.assertContains(self.log_in(), "Too many attempts. Wait 15 minutes")
        wait(minutes=16)
        self.assertRedirects(self.log_in(), reverse("store:home"))

    def test_another_network_is_not_blocked_by_an_attacker(self):
        for _attempt in range(6):
            self.log_in(password="siyo")
        self.assertRedirects(self.log_in(REMOTE_ADDR="10.0.0.9"), reverse("store:home"))

    def test_many_networks_against_one_account(self):
        for number in range(20):
            self.log_in(password="siyo", REMOTE_ADDR=f"10.0.0.{number}")
        self.assertContains(self.log_in(REMOTE_ADDR="10.0.1.1"), "Too many attempts.")

    def test_one_network_against_many_accounts(self):
        for number in range(LOGIN_FROM_NETWORK.times):
            self.log_in(f"0744{number:06}", "siyo")
        self.assertContains(self.log_in(), "Too many attempts.")

    def test_success_starts_again(self):
        for _attempt in range(4):
            self.log_in(password="siyo")
        self.log_in()
        self.client.logout()
        self.log_in(password="siyo")
        self.assertRedirects(self.log_in(), reverse("store:home"))

    def test_staff_login_page_has_the_same_limit(self):
        User.objects.create_user("0700000002", PASSWORD, full_name="Staff", role=Role.STAFF)
        for _attempt in range(5):
            self.log_in("0700000002", "siyo", page="admin:login")
        self.assertContains(self.log_in("0700000002", page="admin:login"), "Too many attempts.")

    def test_password_is_not_guessed_from_an_open_session(self):
        self.client.force_login(self.juma)
        data = {"phone": "0755000999", "password": "siyo"}
        for _attempt in range(5):
            self.assertContains(self.post("change_phone", **data), "That is not your password.")
        self.assertContains(
            self.post("change_phone", **{**data, "password": PASSWORD}), "Too many attempts."
        )

    def test_sign_up_limit(self):
        details = {"full_name": "Mtu", "password": PASSWORD}
        for number in range(SIGN_UP.times):
            self.post("sign_up", phone=f"0744{number:06}", **details)
            self.client.logout()
        self.assertContains(self.post("sign_up", phone="0745000000", **details), "Too many")
        self.assertEqual(User.objects.count(), SIGN_UP.times + 1)

    def test_records_are_private_and_cleared(self):
        self.log_in(password="siyo")
        self.assertFalse(Attempt.objects.filter(key__contains="755000111").exists())
        wait(days=2)
        call_command("clear_login_records", verbosity=0)
        self.assertFalse(Attempt.objects.exists())


class VerifyPhoneTests(PageTests):
    def setUp(self):
        super().setUp()
        self.client.force_login(self.juma)

    def test_confirm_then_return_to_checkout(self):
        checkout = reverse("orders:checkout")
        page = f"{reverse('verify_phone')}?next={checkout}"
        self.assertRedirects(self.client.get(checkout), page)
        self.assertFalse(PhoneCode.objects.exists())  # kufungua ukurasa hakutumi SMS

        self.assertRedirects(self.post("verify_phone", send="", next=checkout), page)
        self.assertNotIn(self.code, PhoneCode.objects.get().code_hash)
        response = self.post("verify_phone", code=wrong(self.code), next=checkout)
        self.assertContains(response, "This code is wrong or has expired.")
        response = self.post("verify_phone", code=self.code, next=checkout)
        self.assertRedirects(response, checkout, fetch_redirect_response=False)
        self.juma.refresh_from_db()
        self.assertIsNotNone(self.juma.phone_verified_at)

    def test_code_stops_after_five_tries(self):
        self.post("verify_phone", send="")
        code = self.code
        for _attempt in range(5):
            self.post("verify_phone", code=wrong(code))
        self.post("verify_phone", code=code)
        self.juma.refresh_from_db()
        self.assertIsNone(self.juma.phone_verified_at)

    def test_code_expires_and_only_the_last_one_works(self):
        self.post("verify_phone", send="")
        first = self.code
        wait(minutes=2)
        self.post("verify_phone", send="")
        if first != self.code:
            self.post("verify_phone", code=first)
        wait(minutes=11)
        self.post("verify_phone", code=self.code)
        self.juma.refresh_from_db()
        self.assertIsNone(self.juma.phone_verified_at)

    def test_sms_limits(self):
        for _number in range(5):
            send_verification_code(self.juma)
            with self.assertRaisesMessage(ValidationError, "Wait 1 minute,"):
                send_verification_code(self.juma)
            wait(seconds=CODE_AGAIN.within.seconds + 1)
        with self.assertRaisesMessage(ValidationError, "Try again tomorrow."):
            send_verification_code(self.juma)

    def test_change_number(self):
        verified_user("0755000222", full_name="Mwingine")
        data = {"password": PASSWORD}
        self.assertContains(self.post("change_phone", phone="0755000222", **data), "already in use")
        self.post("change_phone", phone="0755000333", **data)
        self.juma.refresh_from_db()
        self.assertEqual(self.juma.phone, "+255755000111")
        self.post("verify_phone", code=self.code)
        self.juma.refresh_from_db()
        self.assertEqual(self.juma.phone, "+255755000333")
        self.assertTrue(AuditLog.objects.filter(action="user.phone_changed").exists())

    def test_number_taken_while_the_code_was_waiting(self):
        self.post("change_phone", phone="0755000333", password=PASSWORD)
        verified_user("0755000333", full_name="Mwingine")
        self.assertContains(self.post("verify_phone", code=self.code), "already in use")

    @override_settings(SMS_PROVIDER="")
    def test_without_sms_nothing_is_confirmed_or_shown(self):
        page = self.client.post(reverse("verify_phone"), {"send": ""}, follow=True)
        self.assertContains(page, "We could not send the SMS.")
        self.assertNotIn("practice_code", self.client.session)
        self.assertFalse(PhoneCode.objects.exists())


class ForgotPasswordTests(PageTests):
    def test_new_password_logs_out_other_devices(self):
        other_phone = self.client_class()
        other_phone.force_login(self.juma)
        self.assertRedirects(
            self.post("forgot_password", phone="0755000111"), reverse("new_password")
        )
        weak = self.post("new_password", code=self.code, password="12345678")
        self.assertContains(weak, "This password is too common.")
        response = self.post("new_password", code=self.code, password=NEW_PASSWORD)
        self.assertRedirects(response, reverse("store:home"))

        self.juma.refresh_from_db()
        self.assertTrue(self.juma.check_password(NEW_PASSWORD))
        self.assertIsNotNone(self.juma.phone_verified_at)
        self.assertRedirects(
            other_phone.get(reverse("account")), f"{reverse('login')}?next={reverse('account')}"
        )

    def test_code_for_one_thing_does_not_work_for_another(self):
        code = send_verification_code(self.juma)
        wait(minutes=2)
        self.post("forgot_password", phone="0755000111")
        if code != self.code:
            self.post("new_password", code=code, password=NEW_PASSWORD)
        self.juma.refresh_from_db()
        self.assertTrue(self.juma.check_password(PASSWORD))

    def test_unknown_staff_and_closed_accounts_look_the_same(self):
        User.objects.create_user("0700000002", PASSWORD, full_name="Staff", role=Role.STAFF)
        User.objects.create_user("0700000003", PASSWORD, full_name="Mtu", is_active=False)
        for phone in ("0744000000", "0700000002", "0700000003"):
            with self.subTest(phone):
                response = self.post("forgot_password", phone=phone)
                self.assertRedirects(response, reverse("new_password"))
                response = self.post("new_password", code="123456", password=NEW_PASSWORD)
                self.assertContains(response, "This code is wrong or has expired.")
        self.assertFalse(PhoneCode.objects.exists())


@override_settings(STAFF_TWO_STEP=True)
class TwoStepTests(PageTests):
    def setUp(self):
        self.staff = User.objects.create_user(
            "0700000002", PASSWORD, full_name="Staff", role=Role.STAFF
        )
        self.admin = User.objects.create_user(
            "0700000009", PASSWORD, full_name="Admin", role=Role.ADMIN
        )
        self.client.force_login(self.staff)

    def set_up(self):
        self.client.get(reverse("two_step"))
        self.device = TwoStep.objects.get(user=self.staff)
        page = self.post("two_step", code=self.app_code())
        self.client.logout()
        return page.context["backup_codes"]

    def app_code(self, steps=0):
        return two_step.app_code(self.device, two_step.current_step() + steps)

    def is_inside(self):
        return self.client.get(reverse("admin:index")).status_code == 200

    def test_every_page_waits_for_the_code(self):
        for page in ("admin:index", "store:home", "account"):
            url = reverse(page)
            self.assertRedirects(self.client.get(url), f"{reverse('two_step')}?next={url}")
        self.assertContains(self.client.get(reverse("two_step")), "data:image/svg+xml")

    def test_set_up_then_log_in_with_code(self):
        self.assertEqual(len(self.set_up()), 10)
        self.log_in("0700000002")
        self.assertFalse(self.is_inside())
        page = self.client.get(reverse("two_step"))
        self.assertNotContains(page, two_step.readable_secret(self.device))
        self.assertContains(self.post("two_step", code=self.app_code()), "This code is wrong.")
        self.assertRedirects(self.post("two_step", code=self.app_code(1)), reverse("admin:index"))
        self.assertTrue(self.is_inside())

    def test_backup_code_works_once(self):
        backup = self.set_up()[0]
        for expected in (True, False):
            self.client.logout()
            self.client.force_login(self.staff)
            self.post("two_step", code=f"{backup[:5]} {backup[5:]}")
            self.assertEqual(self.is_inside(), expected)

    def test_codes_cannot_be_guessed(self):
        self.set_up()
        self.client.force_login(self.staff)
        for _attempt in range(5):
            self.post("two_step", code="000")
        self.assertContains(self.post("two_step", code=self.app_code(1)), "Too many attempts.")

    def test_admin_removes_a_lost_phone(self):
        self.set_up()
        self.client.force_login(self.staff)
        self.post("two_step", code=self.app_code(1))
        two_step.turn_off(self.staff, actor=self.admin)
        self.assertFalse(self.is_inside())

    def test_customers_do_not_see_it(self):
        self.client.force_login(verified_user("0755000111", full_name="Juma"))
        self.assertEqual(self.client.get(reverse("store:home")).status_code, 200)
        self.assertEqual(self.client.get(reverse("two_step")).status_code, 404)


class StandardTests(SimpleTestCase):
    def test_codes_match_the_standard(self):
        """Mfano wa RFC 6238, ili app yoyote ya code ikubaliane nasi."""
        secret_of, two_step.secret_of = two_step.secret_of, lambda _device: b"12345678901234567890"
        self.addCleanup(setattr, two_step, "secret_of", secret_of)
        for seconds, code in ((59, "287082"), (1111111109, "081804"), (20000000000, "353130")):
            self.assertEqual(two_step.app_code(None, seconds // 30), code)

    @override_settings(CLIENT_IP_HEADER="HTTP_CF_CONNECTING_IP")
    def test_ip_comes_only_from_the_trusted_header(self):
        request = RequestFactory().get("/", headers={"X-Forwarded-For": "1.2.3.4"})
        self.assertIsNone(client_ip(request))
        request = RequestFactory().get("/", headers={"CF-Connecting-IP": "2001:db8::1"})
        self.assertEqual(client_ip(request), "2001:db8::1")
        self.assertEqual(network_of(request), "2001:db8::/64")
