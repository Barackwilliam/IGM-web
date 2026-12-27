from datetime import timedelta
from io import BytesIO, StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone, translation
from PIL import Image

from accounts.models import Role, User
from assistant.drafting import Suggestion
from assistant.gemini import Answer
from assistant.models import AiRequest
from assistant.services import suggest_details
from catalog.models import Category, Product
from catalog.tests.photos import photo
from sellers.services import open_shop

UNAVAILABLE = ValidationError("AI help is not available right now.")


class AssistantTests(TestCase):
    def setUp(self):
        self.electronics = Category.objects.create(name_en="Electronics", name_sw="Elektroniki")
        self.phones = Category.objects.create(
            name_en="Phones", name_sw="Simu", parent=self.electronics
        )
        self.shop = self.new_shop("0712345678", "Asha Phones")
        self.ask = patch("assistant.drafting.ask").start()
        self.addCleanup(patch.stopall)
        self.answer()

    def new_shop(self, phone, name):
        owner = User.objects.create_user(phone, full_name="Asha", role=Role.SELLER)
        return open_shop(owner, name=name, type="retail", region="mwanza")

    def answer(self, **changes):
        details = {
            "name": "Simu nyeusi",
            "description": "Simu yenye kioo kikubwa.",
            "category_id": self.phones.pk,
            "questions": ["Ina GB ngapi?"],
            "photo_advice": [],
        }
        self.ask.return_value = Answer(Suggestion(**{**details, **changes}), 900, 200)

    def suggest(self, shop=None, photos=None, notes=""):
        return suggest_details(shop or self.shop, photos or [photo()], notes)

    def test_suggestion_is_not_saved_as_product(self):
        self.assertEqual(self.suggest().name, "Simu nyeusi")
        self.assertFalse(Product.objects.exists())

    def test_tokens_are_recorded(self):
        self.suggest()
        request = AiRequest.objects.get()
        self.assertEqual((request.input_tokens, request.output_tokens), (900, 200))

    def test_provider_gets_clean_photo_and_no_seller_details(self):
        exif = Image.Exif()
        exif[0x010F] = "Kamera ya Asha"
        self.suggest(photos=[photo(exif=exif)], notes="Imetumika mwezi mmoja")
        _instructions, text, photos, _schema = self.ask.call_args.args
        sent = Image.open(BytesIO(photos[0]))
        self.assertEqual((sent.format, len(sent.getexif())), ("WEBP", 0))
        self.assertIn("Imetumika mwezi mmoja", text)
        for private in ("Asha", self.shop.owner.phone):
            self.assertNotIn(private, text)

    def test_only_leaf_categories_are_offered(self):
        self.suggest()
        text = self.ask.call_args.args[1]
        self.assertIn(f"{self.phones.pk}: Electronics > Phones", text)
        self.assertNotIn(f"{self.electronics.pk}: ", text)

    def test_unknown_category_is_dropped(self):
        self.answer(category_id=9999)
        self.assertEqual(self.suggest().category_id, 0)

    def test_long_text_fits_the_product(self):
        self.answer(name="a" * 300, description="b" * 9000)
        suggestion = self.suggest()
        self.assertEqual((len(suggestion.name), len(suggestion.description)), (120, 5000))

    def test_draft_follows_seller_language(self):
        for language, expected in (("en", "English"), ("sw", "Swahili")):
            with self.subTest(language=language), translation.override(language):
                self.suggest()
                self.assertIn(f"Write everything in {expected}", self.ask.call_args.args[0])

    def test_bad_input_is_not_sent_or_counted(self):
        for bad in ({"photos": [photo()] * 4}, {"notes": "a" * 501}):
            with self.subTest(bad=list(bad)), self.assertRaises(ValidationError):
                self.suggest(**bad)
        with self.assertRaises(ValidationError):
            suggest_details(self.shop, [])
        self.ask.assert_not_called()
        self.assertFalse(AiRequest.objects.exists())

    @override_settings(AI_DAILY_LIMIT_PER_SHOP=1)
    def test_daily_limit_is_per_shop(self):
        self.suggest()
        with self.assertRaisesMessage(ValidationError, "for today"):
            self.suggest()
        self.suggest(shop=self.new_shop("0712345679", "Juma Phones"))
        AiRequest.objects.update(created_at=timezone.now() - timedelta(days=1))
        self.suggest()

    @override_settings(AI_MONTHLY_LIMIT=1)
    def test_monthly_limit_covers_all_shops(self):
        self.suggest()
        with self.assertRaisesMessage(ValidationError, "write the details yourself"):
            self.suggest(shop=self.new_shop("0712345679", "Juma Phones"))
        AiRequest.objects.update(created_at=timezone.now() - timedelta(days=32))
        self.suggest()

    def test_failed_request_is_counted(self):
        self.ask.side_effect = UNAVAILABLE
        with self.assertRaises(ValidationError):
            self.suggest()
        self.assertIsNone(AiRequest.objects.get().input_tokens)

    def test_staff_see_usage_but_cannot_change_it(self):
        self.suggest()
        self.client.force_login(
            User.objects.create_user("0700000002", full_name="Staff", role=Role.STAFF)
        )
        self.assertContains(self.client.get(reverse("admin:assistant_airequest_changelist")), "900")
        change = reverse("admin:assistant_airequest_change", args=[AiRequest.objects.get().pk])
        self.assertEqual(self.client.post(change, {}).status_code, 403)

    def test_command_prints_draft_without_counting(self):
        output = StringIO()
        with TemporaryDirectory() as folder:
            path = Path(folder) / "simu.jpg"
            path.write_bytes(photo().read())
            call_command("draft_product", str(path), stdout=output)
        self.assertIn("Simu nyeusi", output.getvalue())
        self.assertFalse(AiRequest.objects.exists())
