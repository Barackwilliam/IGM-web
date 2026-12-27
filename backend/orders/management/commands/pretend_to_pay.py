from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from orders.models import Order
from orders.services import mark_paid


class Command(BaseCommand):
    help = "Mark an order as paid without any money. Development only."

    def add_arguments(self, parser):
        parser.add_argument("number")

    def handle(self, number, **options):
        if not settings.DEBUG:
            raise CommandError("Only for development.")
        mark_paid(Order.objects.get(number=number.upper()))
        self.stdout.write(f"{number} paid")
