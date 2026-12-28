from functools import wraps

from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import redirect_to_login
from django.urls import reverse


def phone_required(view):
    """Aliyeingia lakini hajathibitisha simu apelekwe kuthibitisha, kisha arudi hapa."""

    @wraps(view)
    @login_required
    def wrapper(request, *args, **kwargs):
        if request.user.phone_verified_at:
            return view(request, *args, **kwargs)
        return redirect_to_login(request.get_full_path(), reverse("verify_phone"))

    return wrapper
