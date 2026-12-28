import ipaddress

from django.conf import settings


def client_ip(request):
    """IP ya mteja, au None ikiwa server ya mbele yetu haijaitaja."""
    try:
        return str(ipaddress.ip_address(request.META.get(settings.CLIENT_IP_HEADER, "").strip()))
    except ValueError:
        return None
