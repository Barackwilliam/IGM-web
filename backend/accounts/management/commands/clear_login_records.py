from django.core.management.base import BaseCommand
from django.utils import timezone

from accounts.limits import LONGEST
from accounts.models import Attempt, PhoneCode


class Command(BaseCommand):
    help = "Delete login attempts and SMS codes that no longer count."

    def handle(self, **options):
        old = {"created_at__lt": timezone.now() - LONGEST}
        attempts, _details = Attempt.objects.filter(**old).delete()
        codes, _details = PhoneCode.objects.filter(**old).delete()
        self.stdout.write(f"{attempts + codes} deleted")
