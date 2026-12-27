from unittest import mock

from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import SimpleTestCase
from django.urls import reverse
from PIL import Image

from catalog import images
from catalog.models import Product, ProductImage
from catalog.services import add_image, order_images, remove_image, submit_product

from .photos import photo
from .test_catalog import CatalogTestCase

GPS, ORIENTATION = 0x8825, 0x0112


class PrepareImageTests(SimpleTestCase):
    def prepare(self, upload):
        return [Image.open(file) for file in images.prepare_image(upload)]

    def test_large_photo_is_reduced_to_webp(self):
        full, medium, thumbnail = self.prepare(photo((3200, 2400)))
        self.assertEqual((full.format, full.size), ("WEBP", (1600, 1200)))
        self.assertEqual(medium.size, (800, 600))
        self.assertEqual(thumbnail.size, (400, 300))

    def test_small_photo_is_not_enlarged(self):
        self.assertEqual(self.prepare(photo((300, 200)))[0].size, (300, 200))

    def test_phone_photo_is_turned_upright_and_loses_gps(self):
        exif = Image.Exif()
        exif[ORIENTATION] = 6
        exif[GPS] = {1: "S", 2: (6.0, 48.0, 0.0)}
        full, *_ = self.prepare(photo((800, 600), exif=exif))
        self.assertEqual(full.size, (600, 800))
        self.assertFalse(full.getexif())

    def test_transparent_background_becomes_white(self):
        full, *_ = self.prepare(photo(format="PNG", mode="RGBA", color=(0, 0, 0, 0)))
        self.assertEqual(full.convert("RGB").getpixel((0, 0)), (255, 255, 255))

    def test_bad_files_rejected(self):
        whole = photo().read()
        for name, content in {
            "not an image": b"<script>alert(1)</script>",
            "empty": b"",
            "cut in half": whole[: len(whole) // 2],
            "gif": photo(format="GIF").read(),
        }.items():
            with self.subTest(name), self.assertRaises(ValidationError):
                images.prepare_image(SimpleUploadedFile("photo.jpg", content))

    def test_limits(self):
        for limit in ("MAX_BYTES", "MAX_PIXELS"):
            with (
                self.subTest(limit),
                mock.patch.object(images, limit, 10),
                self.assertRaises(ValidationError),
            ):
                images.prepare_image(photo())


class ProductImageTests(CatalogTestCase):
    def test_photo_is_required_to_submit(self):
        self.approve_shop()
        with self.assertRaises(ValidationError):
            submit_product(self.new_product())

    def test_at_most_six(self):
        product = self.new_product()
        for _ in range(6):
            add_image(product, photo())
        with self.assertRaises(ValidationError):
            add_image(product, photo())

    def test_changing_photos_needs_new_review(self):
        product = self.approved_product()
        add_image(product, photo())
        product.refresh_from_db()
        self.assertEqual(product.status, Product.Status.PENDING)

    def test_only_photo_of_submitted_product_stays(self):
        product = self.approved_product()
        with self.assertRaises(ValidationError):
            remove_image(product.images.get())

    def test_removing_photo_deletes_its_files(self):
        image = add_image(self.new_product(), photo())
        storage, names = (
            image.image.storage,
            [
                image.image.name,
                image.medium.name,
                image.thumbnail.name,
            ],
        )
        with self.captureOnCommitCallbacks(execute=True):
            remove_image(image)
        self.assertFalse(ProductImage.objects.exists())
        self.assertFalse(any(storage.exists(name) for name in names))

    def test_seller_chooses_main_photo_without_review(self):
        product = self.approved_product()
        first = product.images.get()
        second = add_image(product, photo())
        Product.objects.update(status=Product.Status.APPROVED)

        order_images(product, [second.pk, first.pk])
        self.assertEqual(product.images.first(), second)
        product.refresh_from_db()
        self.assertEqual(product.status, Product.Status.APPROVED)
        with self.assertRaises(ValidationError):
            order_images(product, [first.pk])

    def test_staff_sees_photos(self):
        product = self.approved_product()
        self.client.force_login(self.staff)
        page = self.client.get(reverse("admin:catalog_product_change", args=[product.pk]))
        self.assertContains(page, product.images.get().thumbnail.url)
