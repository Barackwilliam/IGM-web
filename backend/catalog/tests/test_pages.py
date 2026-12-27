from unittest.mock import patch

from django.core.exceptions import ValidationError
from django.db import connection
from django.test import override_settings
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from approval.services import reject
from assistant.drafting import Suggestion
from catalog.models import Product
from catalog.services import add_image, submit_product
from catalog.tests.photos import photo
from catalog.tests.test_catalog import CatalogTestCase

HTMX = {"HX-Request": "true"}


class ProductPageTestCase(CatalogTestCase):
    def setUp(self):
        super().setUp()
        self.client.force_login(self.shop.owner)

    def form(self, **changes):
        return {
            "photos": [photo()],
            "name": "Samsung A15",
            "description": "Imetumika miezi 3",
            "category": self.clothes.pk,
            "options-TOTAL_FORMS": 1,
            "options-INITIAL_FORMS": 0,
            "options-0-price": "350,000",
            "options-0-stock": 1,
            "checked": "on",
            **changes,
        }

    def add(self, headers=HTMX, **changes):
        return self.client.post(reverse("catalog:add"), self.form(**changes), headers=headers)

    def post(self, page, *args, **data):
        return self.client.post(reverse(f"catalog:{page}", args=args), data, follow=True)


class AddProductTests(ProductPageTestCase):
    def test_product_waits_for_shop_approval(self):
        response = self.add()
        self.assertEqual(response.headers["HX-Redirect"], reverse("catalog:list"))
        product = Product.objects.get()
        self.assertEqual((product.shop, product.status), (self.shop, Product.Status.DRAFT))
        self.assertEqual((product.variants.get().price, product.images.count()), (350000, 1))

    def test_approved_shop_sends_product_for_checking(self):
        self.approve_shop()
        self.add()
        self.assertEqual(Product.objects.get().status, Product.Status.PENDING)

    def test_works_without_htmx(self):
        self.assertRedirects(self.add(headers={}), reverse("catalog:list"))

    def test_sizes_and_colours(self):
        self.add(
            **{
                "options-TOTAL_FORMS": 3,  # ya katikati iliondolewa kwenye ukurasa
                "options-0-size": "M",
                "options-2-size": "L",
                "options-2-price": "20000",
                "options-2-stock": "4",
            }
        )
        sizes = Product.objects.get().variants.values_list("size", "price", "stock")
        self.assertEqual(list(sizes), [("M", 350000, 1), ("L", 20000, 4)])

    def test_mistakes_are_explained_and_nothing_is_saved(self):
        broken = photo()
        broken.file.truncate(40)
        for change, message in (
            ({"photos": []}, "Add at least one photo."),
            ({"photos": [photo() for _ in range(7)]}, "up to 6 photos"),
            ({"photos": [photo(), broken]}, "This photo cannot be read."),
            ({"checked": ""}, "This field is required."),
            ({"options-0-price": "15.000"}, "Write the full price"),
            ({"options-0-price": "0"}, "greater than or equal to 1"),
            ({"category": 999}, "Select a valid choice."),
        ):
            with self.subTest(message):
                response = self.add(**change)
                self.assertContains(response, message)
                self.assertNotContains(response, "<html")
        self.assertFalse(Product.objects.exists())

    def test_wholesale_needs_smallest_order(self):
        shop = self.new_shop("0755555555", "Jumla", "wholesale")
        self.client.force_login(shop.owner)
        self.assertContains(self.add(), "This field is required.")
        self.add(min_order_quantity="12")
        self.assertEqual(shop.products.get().min_order_quantity, 12)


class ManageProductTests(ProductPageTestCase):
    def setUp(self):
        super().setUp()
        self.product = self.approved_product()
        self.first, self.second = self.product.variants.all()

    def status(self):
        self.product.refresh_from_db()
        return self.product.status

    def test_price_and_stock_need_no_review(self):
        data = {}
        for variant in (self.first, self.second):
            data |= {f"option-{variant.pk}-price": "9,500", f"option-{variant.pk}-stock": "7"}
        self.assertContains(self.post("product", self.product.pk, **data), "9,500")
        self.first.refresh_from_db()
        self.assertEqual((self.first.price, self.first.stock), (9500, 7))
        self.assertEqual(self.status(), Product.Status.APPROVED)

    def test_changing_details_needs_review(self):
        details = {"name": "Kitu kingine", "description": "Pamba", "category": self.clothes.pk}
        self.post("edit", self.product.pk, **details)
        self.assertEqual(self.status(), Product.Status.PENDING)

    def test_options(self):
        new = {"new-size": "S", "new-price": "5000", "new-stock": "2"}
        self.assertContains(self.post("add_option", self.product.pk, **new), "Saved.")
        self.assertContains(self.post("add_option", self.product.pk, **new), "already exists")
        self.assertContains(self.post("add_option", self.product.pk), "Enter a price")
        self.post("remove_option", self.product.pk, self.first.pk)
        self.assertEqual(self.product.variants.count(), 2)

    def test_photos(self):
        self.post("add_photos", self.product.pk, photos=[photo(), photo()])
        old, *_, newest = self.product.images.all()
        self.post("main_photo", self.product.pk, newest.pk)
        self.assertEqual(self.product.images.first(), newest)
        self.post("remove_photo", self.product.pk, old.pk)
        self.assertEqual(self.product.images.count(), 2)

    def test_rejected_product_can_be_sent_again(self):
        self.edit(self.product, name="Jina jipya")
        reject(self.product, self.staff, "Picha haifanani")
        self.assertContains(self.client.get(reverse("catalog:list")), "Picha haifanani")
        self.post("submit", self.product.pk)
        self.assertEqual(self.status(), Product.Status.PENDING)

    def test_list_shows_price_and_stock(self):
        response = self.client.get(reverse("catalog:list"))
        self.assertContains(response, "TSh 15,000")
        self.assertContains(response, "8 left")

    def test_list_queries_do_not_grow_with_products(self):
        def count_queries():
            with CaptureQueriesContext(connection) as queries:
                self.client.get(reverse("catalog:list"))
            return len(queries)

        before = count_queries()
        for _ in range(5):
            self.new_product()
        self.assertEqual(count_queries(), before)

    def test_search_and_status_filter(self):
        self.new_product()
        url = reverse("catalog:list")
        for params, count in (
            ({}, 2),
            ({"status": "approved"}, 1),
            ({"status": "approved", "q": "SHIRT"}, 1),
            ({"q": "simu"}, 0),
            ({"status": "haipo"}, 2),
        ):
            with self.subTest(params):
                response = self.client.get(url, params)
                self.assertEqual(response.context["page"].paginator.count, count)
        self.assertContains(self.client.get(url), "All 2")

    def test_other_seller_cannot_touch_product(self):
        other = self.new_shop("0755555555", "Jirani", "retail")
        self.client.force_login(other.owner)
        image = self.product.images.get()
        for name, *ids in (
            ("product",),
            ("edit",),
            ("submit",),
            ("add_option",),
            ("add_photos",),
            ("remove_option", self.first.pk),
            ("remove_photo", image.pk),
            ("main_photo", image.pk),
        ):
            with self.subTest(name):
                response = self.post(name, self.product.pk, *ids)
                self.assertEqual(response.status_code, 404)
        self.assertNotContains(self.client.get(reverse("catalog:list")), "T-shirt")

    def test_other_products_photo_cannot_be_removed(self):
        mine = self.new_product_with_photo()
        add_image(mine, photo())
        image = self.product.images.get()
        self.assertEqual(self.post("remove_photo", mine.pk, image.pk).status_code, 404)

    def test_buttons_need_post(self):
        url = reverse("catalog:submit", args=[self.product.pk])
        self.assertEqual(self.client.get(url).status_code, 405)


class SuggestTests(ProductPageTestCase):
    def suggest(self, result):
        with patch("assistant.views.suggest_details", side_effect=[result]) as ai:
            response = self.client.post(reverse("suggest"), self.form(photos=[photo()] * 5))
        self.photos_sent = ai.call_args.args[1]
        return response

    def test_draft_fills_the_form_and_saves_nothing(self):
        response = self.suggest(
            Suggestion(
                name="Simu <b>",
                description="Simu ya Samsung",
                category_id=self.clothes.pk,
                questions=["Ina GB ngapi?"],
                photo_advice=["Picha ya 2 ina giza"],
            )
        )
        for text in ("Simu &lt;b&gt;", "Ina GB ngapi?", "Picha ya 2 ina giza", "selected"):
            self.assertContains(response, text)
        self.assertEqual(len(self.photos_sent), 3)
        self.assertFalse(Product.objects.exists())

    def test_failure_keeps_what_seller_wrote(self):
        response = self.suggest(ValidationError("Kikomo kimefika"))
        self.assertContains(response, "Kikomo kimefika")
        self.assertContains(response, "Samsung A15")

    def test_button_is_hidden_when_ai_is_off(self):
        url = reverse("catalog:add")
        self.assertNotContains(self.client.get(url), reverse("suggest"))
        with override_settings(GEMINI_API_KEY="x"):
            self.assertContains(self.client.get(url), reverse("suggest"))

    def test_submit_needs_approved_shop(self):
        product = self.new_product_with_photo()
        with self.assertRaises(ValidationError):
            submit_product(product)
        self.assertContains(self.post("submit", product.pk), "Your shop must be approved first.")
