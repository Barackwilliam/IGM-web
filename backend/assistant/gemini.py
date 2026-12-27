"""Mawasiliano na Gemini. Kubadilisha provider ni kuandika upya `ask()` pekee."""

import base64
import logging
from dataclasses import dataclass

import pydantic
from django.conf import settings
from django.core.exceptions import ValidationError
from django.utils.translation import gettext as _
from google import genai

# Interactions haina errors za wazi kwenye google.genai.errors (toleo la 3.12).
from google.genai._interactions import APIError
from google.genai.types import HttpOptions, HttpRetryOptions

logger = logging.getLogger(__name__)

# Gunicorn inaua ombi linalozidi sekunde 30.
TIMEOUT_MS = 20_000
MAX_OUTPUT_TOKENS = 4000


@dataclass
class Answer:
    data: pydantic.BaseModel
    input_tokens: int
    output_tokens: int


def ask(instructions, text, photos, schema):
    """Tuma maandishi na picha (bytes za WebP), pokea jibu lenye umbo la `schema`."""
    if not settings.GEMINI_API_KEY:
        raise _unavailable()
    try:
        response = _client().interactions.create(
            model=settings.GEMINI_MODEL,
            system_instruction=instructions,
            input=[{"type": "text", "text": text}, *map(_image, photos)],
            response_format={
                "type": "text",
                "mime_type": "application/json",
                "schema": schema.model_json_schema(),
            },
            generation_config={"max_output_tokens": MAX_OUTPUT_TOKENS},
            store=False,
        )
        data = schema.model_validate_json(response.output_text or "")
    except APIError as error:
        logger.warning("Gemini imeshindwa: %s", type(error).__name__)
        raise _unavailable() from error
    except pydantic.ValidationError as error:
        logger.warning("Jibu la Gemini halina umbo sahihi (status: %s)", response.status)
        raise _unavailable() from error

    usage = response.usage
    return Answer(
        data=data,
        input_tokens=usage.total_input_tokens or 0,
        output_tokens=(usage.total_output_tokens or 0) + (usage.total_thought_tokens or 0),
    )


def _client():
    # Jaribio moja tu: kurudia kunamaliza quota, na muuzaji anaweza kubonyeza tena.
    options = HttpOptions(timeout=TIMEOUT_MS, retry_options=HttpRetryOptions(attempts=1))
    return genai.Client(api_key=settings.GEMINI_API_KEY, http_options=options)


def _image(photo):
    return {
        "type": "image",
        "mime_type": "image/webp",
        "data": base64.b64encode(photo).decode(),
    }


def _unavailable():
    return ValidationError(
        _("AI help is not available right now. You can write the details yourself.")
    )
