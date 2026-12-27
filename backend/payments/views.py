from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.http import HttpResponse, HttpResponseBadRequest
from django.shortcuts import get_object_or_404, redirect, render, resolve_url
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods, require_POST, require_safe

from orders.models import ShopOrder
from orders.services import cancel_expired_orders

from .forms import PayForm
from .models import Payment
from .provider import get_provider
from .services import check_payment, is_slow, start_payment


@never_cache
@require_http_methods(["GET", "HEAD", "POST"])
@login_required
def pay_page(request, number):
    cancel_expired_orders()
    order = get_object_or_404(request.user.orders, number=number)
    provider = get_provider()
    unpaid = order.shop_orders.filter(status=ShopOrder.Status.AWAITING_PAYMENT)
    if not (provider and unpaid.exists()):
        return redirect("orders:order", number)

    last = order.payments.first()
    phone = last.phone if last else request.user.phone
    form = PayForm(request.POST or None, initial={"phone": phone})
    if form.is_valid():
        try:
            payment = start_payment(order, form.cleaned_data["phone"])
        except ValidationError as error:
            form.add_error(None, error)
        else:
            return redirect("payments:waiting", number, payment.reference)
    context = {"order": order, "form": form, "last": last, "is_practice": provider.is_practice}
    return render(request, "payments/pay.html", context)


@never_cache
@require_safe
@login_required
def waiting_page(request, number, reference):
    """Inajiuliza kila sekunde chache hadi jibu lifike."""
    payments = Payment.objects.filter(order__customer=request.user, order__number=number)
    payment = check_payment(get_object_or_404(payments, reference=reference))
    if payment.status == Payment.Status.WAITING:
        context = {"payment": payment, "is_slow": is_slow(payment)}
        return render(request, "payments/waiting.html", context)

    failed = payment.status == Payment.Status.FAILED
    url = resolve_url("payments:pay" if failed else "orders:order", number)
    if "HX-Request" in request.headers:
        return HttpResponse(headers={"HX-Redirect": url})
    return redirect(url)


@csrf_exempt
@require_POST
def message_page(request):
    """Provider anatujulisha. Hatuamini ujumbe wenyewe: unatufanya tumuulize tu."""
    provider = get_provider()
    reference = provider and provider.read_message(request)
    if not reference:
        return HttpResponseBadRequest()
    payment = Payment.objects.filter(reference=reference).first()
    if payment:
        check_payment(payment)
    return HttpResponse()
