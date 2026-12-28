from django.utils import timezone

from accounts.models import User


def verified_user(phone, password=None, **fields):
    """Aliyethibitisha simu yake, kwa hiyo anaweza kuagiza na kuomba idhini ya duka."""
    return User.objects.create_user(phone, password, phone_verified_at=timezone.now(), **fields)


def verify(user):
    user.phone_verified_at = timezone.now()
    user.save()
    return user
