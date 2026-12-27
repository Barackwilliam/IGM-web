from django.core.exceptions import ValidationError
from django.shortcuts import render
from django.views.decorators.http import require_POST

from catalog.forms import DetailsForm
from sellers.decorators import shop_required

from .services import MAX_PHOTOS, suggest_details


@require_POST
@shop_required
def suggest(request, shop):
    """Jaza fields za bidhaa kwa draft ya AI. Hakuna kinachohifadhiwa."""
    photos = request.FILES.getlist("photos")[:MAX_PHOTOS]
    try:
        suggestion = suggest_details(shop, photos, request.POST.get("notes", ""))
    except ValidationError as error:
        # Alichokwisha andika muuzaji kibaki.
        written = {field: request.POST.get(field, "") for field in DetailsForm.base_fields}
        context = {"form": DetailsForm(initial=written), "ai_error": error.messages[0]}
    else:
        draft = {
            "name": suggestion.name,
            "description": suggestion.description,
            "category": suggestion.category_id or request.POST.get("category"),
        }
        context = {"form": DetailsForm(initial=draft), "suggestion": suggestion}
    return render(request, "catalog/_details_fields.html", context)
