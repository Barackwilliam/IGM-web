import csv
from datetime import date, timedelta
from decimal import Decimal
from io import StringIO

from django.test import SimpleTestCase
from django.urls import reverse
from django.utils import timezone

from audit.models import AuditLog
from ledger.models import Entry
from ledger.services import balances
from orders.models import Commission, Order, ShopOrder
from orders.services import cancel_part, confirm_received
from orders.tests.test_tracking import TrackingTestCase
from reports import services
from reports.chart import sales_chart
from reports.export import write_csv
from reports.period import Period, last_days

PAGE = reverse("reports:reports")


class ReportTests(TrackingTestCase):
    """Order moja: 15,000 (duka la kwanza) na 10,000 (la pili), pamoja na delivery."""

    def setUp(self):
        Commission(percent=10).save()
        super().setUp()
        self.month = last_days(30)

    def rows(self):
        file = StringIO()
        write_csv(file, self.month)
        return list(csv.DictReader(StringIO(file.getvalue().lstrip("\ufeff"))))

    def service(self, shop):
        return next(row for row in services.shop_service(self.month) if row["name"] == shop.name)

    def test_totals_come_from_the_ledger(self):
        totals = services.totals(self.month)
        self.assertEqual((totals["sales"], totals["orders"]), (25000, 1))
        self.assertEqual(totals["commission"], 0)  # bado haijakamilika
        self.send()
        confirm_received(self.part, self.customer)
        commission = services.totals(self.month)["commission"]
        self.assertEqual(commission, 1500)
        self.assertEqual(commission, balances(Entry.objects.all())["commission"])

    def test_cancelled_part_is_not_a_sale(self):
        cancel_part(self.part, self.shop.owner, ShopOrder.CancelReason.SOLD_OUT)
        self.assertEqual(services.totals(self.month)["sales"], 10000)
        shops = [row["shop"] for row in services.best_products(self.month)]
        self.assertEqual(shops, [self.other_part.shop.name])
        self.assertEqual(self.service(self.shop)["cancelled"], 1)

    def test_customer_cancelling_is_not_the_shops_fault(self):
        cancel_part(self.part, self.customer, ShopOrder.CancelReason.CUSTOMER)
        self.assertEqual(self.service(self.shop)["faults"], 0)

    def test_every_list_adds_up_to_the_sales(self):
        sales = services.totals(self.month)["sales"]
        for rows in (
            services.best_shops(self.month),
            services.best_products(self.month),
            services.regions(self.month),
            sales_chart(self.month)["bars"],
        ):
            self.assertEqual(sum(row["amount"] for row in rows), sales)

    def test_change_from_the_days_before(self):
        self.assertIsNone(services.compared(self.month)["sales"]["change"])
        Order.objects.update(paid_at=timezone.now() - timedelta(days=30))
        self.assertEqual(services.compared(self.month)["sales"]["change"], -100)

    def test_last_day_counts_until_midnight(self):
        today = timezone.localdate()
        late = Period(today, today).end - timedelta(seconds=1)
        Order.objects.update(paid_at=late)
        self.assertEqual(services.totals(Period(today, today))["orders"], 1)
        tomorrow = today + timedelta(days=1)
        self.assertEqual(services.totals(Period(tomorrow, tomorrow))["orders"], 0)

    def test_late_shops_are_counted(self):
        self.assertEqual(self.service(self.shop)["faults"], 0)
        self.wait(days=2)  # muda wa kukubali ni saa 24, wa kutuma ni siku 3
        self.assertEqual(self.service(self.shop)["late_to_accept"], 1)
        self.assertEqual(self.service(self.shop)["late_to_send"], 0)
        self.send()
        self.assertEqual(self.service(self.shop)["late_to_accept"], 1)

    def test_only_staff_can_open(self):
        for name in ("reports", "export"):
            url = reverse(f"reports:{name}")
            for user in (self.customer, self.shop.owner):
                self.client.force_login(user)
                self.assertEqual(self.client.get(url).status_code, 302)
            self.client.force_login(self.staff)
            self.assertEqual(self.client.get(url).status_code, 200)

    def test_page_and_wrong_dates(self):
        self.client.force_login(self.staff)
        self.assertContains(self.client.get(PAGE), "TSh 25,000")
        today = str(timezone.localdate())
        wrong = self.client.get(PAGE, {"first": today, "last": "2020-01-01"})
        self.assertContains(wrong, "The first day must come before the last day.")
        long = self.client.get(PAGE, {"first": "2000-01-01", "last": today})
        self.assertContains(long, "Choose two years or less.")
        for dates in ({"first": "x", "last": today}, {"first": "2020-01-01", "last": "2020-01-02"}):
            self.assertEqual(self.client.get(PAGE, dates).status_code, 200)

    def test_file_for_the_accountant(self):
        self.send()
        confirm_received(self.part, self.customer)
        row = next(row for row in self.rows() if row["Shop"] == self.shop.name)
        self.assertEqual(Decimal(row["Products paid"]), 15000)
        self.assertEqual(Decimal(row["Commission"]), 1500)
        self.assertEqual(Decimal(row["Released to the shop"]), self.part.shop_share)
        self.assertNotIn(self.customer.phone, str(self.rows()))

    def test_file_is_safe_in_excel_and_recorded(self):
        type(self.shop).objects.filter(pk=self.shop.pk).update(name="=1+1")
        self.assertIn("'=1+1", [row["Shop"] for row in self.rows()])
        self.client.force_login(self.staff)
        self.client.get(reverse("reports:export"))
        self.assertEqual(AuditLog.objects.filter(action="reports.exported").count(), 1)


class ChartTests(TrackingTestCase):
    def test_long_periods_use_weeks_and_months(self):
        today = timezone.localdate()
        for days, title in (
            (31, "day"),
            (32, "week"),
            (183, "week"),
            (184, "month"),
            (700, "month"),
        ):
            chart = sales_chart(last_days(days))
            self.assertEqual(chart["title"], f"Sales by {title}")
            self.assertEqual(sum(bar["amount"] for bar in chart["bars"]), 25000)
            self.assertLessEqual(chart["bars"][-1]["start"], today)
            self.assertEqual(chart["top"], 50000)

    def test_empty_chart(self):
        chart = sales_chart(Period(date(2020, 1, 1), date(2020, 1, 7)))
        self.assertEqual({bar["height"] for bar in chart["bars"]}, {0})


class PeriodTests(SimpleTestCase):
    def test_period_before_has_the_same_length(self):
        before = Period(date(2026, 3, 1), date(2026, 3, 31)).before()
        self.assertEqual((before.first, before.last), (date(2026, 1, 29), date(2026, 2, 28)))
