from datetime import timedelta

from django.core.exceptions import PermissionDenied, ValidationError
from django.test import override_settings
from django.urls import reverse
from django.utils import timezone

from accounts.models import Role, User
from audit.models import AuditLog
from catalog.tests.photos import photo
from orders.attention import LABELS, needing
from orders.models import Deadlines, Order, ShopOrder
from orders.services import advance, complete_by_staff, mark_paid

from .test_shop_orders import ShopOrderTestCase

Status = ShopOrder.Status


class TrackingTestCase(ShopOrderTestCase):
    def setUp(self):
        super().setUp()
        mark_paid(self.order)

    def bring_to(self, *statuses):
        for status in statuses:
            advance(self.part, status, self.shop.owner)
        self.part.refresh_from_db()

    def send(self):
        self.bring_to(Status.ACCEPTED, Status.PACKED, Status.ON_THE_WAY)

    def as_customer(self, name, part=None, **data):
        self.client.force_login(self.customer)
        url = reverse(f"orders:{name}", args=[self.order.number, (part or self.part).pk])
        response = self.client.post(url, data, follow=True)
        self.part.refresh_from_db()
        return response

    def wait(self, **time):
        long_ago = timezone.now() - timedelta(**time)
        ShopOrder.objects.update(status_since=long_ago)
        Order.objects.update(paid_at=long_ago)


class ProofTests(TrackingTestCase):
    def test_delivery_needs_a_name_or_photo(self):
        self.send()
        self.assertContains(self.press("deliver"), "Write who received it, or add a photo.")
        self.assertContains(self.press("deliver", delivery_photo="x"), "Write who received it")
        self.press("deliver", received_by="Neema")
        self.assertEqual((self.part.status, self.part.received_by), ("delivered", "Neema"))

    def test_photo_is_private(self):
        self.send()
        self.press("deliver", delivery_photo=photo())
        self.assertEqual(self.part.status, "delivered")
        url = reverse("orders:photo", args=[self.order.number, self.part.pk])
        stranger = self.new_shop("0712000077", "Duka la tatu", "retail").owner
        for user, status in (
            (self.shop.owner, 200),
            (self.customer, 200),
            (self.staff, 200),
            (stranger, 404),
            (self.other_part.shop.owner, 404),
        ):
            with self.subTest(user.phone):
                self.client.force_login(user)
                self.assertEqual(self.client.get(url).status_code, status)
        self.client.logout()
        self.assertEqual(self.client.get(url).status_code, 302)

    def test_bad_photo_is_explained(self):
        self.send()
        bad = photo()
        bad.seek(0)
        bad.write(b"sio picha")
        bad.seek(0)
        self.assertContains(self.press("deliver", delivery_photo=bad), "This photo cannot be read")


class CustomerTests(TrackingTestCase):
    def test_confirming_completes_one_shop_only(self):
        self.send()
        self.bring_to(Status.DELIVERED)
        for _ in range(2):
            self.as_customer("received")
        self.assertEqual(self.part.status, "completed")
        self.assertEqual(self.part.history.filter(to_status="completed").count(), 1)
        self.other_part.refresh_from_db()
        self.assertEqual(self.other_part.status, "paid")

    def test_confirming_before_shop_says_delivered(self):
        self.send()
        self.as_customer("received")
        steps = self.part.history.filter(actor=self.customer).values_list("to_status", flat=True)
        self.assertEqual(list(steps), ["awaiting_payment", "delivered", "completed"])

    def test_cannot_confirm_what_was_not_sent(self):
        self.assertContains(self.as_customer("received"), "This order cannot move to that step.")
        self.assertEqual(self.part.status, "paid")

    def test_customer_cancels_until_packed(self):
        self.as_customer("cancel_part")
        self.assertEqual((self.part.status, self.part.cancel_reason), ("cancelled", "customer"))
        self.assertEqual(self.stock(self.medium), 5)

        advance(self.other_part, Status.ACCEPTED, self.staff)
        advance(self.other_part, Status.PACKED, self.staff)
        self.as_customer("cancel_part", self.other_part)
        self.other_part.refresh_from_db()
        self.assertEqual(self.other_part.status, "packed")

    def test_unpaid_part_is_not_cancelled_alone(self):
        self.client.force_login(self.customer)
        order = self.place(self.medium)
        part = order.shop_orders.get()
        self.client.post(reverse("orders:cancel_part", args=[order.number, part.pk]))
        part.refresh_from_db()
        self.assertEqual(part.status, "awaiting_payment")

    def test_reporting_a_problem(self):
        self.send()
        response = self.as_customer("problem", problem="damaged")
        self.assertContains(response, "This field is required.")
        self.as_customer("problem", problem="damaged", text="Kioo kimevunjika")
        self.assertEqual((self.part.status, self.part.problem), ("problem", "damaged"))
        self.client.force_login(self.shop.owner)
        self.assertContains(self.client.get(self.url()), "Kioo kimevunjika")
        self.as_customer("received")
        self.assertEqual(self.part.status, "completed")

    def test_other_people_cannot_touch_it(self):
        self.send()
        self.client.force_login(self.shop.owner)
        for name in ("received", "problem", "cancel_part"):
            with self.subTest(name):
                url = reverse(f"orders:{name}", args=[self.order.number, self.part.pk])
                data = {"problem": "damaged", "text": "x"}
                self.assertEqual(self.client.post(url, data).status_code, 404)
        self.part.refresh_from_db()
        self.assertEqual(self.part.status, "on_the_way")


class StaffTests(TrackingTestCase):
    def late(self):
        return {kind for kind in LABELS if needing(kind).filter(pk=self.part.pk).exists()}

    def test_late_orders_are_flagged(self):
        self.assertEqual(self.late(), set())
        self.wait(hours=25)
        self.assertEqual(self.late(), {"accept"})
        Deadlines(accept_hours=48).save()
        self.assertEqual(self.late(), set())

        self.bring_to(Status.ACCEPTED)
        self.wait(days=4)
        self.assertEqual(self.late(), {"send"})
        self.bring_to(Status.PACKED, Status.ON_THE_WAY)
        self.assertEqual(self.late(), set())
        self.wait(days=8)
        self.assertEqual(self.late(), {"deliver"})
        self.bring_to(Status.DELIVERED)
        self.wait(days=4)
        self.assertEqual(self.late(), {"confirm"})
        self.bring_to(Status.PROBLEM)
        self.assertEqual(self.late(), {"problem"})

    def test_staff_complete_only_what_waits_for_them(self):
        self.send()
        self.bring_to(Status.DELIVERED)
        with self.assertRaises(ValidationError):  # bado ni zamu ya mteja
            complete_by_staff(self.part, self.staff, "Imefika")
        self.wait(days=4)
        with self.assertRaises(PermissionDenied):
            complete_by_staff(self.part, self.shop.owner, "Imefika")

        self.client.force_login(self.staff)
        url = reverse("admin:orders_shoporder_change", args=[self.part.pk])
        self.assertContains(
            self.client.post(url, {"decision": "complete", "note": ""}), "This field is required."
        )
        self.client.post(url, {"decision": "complete", "note": "Tumempigia mteja, amepokea"})
        self.part.refresh_from_db()
        self.assertEqual(self.part.status, "completed")
        self.assertTrue(AuditLog.objects.filter(action="order.completed_by_staff").exists())
        self.assertEqual(self.client.post(url, {"note": "tena"}).status_code, 403)

    def test_staff_pages(self):
        self.wait(hours=25)
        self.client.force_login(self.staff)
        self.assertContains(self.client.get(reverse("admin:index")), "Not accepted in time")
        orders = reverse("admin:orders_shoporder_changelist")
        for query, count in (
            ({"q": self.order.number}, 2),
            ({"q": "0755 000 111"}, 2),
            ({"q": self.shop.name}, 1),
            ({"q": "0799999999"}, 0),
            ({"attention": "accept"}, 2),
            ({"attention": "problem"}, 0),
        ):
            with self.subTest(query):
                page = self.client.get(orders, query)
                self.assertEqual(page.context["cl"].result_count, count)
        page = self.client.get(reverse("admin:orders_shoporder_change", args=[self.part.pk]))
        self.assertContains(page, "Nyegezi")
        self.assertContains(page, "Paid (system)")

    def test_only_admin_changes_deadlines(self):
        url = reverse("admin:orders_deadlines_add")
        data = {"accept_hours": 12, "send_days": 2, "deliver_days": 5, "confirm_days": 3}
        self.client.force_login(self.staff)
        self.assertEqual(self.client.post(url, data).status_code, 403)
        self.client.force_login(
            User.objects.create_user("0700000009", full_name="Admin", role=Role.ADMIN)
        )
        self.client.post(url, data)
        self.assertEqual(Deadlines.current().accept_hours, 12)
        self.assertEqual(self.client.get(url).status_code, 403)

    @override_settings(LANGUAGE_CODE="sw")
    def test_staff_pages_open_in_swahili(self):
        self.client.force_login(self.staff)
        self.assertEqual(self.client.get(reverse("admin:index")).status_code, 200)
