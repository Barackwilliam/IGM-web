import re
import uuid
from datetime import timedelta
from decimal import Decimal
from threading import Barrier, Thread

from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.db import connection
from django.test import TransactionTestCase, skipUnlessDBFeature
from django.urls import reverse
from django.utils import timezone

from accounts.models import User
from accounts.tests.people import verified_user
from approval.services import approve
from catalog.models import Category, Product, ProductVariant
from catalog.services import set_price_and_stock
from catalog.tests.test_catalog import NIDA, CatalogTestCase
from delivery.models import Address, DeliveryRate
from orders.cart import add_to_cart
from orders.models import Cart, Order, ShopOrder, StatusChange
from orders.services import cancel_unpaid, change_status, place_order
from sellers.models import Shop
from sellers.services import submit_for_review

DESTINATION = {
    "recipient": "Juma Bakari",
    "phone": "0755 000 111",
    "region": "mwanza",
    "street": "Nyegezi",
    "landmark": "Karibu na stendi",
}


class OrderTestCase(CatalogTestCase):
    def setUp(self):
        super().setUp()
        self.product = self.approved_product()
        self.medium, self.large = self.product.variants.all()  # 15,000 (5) na 18,000 (3)
        DeliveryRate.objects.create(region="mwanza", same_region=3000, other_region=12000)
        self.customer = verified_user("0755000111", full_name="Juma")
        self.client.force_login(self.customer)
        self.cart = Cart.objects.create(customer=self.customer, region="mwanza")

    def second_shop_variant(self):
        shop = self.new_shop("0712000009", "Juma Jumla", "wholesale")
        approve(submit_for_review(shop, national_id=NIDA[::-1]), self.staff)
        Shop.objects.filter(pk=shop.pk).update(region="arusha")
        product = self.new_product(
            shop, min_order_quantity=10, variants=[{"price": 1000, "stock": 25}]
        )
        Product.objects.filter(pk=product.pk).update(status=Product.Status.APPROVED)
        return product.variants.get()

    def checkout(self, **data):
        """Kama mteja: anafungua ukurasa, kisha anatuma kilichomo."""
        page = self.client.get(reverse("orders:checkout"))
        hidden = dict(
            re.findall(r'name="(checkout_key|seen_total)" value="([^"]+)"', str(page.content))
        )
        return self.client.post(reverse("orders:checkout"), {**DESTINATION, **hidden, **data})

    def place(self, *variants, **data):
        for variant in variants:
            add_to_cart(self.cart, variant)
        self.checkout(**data)
        return Order.objects.first()

    def stock(self, variant):
        return ProductVariant.objects.get(pk=variant.pk).stock


class CheckoutTests(OrderTestCase):
    def test_order_is_split_per_shop(self):
        bulk = self.second_shop_variant()
        order = self.place(self.medium, self.medium, bulk)
        self.assertEqual(order.total, 2 * 15000 + 3000 + 10 * 1000 + 12000)
        self.assertEqual((order.phone, order.street), ("+255755000111", "Nyegezi"))
        parts = order.shop_orders.all()
        self.assertEqual([part.delivery_price for part in parts], [3000, 12000])
        self.assertEqual([part.items.get().quantity for part in parts], [2, 10])
        self.assertEqual((self.stock(self.medium), self.stock(bulk)), (3, 15))
        self.assertFalse(self.cart.items.exists())
        self.assertEqual(StatusChange.objects.filter(actor=self.customer).count(), 2)

    def test_login_is_required(self):
        self.client.logout()
        url = reverse("orders:checkout")
        self.assertRedirects(self.client.get(url), f"{reverse('login')}?next={url}")

    def test_same_form_sent_twice_gives_one_order(self):
        key = uuid.uuid4()
        first = self.place(self.medium, checkout_key=key)
        response = self.client.post(
            reverse("orders:checkout"), {**DESTINATION, "checkout_key": key, "seen_total": "18000"}
        )
        self.assertRedirects(response, reverse("payments:pay", args=[first.number]))
        self.assertEqual(Order.objects.count(), 1)
        self.assertEqual(self.stock(self.medium), 4)

    def test_customer_must_have_seen_the_total(self):
        add_to_cart(self.cart, self.medium)
        for seen_total in ("17999", "", "abc"):
            with self.subTest(seen_total):
                response = self.checkout(seen_total=seen_total)
                self.assertEqual(response.status_code, 200)
        self.assertContains(self.checkout(seen_total="1"), "The total has changed")
        self.assertFalse(Order.objects.exists())
        self.assertEqual(self.stock(self.medium), 5)

    def test_region_changes_the_total(self):
        DeliveryRate.objects.create(region="arusha", same_region=2000, other_region=9000)
        add_to_cart(self.cart, self.medium)
        page = self.client.get(reverse("orders:checkout"), {"region": "arusha"})
        self.assertContains(page, "TSh 24,000")
        self.assertContains(self.checkout(region="arusha"), "The total has changed")
        self.assertEqual(self.checkout(region="tanga").status_code, 200)
        self.assertFalse(Order.objects.exists())

    def test_sold_out_product_returns_to_the_cart(self):
        add_to_cart(self.cart, self.medium)
        self.product.variants.update(stock=0)
        self.assertRedirects(self.client.get(reverse("orders:checkout")), reverse("orders:cart"))
        self.assertRedirects(self.checkout(checkout_key=uuid.uuid4()), reverse("orders:cart"))
        self.assertFalse(Order.objects.exists())

    def test_seller_cannot_buy_from_own_shop(self):
        self.client.force_login(self.shop.owner)
        cart = Cart.objects.create(customer=self.shop.owner, region="mwanza")
        add_to_cart(cart, self.medium)
        self.assertContains(self.checkout(), "You cannot buy from your own shop.")

    def test_address_is_remembered_once(self):
        for _ in range(2):
            self.place(self.medium)
        address = Address.objects.get()
        add_to_cart(self.cart, self.medium)
        self.assertContains(self.client.get(reverse("orders:checkout")), 'value="Nyegezi"')
        blank = self.client.get(reverse("orders:checkout"), {"address": ""})
        self.assertNotContains(blank, 'value="Nyegezi"')
        self.client.post(reverse("orders:forget_address", args=[address.pk]))
        self.assertFalse(Address.objects.exists())


class OrderTests(OrderTestCase):
    def test_order_keeps_what_was_bought(self):
        order = self.place(self.medium)
        set_price_and_stock(self.medium, price=99000, stock=9)
        self.edit(self.product, name="Jina jipya")
        page = self.client.get(reverse("orders:order", args=[order.number]))
        self.assertContains(page, "T-shirt")
        self.assertContains(page, "TSh 15,000")
        self.assertNotContains(page, "Jina jipya")

    def test_orders_are_private(self):
        order = self.place(self.medium)
        address = Address.objects.get()
        self.client.force_login(User.objects.create_user("0755000222", full_name="Mgeni"))
        self.assertNotContains(self.client.get(reverse("orders:list")), order.number)
        self.assertEqual(
            self.client.get(reverse("orders:order", args=[order.number])).status_code, 404
        )
        for url in (
            reverse("orders:cancel", args=[order.number]),
            reverse("orders:again", args=[order.number]),
            reverse("orders:forget_address", args=[address.pk]),
        ):
            with self.subTest(url):
                self.assertEqual(self.client.post(url).status_code, 404)

    def test_cancel_returns_stock_once(self):
        order = self.place(self.medium)
        for _ in range(2):
            self.client.post(reverse("orders:cancel", args=[order.number]))
        self.assertEqual(self.stock(self.medium), 5)
        change = StatusChange.objects.last()
        self.assertEqual((change.to_status, change.actor), ("cancelled", self.customer))
        self.assertEqual(StatusChange.objects.count(), 2)

    def test_unpaid_order_expires(self):
        order = self.place(self.medium)
        call_command("cancel_expired_orders", verbosity=0)
        self.assertEqual(self.stock(self.medium), 4)
        Order.objects.update(pay_before=timezone.now() - timedelta(seconds=1))
        call_command("cancel_expired_orders", verbosity=0)
        self.assertEqual(self.stock(self.medium), 5)
        self.assertEqual(order.shop_orders.get().status, "cancelled")
        self.assertIsNone(StatusChange.objects.last().actor)

    def test_products_go_back_to_the_cart(self):
        order = self.place(self.medium, self.medium, self.large)
        cancel_unpaid(order)
        add_to_cart(self.cart, self.large)
        self.client.post(reverse("orders:again", args=[order.number]))
        quantities = dict(self.cart.items.values_list("variant", "quantity"))
        self.assertEqual(quantities, {self.medium.pk: 2, self.large.pk: 1})

    def test_only_allowed_steps(self):
        order = self.place(self.medium)
        cancel_unpaid(order)
        with self.assertRaises(ValidationError):
            change_status(order.shop_orders.get(), ShopOrder.Status.AWAITING_PAYMENT)

    def test_history_cannot_be_changed(self):
        self.place(self.medium)
        change = StatusChange.objects.get()
        for attempt in (change.save, change.delete, StatusChange.objects.all().delete):
            with self.assertRaises(TypeError):
                attempt()

    def test_seller_saving_an_old_page_keeps_sales(self):
        self.place(self.medium)  # stock 5 -> 4, muuzaji bado anaona 5
        set_price_and_stock(self.medium, price=16000, stock=5, seen_stock=5)
        self.assertEqual(self.stock(self.medium), 4)
        set_price_and_stock(self.medium, price=16000, stock=15, seen_stock=5)
        self.assertEqual(self.stock(self.medium), 14)


@skipUnlessDBFeature("has_select_for_update")
class SameMomentTests(TransactionTestCase):
    """Wateja wawili kwa wakati mmoja. Postgres tu: SQLite haina lock za mistari."""

    def setUp(self):
        owner = verified_user("0712345678", full_name="Asha")
        shop = Shop.objects.create(owner=owner, name="Asha", region="mwanza", status="approved")
        clothes = Category.objects.create(name_en="Clothes", name_sw="Nguo")
        product = Product.objects.create(
            shop=shop, category=clothes, name="T-shirt", status="approved"
        )
        self.variants = [
            product.variants.create(size=size, price=15000, stock=1) for size in ("M", "L")
        ]
        DeliveryRate.objects.create(region="mwanza", same_region=3000, other_region=12000)

    def customer(self, phone, variants):
        customer = verified_user(phone, full_name="Juma")
        cart = Cart.objects.create(customer=customer, region="mwanza")
        for variant in variants:
            add_to_cart(cart, variant)
        return customer

    def together(self, *orders):
        results, start = [], Barrier(len(orders))

        def place(customer, key, total):
            start.wait()
            try:
                address = Address(customer=customer, **DESTINATION)
                order = place_order(customer, address, checkout_key=key, seen_total=total)
                results.append(order.pk)
            except ValidationError:
                results.append(None)
            finally:
                connection.close()

        threads = [Thread(target=place, args=order) for order in orders]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        return results

    def test_last_item_is_sold_once(self):
        both = [
            self.customer("0755000111", self.variants),
            self.customer("0755000222", self.variants[::-1]),
        ]
        results = self.together(*((c, uuid.uuid4(), Decimal(33000)) for c in both))
        self.assertEqual(sum(result is None for result in results), 1)
        self.assertEqual(Order.objects.count(), 1)
        self.assertEqual(set(ProductVariant.objects.values_list("stock", flat=True)), {0})

    def test_double_press_gives_one_order(self):
        customer, key = self.customer("0755000111", self.variants), uuid.uuid4()
        results = self.together(*[(customer, key, Decimal(33000))] * 2)
        self.assertEqual(results[0], results[1])
        self.assertEqual(Order.objects.count(), 1)
