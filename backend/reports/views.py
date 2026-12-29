"""Ripoti za IGM: ndani ya admin, kwa staff na Admin tu."""

from django.contrib import admin
from django.http import HttpResponse
from django.shortcuts import render
from django.utils.translation import gettext as _
from django.views.decorators.http import require_safe

from audit.services import record

from . import services
from .chart import sales_chart
from .export import write_csv
from .forms import PeriodForm
from .period import DEFAULT_DAYS, last_days, shortcuts


@require_safe
@admin.site.admin_view
def reports_page(request):
    form, period = _chosen(request)
    context = {
        **admin.site.each_context(request),
        "title": _("Reports"),
        "form": form,
        "period": period,
        "shortcuts": shortcuts(),
        "totals": services.compared(period),
        "chart": sales_chart(period),
        "shops": services.best_shops(period),
        "products": services.best_products(period),
        "regions": services.regions(period),
        "service": services.shop_service(period),
    }
    return render(request, "reports/reports.html", context)


@require_safe
@admin.site.admin_view
def export_page(request):
    period = _chosen(request)[1]
    dates = {"first": str(period.first), "last": str(period.last)}
    record(request.user, "reports.exported", request.user, dates, request)
    response = HttpResponse(content_type="text/csv; charset=utf-8")
    name = f"igm-{period.first}-{period.last}.csv"
    response["Content-Disposition"] = f'attachment; filename="{name}"'
    write_csv(response, period)
    return response


def _chosen(request):
    """Tarehe alizochagua staff; zisipokuwepo au zikiwa na kosa, siku 30 za mwisho."""
    period = last_days(DEFAULT_DAYS)
    if "first" in request.GET:
        form = PeriodForm(request.GET)
        if form.is_valid():
            period = form.cleaned_data["period"]
    else:
        form = PeriodForm(initial={"first": period.first, "last": period.last})
    return form, period
