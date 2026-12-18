import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

from my_rag_project import main
from my_rag_project.retrieval import INSUFFICIENT, cite_answer, read_papers, search


def write_fixture(path):
    writer = PdfWriter()
    writer.add_blank_page(width=600, height=800)
    page = writer.add_blank_page(width=600, height=800)
    font = DictionaryObject({
        NameObject("/Type"): NameObject("/Font"),
        NameObject("/Subtype"): NameObject("/Type1"),
        NameObject("/BaseFont"): NameObject("/Helvetica"),
    })
    page["/Resources"][NameObject("/Font")] = DictionaryObject({NameObject("/F1"): font})
    stream = DecodedStreamObject()
    stream.set_data(b"BT /F1 12 Tf 20 750 Td (Reflection tokens improve retrieval.) Tj ET")
    page.replace_contents(stream)
    writer.write(path)


class RetrievalTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch("my_rag_project.PAPERS_DIR", self.root))
        self.enterContext(patch("my_rag_project.ENV_FILE", self.root / ".env"))
        self.ask = self.enterContext(patch("my_rag_project._ask_model"))
        self.out = self.enterContext(redirect_stdout(io.StringIO()))
        self.err = self.enterContext(redirect_stderr(io.StringIO()))

    def test_offline_search_ranking_and_limit(self):
        for i in reversed(range(6)):
            write_fixture(self.root / f"{i}.pdf")
        self.assertEqual(main(["--search", "REFLECTION tokens tokens"]), 0)
        output = self.out.getvalue()
        self.assertIn("[1] 0.pdf, p. 2, passage 1 (score 2)", output)
        self.assertIn("[5] 4.pdf", output)
        self.assertNotIn("5.pdf", output)
        self.ask.assert_not_called()

    def test_unusable_corpus(self):
        (self.root / "broken.pdf").write_bytes(b"broken")
        with self.assertRaises(SystemExit):
            main(["--search", "tokens"])
        self.assertIn("broken.pdf", self.err.getvalue())
        self.assertIn("No readable PDF", self.err.getvalue())

    def test_modes_are_exclusive(self):
        with self.assertRaises(SystemExit):
            main(["--rag", "--search", "tokens"])
        self.ask.assert_not_called()

    def test_no_hits_need_no_key(self):
        write_fixture(self.root / "example.pdf")
        self.assertEqual(main(["--rag", "Neptune"]), 0)
        self.assertEqual(self.out.getvalue().strip(), INSUFFICIENT)
        self.ask.assert_not_called()

    def test_rag_uses_evidence_and_resolves_page(self):
        write_fixture(self.root / "example.pdf")
        (self.root / ".env").write_text("GEMINI_API_KEY=test", encoding="utf-8")
        self.ask.return_value = "Reflection tokens improve retrieval [1]."
        self.assertEqual(main(["--rag", "What are reflection tokens?"]), 0)
        self.ask.assert_called_once()
        self.assertIn("[1] Reflection tokens improve retrieval.", self.ask.call_args.args[0])
        self.assertIn("[1] example.pdf, p. 2, passage 1", self.out.getvalue())

    def test_unverified_answer_rejected(self):
        for answer in ("unsupported", "unsupported [0]", "unsupported [99]"):
            with self.assertRaises(ValueError):
                cite_answer(answer, [])
        self.assertEqual(cite_answer(INSUFFICIENT, []), INSUFFICIENT)


class CorpusTests(unittest.TestCase):
    def test_fixed_questions(self):
        cases = json.loads(Path(__file__).with_name("v1_questions.json").read_text(encoding="utf-8"))
        papers = Path("data/papers")
        required = {source for case in cases for source in case["sources"]}
        if not all((papers / name).is_file() for name in required):
            self.skipTest("Install the five local reference papers to run corpus checks.")
        passages = [p for p in read_papers(papers) if p.filename in required]
        for case in cases:
            with self.subTest(question=case["question"]):
                hits = search(case["question"], passages)
                found = {p.filename for _, p in hits}
                if case["sources"]:
                    self.assertTrue(set(case["sources"]) <= found, found)
                else:
                    self.assertFalse(hits)
