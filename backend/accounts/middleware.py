from django.contrib.auth.views import redirect_to_login
from django.urls import Resolver404, resolve, reverse

from .two_step import is_missing

OPEN = {"two_step", "logout", "set_language"}


def staff_two_step(get_response):
    """Staff asiyemaliza hatua ya pili haoni ukurasa wowote, sio wa admin tu."""

    def middleware(request):
        if request.user.is_authenticated and is_missing(request) and not _is_open(request):
            return redirect_to_login(request.get_full_path(), reverse("two_step"))
        return get_response(request)

    return middleware


def _is_open(request):
    try:
        return resolve(request.path_info).url_name in OPEN
    except Resolver404:
        return False
