from django.core.cache import cache
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from accounts.models import User
from approval.services import approve
from catalog.models import Category, Product
from catalog.services import add_variant
from catalog.tests.test_catalog import NIDA, T_SHIRT, CatalogTestCase
from sellers.services import submit_for_review


class StorefrontTests(CatalogTestCase):
    def setUp(self):
        super().setUp()
        self.product = self.approved_product()

    def publish(self, **changes):
        product = self.new_product(**changes.pop("create", {}))
        Product.objects.filter(pk=product.pk).update(status=Product.Status.APPROVED, **changes)
        return product

    def found(self, **params):
        response = self.client.get(reverse("store:search"), params)
        return {product.pk for product in response.context["page"]}

    def product_page(self, **headers):
        return self.client.get(reverse("store:product", args=[self.product.pk]), headers=headers)

    def test_anyone_can_browse(self):
        for page in (
            self.client.get(reverse("store:home")),
            self.client.get(reverse("store:search")),
            self.product_page(),
        ):
            self.assertContains(page, "T-shirt")
            self.assertContains(page, "TSh 15,000")

    def test_hidden_products_never_appear(self):
        def hide_product():
            Product.objects.update(status=Product.Status.PENDING)

        def reject_shop():
            Product.objects.update(status=Product.Status.APPROVED)
            type(self.shop).objects.update(status=self.shop.Status.REJECTED)

        def disable_owner():
            type(self.shop).objects.update(status=self.shop.Status.APPROVED)
            User.objects.filter(pk=self.shop.owner_id).update(is_active=False)

        for hide in (hide_product, reject_shop, disable_owner):
            with self.subTest(hide.__name__):
                hide()
                self.assertNotContains(self.client.get(reverse("store:home")), "T-shirt")
                self.assertEqual(self.found(), set())
                self.assertEqual(self.found(shop=self.shop.pk), set())
                self.assertEqual(self.product_page().status_code, 404)

    def test_search_words(self):
        shirts = {self.product.pk}
        for text, expected in (
            ("SHIRT", shirts),
            ("nguo", shirts),  # category kwa Kiswahili
            ("asha shirt", shirts),
            ("shirt simu", set()),
        ):
            with self.subTest(text):
                self.assertEqual(self.found(q=text), expected)

    def test_misspelled_word_still_finds_products(self):
        cache.clear()
        page = self.client.get(reverse("store:search"), {"q": "t-shrit"})
        self.assertEqual([product.pk for product in page.context["page"]], [self.product.pk])
        self.assertContains(page, "Nothing matches")

    def test_sorting(self):
        cheap = self.publish(create={"variants": [{"price": 500, "stock": 1}]})
        dear = self.publish(create={"variants": [{"price": 900_000, "stock": 1}]})
        for sort, first in (("cheap", cheap), ("expensive", dear), ("new", dear)):
            page = self.client.get(reverse("store:search"), {"sort": sort}).context["page"]
            self.assertEqual(page[0].pk, first.pk, sort)

    def test_suggestions_while_typing(self):
        def suggested(text):
            return self.client.get(reverse("store:suggest"), {"q": text})

        self.assertContains(suggested("shir"), reverse("store:product", args=[self.product.pk]))
        self.assertContains(suggested(self.shop.name[:4]), f"?shop={self.shop.pk}")
        self.assertNotContains(suggested("s"), "T-shirt")
        Product.objects.update(status=Product.Status.PENDING)
        self.assertNotContains(suggested("shir"), "T-shirt")
        self.assertNotContains(suggested(self.shop.name[:4]), f"?shop={self.shop.pk}")

    def test_only_products_without_options_are_added_from_a_card(self):
        self.assertNotContains(self.client.get(reverse("store:search")), "data-add-to-cart")
        single = self.publish(create={"variants": [{"price": 500, "stock": 1}]})
        page = self.client.get(reverse("store:search"))
        self.assertContains(page, f'name="option" value="{single.variants.get().pk}"')

    def test_filters(self):
        dresses = Category.objects.create(name_en="Dresses", name_sw="Magauni", parent=self.clothes)
        dress = self.publish(category=dresses).pk
        other_shop = self.new_shop("0712000009", "Juma Jumla", "wholesale")
        approve(submit_for_review(other_shop, national_id=NIDA[::-1]), self.staff)
        bulk = self.publish(
            create={
                "shop": other_shop,
                "min_order_quantity": 10,
                "variants": [{"price": 90000, "stock": 50}],
            }
        ).pk
        type(self.shop).objects.filter(pk=other_shop.pk).update(region="arusha")
        shirt = self.product.pk
        for params, expected in (
            ({"category": self.clothes.pk}, {shirt, dress, bulk}),
            ({"region": "arusha"}, {bulk}),
            ({"type": "retail"}, {shirt, dress}),
            ({"max_price": 20000}, {shirt, dress}),
            ({"shop": other_shop.pk}, {bulk}),
            ({"region": "haipo", "max_price": "x", "category": "999"}, {shirt, dress, bulk}),
        ):
            with self.subTest(params):
                self.assertEqual(self.found(**params), expected)

    def test_first_option_in_stock_is_chosen(self):
        self.product.variants.update(stock=0)
        self.assertContains(self.product_page(), "Out of stock")
        large = add_variant(self.product, size="L", price=21000, stock=2)
        self.assertEqual(self.product_page().context["chosen"], large)

    def test_private_details_stay_private(self):
        type(self.shop).objects.update(latitude="-2.516400", longitude="32.917500")
        page = self.product_page()
        for secret in (NIDA, "712345678", "2.5164", "32.9175"):
            self.assertNotContains(page, secret)

    def test_area_only_shop_never_shows_its_exact_place(self):
        shops = type(self.shop).objects
        shops.update(latitude="-2.516400", longitude="32.917500", show_exact_location=False)
        page = self.client.get(reverse("store:shops"))
        self.assertContains(page, "-2.52")
        for secret in ("2.5164", "32.9175"):
            self.assertNotContains(page, secret)
        shops.update(show_exact_location=True)
        self.assertContains(self.client.get(reverse("store:shops")), "-2.5164")

    def test_shops_page_lists_only_shops_that_sell(self):
        def shown(**params):
            page = self.client.get(reverse("store:shops"), params)
            return [shop.product_count for shop in page.context["shops"]]

        self.publish()
        self.assertEqual(shown(), [2])
        self.assertEqual(shown(region="haipo"), [2])
        self.assertEqual(shown(region="arusha"), [])
        Product.objects.update(status=Product.Status.PENDING)
        self.assertEqual(shown(), [])

    def test_home_shows_a_photo_for_each_category(self):
        cover = self.product.images.first().thumbnail
        self.assertEqual(
            [category.cover for category in self.client.get("/").context["categories"]],
            [cover.name],
        )

    def test_similar_products_leave_out_this_one(self):
        other = self.publish()
        self.assertEqual(list(self.product_page().context["similar"]), [other])

    def test_english_until_the_visitor_chooses(self):
        page = self.client.get("/", headers={"accept-language": "sw"})
        self.assertContains(page, '<html lang="en"')
        self.client.post(reverse("set_language"), {"language": "sw", "next": "/"})
        self.assertContains(self.client.get("/"), '<html lang="sw"')

    def test_back_returns_to_same_results(self):
        search = reverse("store:search")
        for came_from, expected in (
            (f"http://testserver{search}?q=shirt", f"{search}?q=shirt"),
            (f"http://evil.example{search}?q=shirt", search),
            ("", search),
        ):
            with self.subTest(came_from):
                self.assertEqual(self.product_page(referer=came_from).context["back_url"], expected)

    def test_queries_do_not_grow_with_products(self):
        def count_queries():
            with CaptureQueriesContext(connection) as queries:
                self.client.get(reverse("store:search"))
            return len(queries)

        before = count_queries()
        for _ in range(5):
            self.publish(create={"variants": T_SHIRT})
        self.assertEqual(count_queries(), before)
