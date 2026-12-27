from datetime import timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone

from orders.models import Cart

DAYS = 30  # zaidi ya umri wa session, kwa hiyo hakuna mwenye nazo tena


class Command(BaseCommand):
    help = "Delete carts of visitors without an account that were not touched for 30 days."

    def handle(self, **options):
        old = timezone.now() - timedelta(days=DAYS)
        carts = Cart.objects.filter(customer=None, updated_at__lt=old)
        count = carts.count()
        carts.delete()
        self.stdout.write(f"{count} deleted")
