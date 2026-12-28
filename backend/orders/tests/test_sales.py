from datetime import timedelta

from django.urls import reverse
from django.utils import timezone

from orders.models import Order
from orders.sales import best_sellers, daily_sales, sales_since
from orders.services import cancel_part, mark_paid

from .test_shop_orders import ShopOrderTestCase


class SalesTests(ShopOrderTestCase):
    def sales(self):
        return sales_since(self.shop, timezone.now() - timedelta(days=30))

    def test_only_paid_sales_of_this_shop_count(self):
        self.assertEqual(self.sales(), 0)
        mark_paid(self.order)
        self.assertEqual(self.sales(), 15000)
        best = best_sellers(self.shop, timezone.now() - timedelta(days=30))
        self.assertEqual([(row["product_name"], row["sold"]) for row in best], [("T-shirt", 1)])

    def test_old_and_cancelled_sales_do_not_count(self):
        mark_paid(self.order)
        Order.objects.update(paid_at=timezone.now() - timedelta(days=31))
        self.assertEqual(self.sales(), 0)
        Order.objects.update(paid_at=timezone.now())
        self.part.refresh_from_db()
        cancel_part(self.part, self.shop.owner, "sold_out")
        self.assertEqual(self.sales(), 0)

    def test_chart_has_every_day_and_only_paid_sales(self):
        self.assertEqual({bar["height"] for bar in daily_sales(self.shop, 14)}, {0})
        mark_paid(self.order)
        Order.objects.update(paid_at=timezone.now() - timedelta(days=2))
        chart = daily_sales(self.shop, 14)
        self.assertEqual(len(chart), 14)
        self.assertEqual((chart[-3]["amount"], chart[-3]["height"]), (15000, 100))
        self.assertEqual(sum(bar["amount"] for bar in chart), 15000)

    def test_seller_sees_sales_on_the_first_page(self):
        mark_paid(self.order)
        page = self.client.get(reverse("sellers:home"))
        self.assertContains(page, "TSh 15,000")
        self.assertNotContains(page, self.other_part.shop.name)
