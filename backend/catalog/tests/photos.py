from io import BytesIO

from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image


def photo(size=(800, 600), format="JPEG", mode="RGB", color="navy", **options):
    output = BytesIO()
    Image.new(mode, size, color).save(output, format, **options)
    return SimpleUploadedFile(f"photo.{format.lower()}", output.getvalue())
