from django.test import TestCase
from django.urls import reverse

from accounts.models import Role, User
from audit.models import AuditLog
from delivery.models import DeliveryRate


class DeliveryRateAdminTests(TestCase):
    def save_rate(self, role):
        user = User.objects.create_user("0700000002", full_name="Mtu", role=role)
        self.client.force_login(user)
        self.client.post(
            reverse("admin:delivery_deliveryrate_add"),
            {"region": "mwanza", "same_region": "3000", "other_region": "12000"},
        )

    def test_staff_set_prices_and_it_is_recorded(self):
        self.save_rate(Role.STAFF)
        self.assertEqual(DeliveryRate.objects.get().region, "mwanza")
        self.assertEqual(AuditLog.objects.get().action, "delivery_rate.saved")

    def test_seller_cannot_set_prices(self):
        self.save_rate(Role.SELLER)
        self.assertFalse(DeliveryRate.objects.exists())
