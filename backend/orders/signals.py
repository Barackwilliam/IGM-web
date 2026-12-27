from django.contrib.auth.signals import user_logged_in
from django.dispatch import receiver

from .services import merge_guest_cart


@receiver(user_logged_in)
def keep_guest_cart(request, user, **kwargs):
    merge_guest_cart(request, user)
