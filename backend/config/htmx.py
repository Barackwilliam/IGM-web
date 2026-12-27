from django.http import HttpResponse
from django.shortcuts import redirect, resolve_url


def is_htmx(request):
    return request.headers.get("HX-Request") == "true"


def go_to(request, *args):
    """Redirect ya ukurasa mzima. HTMX ingefuata redirect ya kawaida ndani ya kipande."""
    if is_htmx(request):
        return HttpResponse(headers={"HX-Redirect": resolve_url(*args)})
    return redirect(*args)
