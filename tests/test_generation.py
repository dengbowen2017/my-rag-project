import unittest
from types import SimpleNamespace
from unittest.mock import patch

import httpx2
from google.genai import errors

from my_rag_project.generation import ModelError, ask_model


def response(text, reason="STOP"):
    return SimpleNamespace(text=text, candidates=[SimpleNamespace(finish_reason=reason)])


class GeminiTests(unittest.TestCase):
    def setUp(self):
        self.client = self.enterContext(patch("my_rag_project.generation.genai.Client"))
        self.generate = self.client.return_value.__enter__.return_value.models.generate_content

    def test_single_bounded_request(self):
        self.generate.return_value = response(" 4\n")
        self.assertEqual(ask_model("2+2?", "key", "model"), "4")
        options = self.client.call_args.kwargs
        self.assertEqual(options["api_key"], "key")
        self.assertEqual(options["http_options"].timeout, 30_000)
        self.assertEqual(options["http_options"].retry_options.attempts, 1)
        self.generate.assert_called_once()
        self.assertEqual(self.generate.call_args.kwargs["contents"], "2+2?")
        self.assertEqual(self.generate.call_args.kwargs["model"], "model")

    def test_incomplete_or_empty_answers_are_rejected(self):
        for reason, text in (("MAX_TOKENS", "partial [1]"), ("SAFETY", "blocked"),
                             (None, "partial"), ("STOP", None), ("STOP", "  ")):
            with self.subTest(reason=reason, text=text), self.assertRaises(ModelError):
                self.generate.return_value = response(text, reason)
                ask_model("question", "key", "model")

    def test_failures_are_classified_without_exposing_credentials(self):
        for error, expected, message in (
            (errors.ClientError(400, {"message": "secret"}), ModelError, "400"),
            (errors.ClientError(403, {"message": "secret"}), ModelError, "GEMINI_API_KEY"),
            (errors.ClientError(404, {}), ModelError, "GEMINI_MODEL"),
            (errors.ClientError(429, {}), ModelError, "quota"),
            (errors.ServerError(502, {}), ModelError, "502"),
            (httpx2.ReadTimeout("secret"), TimeoutError, "timed out"),
            (httpx2.ConnectError("secret"), ModelError, "network"),
        ):
            with self.subTest(message=message):
                self.generate.side_effect = error
                with self.assertRaisesRegex(expected, message) as caught:
                    ask_model("question", "secret", "model")
                self.assertNotIn("secret", str(caught.exception))
