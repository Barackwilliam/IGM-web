from io import StringIO

from django.core.management import CommandError, call_command
from django.test import TestCase

from catalog.models import Category


class LoadCategoriesTests(TestCase):
    def load(self):
        call_command("load_categories", stdout=StringIO())

    def test_categories_are_complete_in_both_languages(self):
        self.load()
        for category in Category.objects.all():
            with self.subTest(category.name_en):
                category.full_clean()
        self.assertTrue(Category.objects.leaves().filter(name_en="Smartphones").exists())

    def test_changes_made_by_igm_are_kept(self):
        self.load()
        Category.objects.filter(name_en="Toys").delete()
        with self.assertRaises(CommandError):
            self.load()
        self.assertFalse(Category.objects.filter(name_en="Toys").exists())
