from django.core.management.base import BaseCommand, CommandError

from accounts.backends import find_user
from accounts.two_step import turn_off


class Command(BaseCommand):
    help = "Remove two-step login of an Admin who lost their phone and backup codes."

    def add_arguments(self, parser):
        parser.add_argument("phone")

    def handle(self, *, phone, **options):
        user = find_user(phone)
        if not user:
            raise CommandError("No such user")
        turn_off(user)
        self.stdout.write("Removed. They will set it up again when they log in.")
