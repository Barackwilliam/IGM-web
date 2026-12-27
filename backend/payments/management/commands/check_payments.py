from django.core.management.base import BaseCommand

from payments.services import check_waiting_payments


class Command(BaseCommand):
    help = "Ask the provider about payments still waiting. Run it every minute."

    def handle(self, **options):
        self.stdout.write(f"{check_waiting_payments()} finished")
