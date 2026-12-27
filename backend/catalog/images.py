"""Kusafisha picha za bidhaa kabla ya kuzihifadhi."""

from io import BytesIO
from uuid import uuid4

from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile
from django.utils.translation import gettext as _
from PIL import Image, ImageOps

FORMATS = ["JPEG", "PNG", "WEBP"]
MAX_BYTES = 10 * 1024 * 1024
MAX_PIXELS = 40_000_000
FULL_SIZE = (1600, 1600)
MEDIUM_SIZE = (800, 800)
THUMBNAIL_SIZE = (400, 400)


def prepare_image(upload):
    """Rudisha (picha, ya kati, thumbnail) kama WebP.

    Picha inaandikwa upya, kwa hiyo EXIF (pamoja na GPS ya muuzaji) haibaki.
    """
    image = _open(upload)
    return tuple(_to_webp(image, size) for size in (FULL_SIZE, MEDIUM_SIZE, THUMBNAIL_SIZE))


def prepare_proof(upload):
    """Picha moja iliyosafishwa, kwa ushahidi wa kufikisha mzigo."""
    return _to_webp(_open(upload), MEDIUM_SIZE)


def _open(upload):
    if upload.size > MAX_BYTES:
        raise ValidationError(_("The photo is too large. The limit is 10 MB."))
    try:
        image = Image.open(upload, formats=FORMATS)
        if image.width * image.height > MAX_PIXELS:
            raise ValidationError(_("The photo has too many pixels. Use a smaller one."))
        image.draft("RGB", FULL_SIZE)  # JPEG kubwa isomwe kwa memory ndogo
        return _on_white(ImageOps.exif_transpose(image))
    except (OSError, SyntaxError, ValueError, Image.DecompressionBombError) as error:
        raise ValidationError(_("This photo cannot be read. Use JPG, PNG or WebP.")) from error


def _on_white(image):
    image = image.convert("RGBA")
    background = Image.new("RGBA", image.size, "white")
    return Image.alpha_composite(background, image).convert("RGB")


def _to_webp(image, size):
    resized = image.copy()
    resized.thumbnail(size)
    output = BytesIO()
    resized.save(output, "WEBP", quality=80)
    return ContentFile(output.getvalue(), name=f"{uuid4().hex}.webp")
