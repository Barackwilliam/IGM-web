from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from catalog.models import Category
from catalog.starting_categories import STARTING_CATEGORIES


class Command(BaseCommand):
    help = "Pakia categories za kuanzia kwenye database ambayo haina categories."

    @transaction.atomic
    def handle(self, **options):
        # Kurudia kungerudisha categories ambazo IGM imezibadilisha au kuziondoa.
        if Category.objects.exists():
            raise CommandError("Categories tayari zipo. Zibadilishe kwenye admin.")

        for (name_en, name_sw), children in STARTING_CATEGORIES.items():
            parent = Category.objects.create(name_en=name_en, name_sw=name_sw)
            for child_en, child_sw in children:
                Category.objects.create(name_en=child_en, name_sw=child_sw, parent=parent)
        self.stdout.write(f"Zimepakiwa categories {Category.objects.count()}.")
