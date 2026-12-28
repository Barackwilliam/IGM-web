from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db.models import ProtectedError
from django.test import TestCase
from django.urls import reverse
from django.utils import translation

from accounts.models import Role, User
from accounts.tests.people import verified_user
from approval.services import approve, reject
from catalog.models import Category, Product
from catalog.services import (
    add_image,
    add_variant,
    create_product,
    edit_product,
    remove_variant,
    set_min_order_quantity,
    set_price_and_stock,
    submit_product,
)
from catalog.tests.photos import photo
from sellers.services import open_shop, submit_for_review

NIDA = "19900101123451234512"
T_SHIRT = [
    {"size": "M", "color": "Red", "price": 15000, "stock": 5},
    {"size": "XL", "color": "Blue", "price": 18000, "stock": 3},
]


class CatalogTestCase(TestCase):
    def setUp(self):
        self.staff = User.objects.create_user("0700000002", full_name="Staff", role=Role.STAFF)
        self.clothes = Category.objects.create(name_en="Clothes", name_sw="Nguo")
        self.shop = self.new_shop("0712345678", "Asha Fashion", "retail")

    def new_shop(self, phone, name, type):
        owner = verified_user(phone, full_name="Asha", role=Role.SELLER)
        return open_shop(owner, name=name, type=type, region="mwanza")

    def approve_shop(self):
        self.shop = approve(submit_for_review(self.shop, national_id=NIDA), self.staff)

    def new_product(self, shop=None, variants=T_SHIRT, **extra):
        return create_product(
            shop or self.shop,
            category=self.clothes,
            name="T-shirt",
            description="Pamba safi",
            variants=variants,
            **extra,
        )

    def new_product_with_photo(self):
        product = self.new_product()
        add_image(product, photo())
        return product

    def approved_product(self):
        self.approve_shop()
        return approve(submit_product(self.new_product_with_photo()), self.staff)

    def edit(self, product, **changes):
        details = {"category": self.clothes, "name": "T-shirt", "description": "Pamba safi"}
        return edit_product(product, **{**details, **changes})


class CategoryTests(CatalogTestCase):
    def test_name_follows_language(self):
        dresses = Category.objects.create(name_en="Dresses", name_sw="Magauni", parent=self.clothes)
        self.assertEqual(str(dresses), "Clothes > Dresses")
        with translation.override("sw"):
            self.assertEqual(str(dresses), "Nguo > Magauni")

    def test_category_cannot_be_inside_itself(self):
        child = Category.objects.create(name_en="Dresses", name_sw="Magauni", parent=self.clothes)
        self.clothes.parent = child
        with self.assertRaises(ValidationError):
            self.clothes.full_clean()

    def test_category_with_products_cannot_be_deleted(self):
        self.new_product()
        with self.assertRaises(ProtectedError):
            self.clothes.delete()


class CreateProductTests(CatalogTestCase):
    def test_each_option_has_own_price_and_stock(self):
        product = self.new_product()
        self.assertEqual(product.status, Product.Status.DRAFT)
        self.assertEqual(
            list(product.variants.values_list("size", "price", "stock")),
            [("M", Decimal(15000), 5), ("XL", Decimal(18000), 3)],
        )

    def test_bad_variants_leave_nothing_behind(self):
        for variants in (
            [],
            [{"price": 0, "stock": 1}],
            [{"price": 1000, "stock": -1}],
            [T_SHIRT[0], T_SHIRT[0]],
        ):
            with self.subTest(variants), self.assertRaises(ValidationError):
                self.new_product(variants=variants)
        self.assertFalse(Product.objects.exists())

    def test_minimum_quantity_depends_on_shop_type(self):
        with self.assertRaises(ValidationError):
            self.new_product(min_order_quantity=12)

        wholesale = self.new_shop("0711111111", "Juma Jumla", "wholesale")
        with self.assertRaises(ValidationError):
            self.new_product(wholesale)
        product = self.new_product(wholesale, min_order_quantity=12)
        set_min_order_quantity(product, 6)
        product.refresh_from_db()
        self.assertEqual(product.min_order_quantity, 6)


class VisibilityTests(CatalogTestCase):
    def assertVisible(self, expected):
        self.assertEqual(Product.objects.visible().exists(), expected)

    def test_shop_must_be_approved_before_submitting(self):
        with self.assertRaises(ValidationError):
            submit_product(self.new_product_with_photo())

    def test_visible_only_after_approval(self):
        self.approve_shop()
        product = submit_product(self.new_product_with_photo())
        self.assertVisible(False)
        approve(product, self.staff)
        self.assertVisible(True)

    def test_hidden_when_owner_is_deactivated(self):
        self.approved_product()
        User.objects.filter(pk=self.shop.owner_id).update(is_active=False)
        self.assertVisible(False)

    def test_price_and_stock_change_immediately(self):
        variant = self.approved_product().variants.first()
        set_price_and_stock(variant, price=12000, stock=0)
        variant.refresh_from_db()
        self.assertEqual((variant.price, variant.stock), (12000, 0))
        self.assertVisible(True)

    def test_changed_details_are_reviewed_again(self):
        product = self.edit(self.approved_product(), name="iPhone 15")
        self.assertEqual(product.status, Product.Status.PENDING)
        self.assertVisible(False)

    def test_saving_without_changes_keeps_approval(self):
        self.edit(self.approved_product())
        self.assertVisible(True)

    def test_editing_rejected_product_waits_for_seller_to_submit(self):
        self.approve_shop()
        product = reject(
            submit_product(self.new_product_with_photo()), self.staff, "Maelezo hayatoshi"
        )
        product = self.edit(product, description="Pamba 100%, inafuliwa kwa mashine")
        self.assertEqual(product.status, Product.Status.REJECTED)
        self.assertEqual(submit_product(product).status, Product.Status.PENDING)


class VariantTests(CatalogTestCase):
    def test_last_option_cannot_be_removed(self):
        product = self.new_product()
        remove_variant(product.variants.first())
        with self.assertRaises(ValidationError):
            remove_variant(product.variants.get())

    def test_duplicate_option_rejected(self):
        with self.assertRaises(ValidationError):
            add_variant(self.new_product(), size=" M ", color="Red", price=1000, stock=1)


class AdminTests(CatalogTestCase):
    def setUp(self):
        super().setUp()
        self.approve_shop()
        self.product = submit_product(self.new_product_with_photo())
        self.url = reverse("admin:catalog_product_change", args=[self.product.pk])
        self.client.force_login(self.staff)

    def post_approval(self, version):
        self.client.post(
            self.url,
            {
                "decision": "approve",
                "version": version,
                "variants-TOTAL_FORMS": 0,
                "variants-INITIAL_FORMS": 0,
                "images-TOTAL_FORMS": 0,
                "images-INITIAL_FORMS": 0,
            },
        )
        self.product.refresh_from_db()
        return self.product.status

    def test_staff_sees_options_and_approves(self):
        self.assertContains(self.client.get(self.url), "XL")
        version = self.product.submitted_at.isoformat()
        self.assertEqual(self.post_approval(version), Product.Status.APPROVED)
        self.assertEqual(self.client.get(self.url).status_code, 200)

    def test_cannot_approve_what_seller_just_changed(self):
        version = self.product.submitted_at.isoformat()
        self.edit(self.product, name="iPhone 15")
        self.assertEqual(self.post_approval(version), Product.Status.PENDING)

    def test_seller_cannot_manage_categories(self):
        url = reverse("admin:catalog_category_add")
        self.assertEqual(self.client.get(url).status_code, 200)
        self.client.force_login(self.shop.owner)
        self.assertEqual(self.client.get(url).status_code, 302)
