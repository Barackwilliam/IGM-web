from datetime import timedelta

from django.core.management import call_command
from django.db import connection
from django.test import Client
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone

from accounts.tests.people import verified_user
from approval.services import approve
from catalog.models import Product
from catalog.tests.test_catalog import NIDA, CatalogTestCase
from delivery.models import DeliveryRate
from orders.models import Cart, CartItem
from sellers.services import submit_for_review

PASSWORD = "Siri-ya-majaribio-1"
HTMX = {"HX-Request": "true"}


class CartTests(CatalogTestCase):
    def setUp(self):
        super().setUp()
        self.product = self.approved_product()
        self.medium, self.large = self.product.variants.all()  # 15,000 (5) na 18,000 (3)
        DeliveryRate.objects.create(region="mwanza", same_region=3000, other_region=12000)

    def wholesale_variant(self, **variant):
        shop = self.new_shop("0712000009", "Juma Jumla", "wholesale")
        approve(submit_for_review(shop, national_id=NIDA[::-1]), self.staff)
        type(shop).objects.filter(pk=shop.pk).update(region="arusha")
        product = self.new_product(
            shop, min_order_quantity=10, variants=[{"price": 1000, "stock": 25, **variant}]
        )
        Product.objects.filter(pk=product.pk).update(status=Product.Status.APPROVED)
        return product.variants.get()

    def add(self, variant, client=None, **extra):
        return (client or self.client).post(
            reverse("orders:add"), {"option": variant.pk}, headers=HTMX, **extra
        )

    def change(self, item, client=None, **data):
        url = reverse("orders:quantity", args=[item.pk])
        return (client or self.client).post(url, data, headers=HTMX)

    def deliver_to(self, region):
        return self.client.post(reverse("orders:region"), {"region": region})

    def cart(self):
        return self.client.get(reverse("orders:cart"))

    def summary(self):
        return self.cart().context["summary"]

    def quantities(self):
        return dict(CartItem.objects.values_list("variant", "quantity"))

    def test_visitor_fills_a_cart(self):
        self.assertContains(self.cart(), "Nothing here yet")
        self.assertContains(self.add(self.medium), "It is in your cart")
        self.add(self.medium)
        self.add(self.large)
        self.assertEqual(self.quantities(), {self.medium.pk: 2, self.large.pk: 1})
        self.assertEqual(self.summary().products, 48000)

    def test_empty_cart_suggests_products(self):
        self.assertContains(self.client.get(reverse("orders:cart")), self.product.name)

    def test_adding_without_javascript_opens_the_cart(self):
        response = self.client.post(reverse("orders:add"), {"option": self.medium.pk})
        self.assertRedirects(response, reverse("orders:cart"))

    def test_only_visible_products_can_be_added(self):
        for option in ("", "abc", "999999"):
            with self.subTest(option):
                response = self.client.post(reverse("orders:add"), {"option": option})
                self.assertEqual(response.status_code, 404)
        Product.objects.update(status=Product.Status.PENDING)
        self.assertEqual(self.add(self.medium).status_code, 404)
        self.assertFalse(Cart.objects.exists())

    def test_quantity_stays_between_minimum_and_stock(self):
        bulk = self.wholesale_variant()
        self.add(bulk)
        item = CartItem.objects.get()
        self.assertEqual(item.quantity, 10)
        for quantity, message in (
            ("26", "Only 25 left"),
            ("9", "Sold from 10 pieces"),
            ("0", "greater than or equal to 1"),
            ("abc", "whole number"),
        ):
            with self.subTest(quantity):
                self.assertContains(self.change(item, quantity=quantity), message)
                self.assertEqual(self.quantities(), {bulk.pk: 10})
        self.change(item, step="11", quantity="10")
        self.assertEqual(self.quantities(), {bulk.pk: 11})

    def test_stock_below_minimum_cannot_be_bought(self):
        bulk = self.wholesale_variant(stock=9)
        self.assertContains(self.add(bulk), "Out of stock")
        self.assertFalse(CartItem.objects.exists())
        page = self.client.get(reverse("store:product", args=[bulk.product_id]))
        self.assertContains(page, "Out of stock")

    def test_delivery_is_charged_once_per_shop(self):
        bulk = self.wholesale_variant()
        for variant in (self.medium, self.large, bulk):
            self.add(variant)
        self.assertEqual(self.summary().delivery, 0)
        self.deliver_to("mwanza")
        summary = self.summary()
        self.assertEqual([group.delivery for group in summary.groups], [3000, 12000])
        self.assertEqual(summary.total, 15000 + 18000 + 10 * 1000 + 3000 + 12000)

    def test_region_without_a_price_is_refused(self):
        self.assertEqual(self.deliver_to("tanga").status_code, 404)

    def test_new_price_is_used_and_shown(self):
        self.add(self.medium)
        self.product.variants.filter(pk=self.medium.pk).update(price=17000)
        page = self.cart()
        self.assertContains(page, "It was TSh 15,000")
        self.assertEqual(page.context["summary"].products, 17000)
        self.change(CartItem.objects.get(), quantity="2")
        self.assertNotContains(self.cart(), "The price has changed")

    def test_cart_says_when_stock_drops(self):
        self.add(self.large)
        self.add(self.large)
        self.product.variants.update(stock=1)
        self.assertContains(self.cart(), "Only 1 left")
        self.product.variants.update(stock=0)
        page = self.cart()
        self.assertContains(page, "Out of stock")
        self.assertTrue(page.context["summary"].has_problems)
        self.assertEqual(page.context["summary"].total, 0)

    def test_hidden_product_is_not_charged(self):
        self.add(self.medium)
        self.deliver_to("mwanza")
        Product.objects.update(status=Product.Status.PENDING)
        page = self.cart()
        self.assertContains(page, "No longer sold")
        self.assertEqual(page.context["summary"].total, 0)

    def test_carts_are_private(self):
        self.add(self.medium)
        item = CartItem.objects.get()
        stranger = Client()
        self.add(self.large, stranger)
        self.assertEqual(self.change(item, stranger, quantity="3").status_code, 404)
        remove = reverse("orders:remove", args=[item.pk])
        self.assertEqual(stranger.post(remove).status_code, 404)
        self.assertEqual(Client().post(remove).status_code, 404)
        self.assertEqual(self.quantities()[self.medium.pk], 1)

    def test_remove(self):
        self.add(self.medium)
        self.client.post(reverse("orders:remove", args=[CartItem.objects.get().pk]))
        self.assertContains(self.cart(), "Nothing here yet")

    def test_cart_survives_login(self):
        customer = verified_user("0755000111", PASSWORD, full_name="Juma")
        saved = Cart.objects.create(customer=customer)
        saved.items.create(variant=self.medium, quantity=1, seen_price=15000)
        for variant in (self.medium, self.medium, self.large):
            self.add(variant)
        self.deliver_to("mwanza")
        self.client.post(reverse("login"), {"username": "0755000111", "password": PASSWORD})
        cart = Cart.objects.get()
        self.assertEqual((cart.customer, cart.region), (customer, "mwanza"))
        self.assertEqual(self.quantities(), {self.medium.pk: 2, self.large.pk: 1})
        self.client.logout()
        self.assertContains(self.cart(), "Nothing here yet")

    def test_old_guest_carts_are_deleted(self):
        customer = verified_user("0755000111", full_name="Juma")
        old, recent = Cart.objects.create(), Cart.objects.create()
        kept = Cart.objects.create(customer=customer)
        long_ago = timezone.now() - timedelta(days=31)
        Cart.objects.exclude(pk=recent.pk).update(updated_at=long_ago)
        call_command("clear_guest_carts", verbosity=0)
        self.assertEqual(set(Cart.objects.all()), {recent, kept})
        self.assertFalse(Cart.objects.filter(pk=old.pk).exists())

    def test_queries_do_not_grow_with_products(self):
        def count_queries():
            with CaptureQueriesContext(connection) as queries:
                self.cart()
            return len(queries)

        self.add(self.medium)
        before = count_queries()
        self.add(self.large)
        self.add(self.wholesale_variant())
        self.assertEqual(count_queries(), before)
