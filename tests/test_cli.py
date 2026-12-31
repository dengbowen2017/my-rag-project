import io
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import httpx2
from google.genai import errors

from my_rag_project import main


class CLITest(unittest.TestCase):
    def setUp(self):
        directory = self.enterContext(tempfile.TemporaryDirectory())
        self.env_file = Path(directory) / ".env"
        self.env_file.write_text("GEMINI_API_KEY=unit-test-key\n", encoding="utf-8-sig")
        self.enterContext(patch("my_rag_project.ENV_FILE", self.env_file))
        self.client = self.enterContext(patch("my_rag_project.generation.genai.Client"))
        self.generate = self.client.return_value.__enter__.return_value.models.generate_content
        self.stdout = io.StringIO()
        self.stderr = io.StringIO()
        self.enterContext(redirect_stdout(self.stdout))
        self.enterContext(redirect_stderr(self.stderr))

    def test_reads_dotenv_and_prints_one_answer(self):
        self.generate.return_value = SimpleNamespace(text=" 4\n")

        self.assertEqual(main([" What is 2 + 2? "]), 0)
        self.assertEqual(self.stdout.getvalue(), "4\n")
        self.assertEqual(self.stderr.getvalue(), "")
        client_options = self.client.call_args.kwargs
        self.assertEqual(client_options["api_key"], "unit-test-key")
        http = client_options["http_options"]
        self.assertEqual(http.timeout, 30_000)
        self.assertEqual(http.retry_options.attempts, 1)
        self.generate.assert_called_once()
        request = self.generate.call_args.kwargs
        self.assertEqual(request["model"], "gemini-3.5-flash-lite")
        self.assertEqual(request["contents"], "What is 2 + 2?")

    def test_honors_model_override(self):
        self.env_file.write_text("GEMINI_API_KEY=unit-test-key\nGEMINI_MODEL=test-model\n", encoding="utf-8")
        self.generate.return_value = SimpleNamespace(text="Answer")

        self.assertEqual(main(["Test question"]), 0)
        self.assertEqual(self.generate.call_args.kwargs["model"], "test-model")

    def test_missing_file_and_blank_api_key(self):
        for contents in (None, "GEMINI_API_KEY=\n"):
            with self.subTest(file_exists=contents is not None):
                if contents is None:
                    self.env_file.unlink()
                else:
                    self.env_file.write_text(contents, encoding="utf-8")
                self.stderr.truncate(0)
                self.stderr.seek(0)
                with self.assertRaises(SystemExit) as raised:
                    main(["Test question"])
                self.assertEqual(raised.exception.code, 2)
                self.assertIn("set GEMINI_API_KEY in .env", self.stderr.getvalue())
        self.client.assert_not_called()

    def test_help_and_blank_question_do_not_call_provider(self):
        with self.assertRaises(SystemExit) as raised:
            main(["--help"])
        self.assertEqual(raised.exception.code, 0)
        self.assertIn("usage:", self.stdout.getvalue())
        with self.assertRaises(SystemExit) as raised:
            main(["   "])
        self.assertEqual(raised.exception.code, 2)
        self.assertIn("question must contain text", self.stderr.getvalue())
        self.client.assert_not_called()

    def test_provider_failures_go_to_stderr_without_leaking_credentials(self):
        for error, message in (
            (errors.ClientError(400, {"message": "unit-test-key"}), "400"),
            (errors.ClientError(403, {"message": "unit-test-key"}), "GEMINI_API_KEY"),
            (errors.ClientError(404, {}), "GEMINI_MODEL"),
            (errors.ClientError(429, {}), "quota"),
            (httpx2.ReadTimeout("timed out"), "timed out"),
            (httpx2.ConnectError("connection failed"), "network"),
            (errors.ServerError(502, {}), "502"),
        ):
            with self.subTest(expected_message=message):
                self.generate.side_effect = error
                self.generate.reset_mock()
                self.stderr.truncate(0)
                self.stderr.seek(0)
                self.assertEqual(main(["Test question"]), 1)
                self.assertIn(message, self.stderr.getvalue())
                self.assertNotIn("unit-test-key", self.stderr.getvalue())
                self.assertEqual(self.stdout.getvalue(), "")
                self.generate.assert_called_once()

    def test_missing_answer_is_a_failure(self):
        for answer in (None, "  "):
            with self.subTest(answer=answer):
                self.generate.return_value = SimpleNamespace(text=answer)
                self.stderr.truncate(0)
                self.stderr.seek(0)
                self.assertEqual(main(["Test question"]), 1)
                self.assertIn("returned no answer text", self.stderr.getvalue())
        self.assertEqual(self.stdout.getvalue(), "")


if __name__ == "__main__":
    unittest.main()
