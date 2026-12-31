import io
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

from my_rag_project import main
from my_rag_project.generation import ModelError


class CLITest(unittest.TestCase):
    def setUp(self):
        self.env_file = Path(self.enterContext(tempfile.TemporaryDirectory())) / ".env"
        self.enterContext(patch("my_rag_project.ENV_FILE", self.env_file))
        self.ask = self.enterContext(patch("my_rag_project.service.ask_model", return_value="4"))
        self.stdout = self.enterContext(redirect_stdout(io.StringIO()))
        self.stderr = self.enterContext(redirect_stderr(io.StringIO()))

    def test_reads_dotenv_and_prints_one_answer(self):
        self.env_file.write_text("GEMINI_API_KEY=test", encoding="utf-8-sig")
        self.assertEqual(main([" What is 2 + 2? "]), 0)
        self.ask.assert_called_once_with("What is 2 + 2?", "test", "gemini-3.5-flash-lite")
        self.assertEqual(self.stdout.getvalue(), "4\n")
        self.assertEqual(self.stderr.getvalue(), "")

    def test_honors_model_override(self):
        self.env_file.write_text("GEMINI_API_KEY=test\nGEMINI_MODEL=custom", encoding="utf-8")
        self.assertEqual(main(["question"]), 0)
        self.ask.assert_called_once_with("question", "test", "custom")

    def test_missing_file_and_blank_api_key(self):
        for contents in (None, "GEMINI_API_KEY=\n"):
            with self.subTest(contents=contents), redirect_stderr(io.StringIO()) as err:
                if contents:
                    self.env_file.write_text(contents, encoding="utf-8")
                with self.assertRaises(SystemExit) as raised:
                    main(["question"])
                self.assertEqual(raised.exception.code, 2)
                self.assertIn("GEMINI_API_KEY", err.getvalue())
        self.ask.assert_not_called()

    def test_help_and_blank_question_do_not_call_provider(self):
        with self.assertRaises(SystemExit) as raised:
            main(["--help"])
        self.assertEqual(raised.exception.code, 0)
        self.assertIn("usage:", self.stdout.getvalue())
        with self.assertRaises(SystemExit) as raised:
            main(["   "])
        self.assertEqual(raised.exception.code, 2)
        self.assertIn("question must contain text", self.stderr.getvalue())
        self.ask.assert_not_called()

    def test_provider_errors_go_to_stderr(self):
        self.env_file.write_text("GEMINI_API_KEY=test", encoding="utf-8")
        for error in (ModelError("unavailable"), TimeoutError("timed out")):
            with self.subTest(error=error), redirect_stderr(io.StringIO()) as err:
                self.ask.side_effect = error
                self.assertEqual(main(["question"]), 1)
                self.assertIn(str(error), err.getvalue())
                self.assertEqual(self.stdout.getvalue(), "")
