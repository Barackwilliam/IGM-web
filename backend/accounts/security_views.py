"""Kuthibitisha simu, password iliyosahaulika, na hatua ya pili ya staff."""

import segno
from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.http import Http404
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.translation import gettext as _
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from config.forms import add_service_errors
from notifications.sms import get_sender

from . import codes, two_step
from .forms import ChangePhoneForm, CodeForm, NewPasswordForm, PhoneForm, StaffCodeForm
from .models import TwoStep
from .views import home_of, safe_next

page = require_http_methods(["GET", "HEAD", "POST"])


@never_cache
@page
@login_required
def verify_phone_page(request):
    """Hatua mbili: kutuma code (`send`), kisha kuiandika."""
    user, next_url = request.user, safe_next(request)
    waiting = codes.waiting_code(user)
    if user.phone_verified_at and not waiting:
        return redirect(next_url or "account")

    is_sending = "send" in request.POST
    form = CodeForm(None if is_sending else request.POST or None)
    if is_sending:
        try:
            code = codes.send_verification_code(user, waiting and waiting.phone, request)
        except ValidationError as error:
            messages.error(request, error.messages[0])
        else:
            _keep_practice_code(request, code)
        return _with_next("verify_phone", next_url)
    if form.is_valid():
        try:
            codes.confirm_phone(user, form.cleaned_data["code"], request)
        except ValidationError as error:
            add_service_errors(form, error)
            waiting = codes.waiting_code(user)
        else:
            messages.success(request, _("Your phone number is confirmed."))
            return redirect(next_url or "account")
    context = {"form": form, "waiting": waiting, "next": next_url, **_practice_code(request)}
    return render(request, "accounts/verify_phone.html", context)


@never_cache
@page
@login_required
def change_phone_page(request):
    next_url = safe_next(request)
    form = ChangePhoneForm(request.POST or None, user=request.user)
    if form.is_valid():
        try:
            code = codes.send_verification_code(request.user, form.cleaned_data["phone"], request)
        except ValidationError as error:
            add_service_errors(form, error)
        else:
            _keep_practice_code(request, code)
            return _with_next("verify_phone", next_url)
    return render(request, "accounts/change_phone.html", {"form": form, "next": next_url})


@never_cache
@page
def forgot_password_page(request):
    form = PhoneForm(request.POST or None)
    if form.is_valid():
        phone = form.cleaned_data["phone"]
        try:
            code = codes.send_reset_code(phone, request)
        except ValidationError as error:
            add_service_errors(form, error)
        else:
            request.session["reset_phone"] = phone
            _keep_practice_code(request, code)
            return redirect("new_password")
    return render(request, "accounts/forgot_password.html", {"form": form})


@never_cache
@page
def new_password_page(request):
    phone = request.session.get("reset_phone")
    if not phone:
        return redirect("forgot_password")

    form = NewPasswordForm(request.POST or None)
    if form.is_valid():
        try:
            user = codes.reset_password(phone, **form.cleaned_data, request=request)
        except ValidationError as error:
            add_service_errors(form, error)
        else:
            del request.session["reset_phone"]
            login(request, user)
            messages.success(request, _("Your password was changed."))
            return redirect(home_of(user))
    context = {"form": form, "phone": phone, **_practice_code(request)}
    return render(request, "accounts/new_password.html", context)


@never_cache
@page
@login_required
def two_step_page(request):
    if not request.user.is_staff:
        raise Http404
    next_url = safe_next(request) or home_of(request.user)
    if not two_step.is_missing(request):
        return redirect(next_url)

    device, _created = TwoStep.objects.get_or_create(user=request.user)
    form = StaffCodeForm(request.POST or None)
    context = {"form": form, "next": next_url, "device": device}
    if form.is_valid():
        code = form.cleaned_data["code"]
        try:
            if device.confirmed_at:
                two_step.check(device, code, request)
            else:
                context["backup_codes"] = two_step.turn_on(device, code, request)
        except ValidationError as error:
            add_service_errors(form, error)
        else:
            two_step.remember(request, device)
            if "backup_codes" not in context:
                return redirect(next_url)
    if not device.confirmed_at:
        qr = segno.make(two_step.setup_link(device), error="m")
        context["qr"] = qr.svg_data_uri(scale=5, border=2)
        context["secret"] = two_step.readable_secret(device)
    return render(request, "accounts/two_step.html", context)


def _with_next(name, next_url):
    return redirect(reverse(name, query={"next": next_url} if next_url else None))


def _keep_practice_code(request, code):
    """Bila SMS halisi, code inaonyeshwa kwenye ukurasa (dev na maonyesho tu)."""
    if get_sender().is_practice:
        request.session["practice_code"] = code


def _practice_code(request):
    is_practice = get_sender().is_practice
    return {"practice_code": request.session.get("practice_code") if is_practice else None}
