import json
from unittest.mock import patch

import httpx2
from django.core.exceptions import ValidationError
from django.test import SimpleTestCase, override_settings
from google import genai
from google.genai.types import HttpOptions
from pydantic import BaseModel

from assistant import gemini


class Colour(BaseModel):
    colour: str


@override_settings(GEMINI_API_KEY="test-key", GEMINI_MODEL="test-model")
class GeminiTests(SimpleTestCase):
    """SDK halisi, lakini majibu ya mtandao ni ya kuigiza."""

    def setUp(self):
        self.requests = []

    def ask(self, *, text='{"colour": "red"}', status=200, error=None):
        def respond(request):
            self.requests.append(request)
            if error:
                raise error
            if status != 200:
                return httpx2.Response(status, json={"error": {"code": status, "message": "x"}})
            return httpx2.Response(200, json=self.reply(text))

        def fake_client(*, api_key, http_options):
            http = httpx2.Client(transport=httpx2.MockTransport(respond))
            options = HttpOptions(**{**dict(http_options), "httpx_client": http})
            return real_client(api_key=api_key, http_options=options)

        real_client = genai.Client
        with patch.object(gemini.genai, "Client", fake_client):
            return gemini.ask("Be brief.", "Which colour?", [b"photo"], Colour)

    def reply(self, text):
        return {
            "id": "1",
            "status": "completed",
            "model": "test-model",
            "created": "2026-01-01T00:00:00Z",
            "updated": "2026-01-01T00:00:00Z",
            "steps": [{"type": "model_output", "content": [{"type": "text", "text": text}]}],
            "usage": {"total_input_tokens": 5, "total_output_tokens": 6, "total_thought_tokens": 7},
        }

    def assertUnavailable(self, **response):
        with (
            self.assertLogs("assistant.gemini", "WARNING"),
            self.assertRaisesMessage(ValidationError, "AI help is not available right now."),
        ):
            self.ask(**response)

    def test_answer_and_tokens(self):
        answer = self.ask()
        self.assertEqual(answer.data.colour, "red")
        self.assertEqual((answer.input_tokens, answer.output_tokens), (5, 13))

    def test_provider_is_told_not_to_store(self):
        self.ask()
        self.assertIs(json.loads(self.requests[0].content)["store"], False)

    def test_failures_are_tried_once(self):
        for status in (400, 403, 429, 500):
            with self.subTest(status=status):
                self.requests.clear()
                self.assertUnavailable(status=status)
                self.assertEqual(len(self.requests), 1)

    def test_timeout(self):
        self.assertUnavailable(error=httpx2.ReadTimeout("slow"))

    def test_answer_that_is_not_what_we_asked(self):
        for text in ("", '{"colour": ', '{"size": 1}'):
            with self.subTest(text=text):
                self.assertUnavailable(text=text)

    @override_settings(GEMINI_API_KEY="")
    def test_no_key_means_no_request(self):
        with self.assertRaises(ValidationError):
            self.ask()
        self.assertEqual(self.requests, [])
