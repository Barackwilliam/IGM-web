from pathlib import Path

from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand, CommandError
from django.utils import translation

from assistant.drafting import LANGUAGES, draft
from catalog.images import prepare_image


class Command(BaseCommand):
    help = "Jaribu ubora wa AI kwa picha halisi za bidhaa. Haihifadhi chochote."

    def add_arguments(self, parser):
        parser.add_argument("photos", nargs="+", type=Path)
        parser.add_argument("--notes", default="")
        parser.add_argument("--language", choices=LANGUAGES, default="sw")

    def handle(self, *args, photos, notes, language, **options):
        try:
            files = [ContentFile(photo.read_bytes()) for photo in photos]
            with translation.override(language):
                answer = draft([prepare_image(file)[0].read() for file in files], notes)
        except OSError as error:
            raise CommandError(error) from error
        except ValidationError as error:
            raise CommandError(error.message) from error
        self.stdout.write(answer.data.model_dump_json(indent=2))
        self.stdout.write(f"Tokens: {answer.input_tokens} + {answer.output_tokens}")
