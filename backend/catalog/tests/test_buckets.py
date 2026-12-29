from django.core.files.storage.handler import StorageHandler
from django.test import SimpleTestCase

from config.buckets import bucket_storages


class BucketTests(SimpleTestCase):
    def setUp(self):
        self.storages = StorageHandler(
            bucket_storages(
                endpoint="https://mfano.storage.supabase.co/storage/v1/s3",
                region="eu-central-1",
                access_key="mfano",
                secret_key="mfano",
            )
        )

    def test_product_photos_open_directly_from_the_public_bucket(self):
        self.assertEqual(
            self.storages["default"].url("products/a.webp"),
            "https://mfano.storage.supabase.co/storage/v1/object/public/products/products/a.webp",
        )

    def test_proof_photos_go_to_the_private_bucket(self):
        self.assertEqual(self.storages["private"].bucket_name, "private")
        self.assertNotIn("/public/", self.storages["private"].url("problems/a.webp"))
