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
from my_rag_project.chunking import Chunk, split_pages
from my_rag_project.documents import read_pages
from my_rag_project.retrieval import search
from my_rag_project.embeddings import EncoderError
from my_rag_project.generation import INSUFFICIENT, ModelError, cited_passages


class SearchTests(unittest.TestCase):
    def test_ranks_by_distinct_matches_and_filters_weak_hits(self):
        weak = Chunk("a.pdf", 1, 1, "attention attention")
        partial = Chunk("b.pdf", 1, 1, "attention attention heads")
        full = Chunk("c.pdf", 1, 1, "BERT attention heads")
        hits = search("BERT Attention heads heads", [weak, partial, full])
        self.assertEqual(hits, [(3, full), (2, partial)])

    def test_keeps_first_five_equal_scores_in_source_order(self):
        passages = [Chunk(f"{i}.pdf", 1, 1, "tokens") for i in range(6)]
        hits = search("tokens", passages)
        self.assertEqual([p for _, p in hits], passages[:5])


class CitationTests(unittest.TestCase):
    def test_rejects_missing_or_unknown_references(self):
        hits = [(2, Chunk("a.pdf", 2, 1, "Reflection tokens"))]
        for answer in ("unsupported", "unsupported [0]", "unsupported [2]", "mixed [1] [2]",
                       "partial [1] [2", "extra [1]]", "nested [[1]]", "bad [1] [x]"):
            with self.subTest(answer=answer), self.assertRaises(ModelError):
                cited_passages(answer, hits)
        self.assertEqual(cited_passages(INSUFFICIENT, hits), [])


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


class RetrievalCLITests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch("my_rag_project.PAPERS_DIR", self.root))
        self.enterContext(patch("my_rag_project.ENV_FILE", self.root / ".env"))
        self.ask = self.enterContext(patch("my_rag_project.service.ask_model"))
        self.out = self.enterContext(redirect_stdout(io.StringIO()))
        self.err = self.enterContext(redirect_stderr(io.StringIO()))

    def test_offline_search_prints_text_and_pdf_page(self):
        for name in ("b.pdf", "a.pdf"):
            write_fixture(self.root / name)
        self.assertEqual(main(["--search", "reflection tokens"]), 0)
        output = self.out.getvalue()
        self.assertLess(output.index("a.pdf, p. 2, passage 1"), output.index("b.pdf"))
        self.assertIn("score 2", output)
        self.assertIn("Reflection tokens improve retrieval.", output)
        self.ask.assert_not_called()

    @patch("my_rag_project.embeddings.Encoder")
    def test_vector_search_and_rag_resolve_ranked_source(self, factory):
        for name in ("a.pdf", "b.pdf"):
            write_fixture(self.root / name)
        encoder = factory.return_value
        encoder.query.return_value = [1, 0]
        encoder.documents.return_value = [[0, 1], [1, 0]]
        args = ["--retriever", "vector", "critique"]
        self.assertEqual(main(["--search", *args]), 0)
        self.assertIn("[1] b.pdf, p. 2", self.out.getvalue())
        self.ask.assert_not_called()
        self.out.truncate(0)
        (self.root / ".env").write_text("GEMINI_API_KEY=test", encoding="utf-8")
        self.ask.return_value = "Evidence [1]."
        self.assertEqual(main(["--rag", *args]), 0)
        self.assertIn("[1] b.pdf, p. 2", self.out.getvalue())
        self.ask.return_value = INSUFFICIENT
        self.assertEqual(main(["--rag", *args]), 0)
        self.assertIn(INSUFFICIENT, self.out.getvalue())

    @patch("my_rag_project.embeddings.Encoder", side_effect=EncoderError("model unavailable"))
    def test_no_silent_fallback(self, factory):
        write_fixture(self.root / "x.pdf")
        with self.assertRaises(SystemExit):
            main(["--retriever", "vector", "tokens"])
        factory.assert_not_called()
        with self.assertRaises(SystemExit):
            main(["--rag", "--retriever", "vector", "tokens"])
        self.assertIn("model unavailable", self.err.getvalue())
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
        self.assertIn("[1] Reflection tokens improve retrieval.", self.ask.call_args.args[0])
        self.assertIn("[1] example.pdf, p. 2, passage 1", self.out.getvalue())


class CorpusTests(unittest.TestCase):
    def test_fixed_questions(self):
        cases = json.loads(Path(__file__).with_name("v1_questions.json").read_text(encoding="utf-8"))
        papers = Path("data/papers")
        required = {source for case in cases for source in case["sources"]}
        if not all((papers / name).is_file() for name in required):
            self.skipTest("Install the five local reference papers to run corpus checks.")
        passages = [p for p in split_pages(read_pages(papers)) if p.filename in required]
        for case in cases:
            with self.subTest(question=case["question"]):
                hits = search(case["question"], passages)
                found = {p.filename for _, p in hits}
                if case["sources"]:
                    self.assertTrue(set(case["sources"]) <= found, found)
                else:
                    self.assertFalse(hits)
