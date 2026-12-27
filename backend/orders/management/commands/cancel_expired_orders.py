from django.core.management.base import BaseCommand

from orders.services import cancel_expired_orders


class Command(BaseCommand):
    help = "Cancel orders not paid in time and return their stock. Run it every few minutes."

    def handle(self, **options):
        self.stdout.write(f"{cancel_expired_orders()} cancelled")
