import unittest
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch

import httpx2
from fastapi.testclient import TestClient
from pydantic import ValidationError

from my_rag_project import api, ui
from my_rag_project.documents import Page
from my_rag_project.embeddings import EncoderError
from my_rag_project.generation import INSUFFICIENT
from my_rag_project.service import ConfigurationError
from my_rag_project.schemas import AnswerResponse, ErrorResponse, SearchResponse


class ContractTests(unittest.TestCase):
    def test_openapi_describes_error_bodies(self):
        paths = api.app.openapi()["paths"]
        for path, method, statuses in (
            ("/health", "get", {500, 503}),
            ("/search", "post", {422, 500, 503}),
            ("/ask", "post", {422, 500, 502, 503, 504}),
        ):
            responses = paths[path][method]["responses"]
            for status in statuses:
                schema = responses[str(status)]["content"]["application/json"]["schema"]
                self.assertEqual(schema["$ref"], "#/components/schemas/ErrorResponse")

    def test_response_models_reject_inconsistent_states(self):
        ref = dict(id=1, filename="paper.pdf", page=1, passage=1)
        for status, answer, citations in (
            ("answered", None, [ref]), ("answered", " ", [ref]), ("answered", "text", []),
            ("no_results", "text", []), ("insufficient_evidence", None, [ref]),
        ):
            with self.subTest(status=status, answer=answer), self.assertRaises(ValidationError):
                AnswerResponse(status=status, retriever="keyword", answer=answer, citations=citations)
        with self.assertRaises(ValidationError):
            SearchResponse(status="ok", retriever="keyword", hits=[])
        with self.assertRaises(ValidationError):
            SearchResponse(status="no_results", retriever="keyword", hits=[dict(ref, score=1, text="x")])


class AvailabilityTests(unittest.TestCase):
    @patch("my_rag_project.service.read_pages", side_effect=[ValueError("secret"), [Page("a.pdf", 1, "text")]])
    def test_restart_reloads_after_corpus_failure(self, read):
        with TestClient(api.app) as client:
            self.assertEqual(client.get("/health").status_code, 503)
            for path in ("/search", "/ask"):
                response = client.post(path, json={"question": "test"})
                self.assertEqual(response.status_code, 503)
                self.assertEqual(response.json()["error"]["code"], "corpus_unavailable")
        with TestClient(api.app) as client:
            self.assertEqual(client.get("/health").json(), {"status": "ok"})

    def test_disconnected_ui(self):
        with patch.object(ui.httpx2, "post", side_effect=httpx2.ConnectError("secret")):
            self.assertIn("Cannot reach", ui.ask("test", "keyword")[0])


class WebTests(unittest.TestCase):
    def setUp(self):
        self.read = self.enterContext(patch("my_rag_project.service.read_pages"))
        self.read.return_value = [Page(f"{n}.pdf", n, "reflection tokens") for n in range(1, 7)]
        self.model = self.enterContext(patch("my_rag_project.service.generate"))
        self.encoder = self.enterContext(patch("my_rag_project.embeddings.Encoder"))
        self.client = self.enterContext(TestClient(api.app, raise_server_exceptions=False))

    def check_error(self, response, status, code):
        self.assertEqual(response.status_code, status)
        self.assertEqual(ErrorResponse.model_validate(response.json()).error.code, code)
        self.assertNotIn("secret", response.text)

    def post(self, path, question="reflection tokens", **kwargs):
        return self.client.post(path, json={"question": question, **kwargs})

    def test_offline_keyword_search_and_empty_results(self):
        data = self.post("/search").json()
        self.assertEqual(data["retriever"], "keyword")
        self.assertEqual([h["id"] for h in data["hits"]], [1, 2, 3, 4, 5])
        self.assertEqual(data["hits"][0]["score"], 2)
        for path in ("/search", "/ask"):
            self.assertEqual(self.post(path, "Neptune").json()["status"], "no_results")
        self.encoder.assert_not_called()
        self.model.assert_not_called()
        self.read.assert_called_once()

    def test_invalid_requests_do_not_reach_the_model(self):
        for body in ({"question": "  "}, {"question": 3}, {"question": "x", "key": "secret"},
                     {"question": "x", "retriever": "unknown"}):
            with self.subTest(body=body):
                self.check_error(self.client.post("/ask", json=body), 422, "invalid_request")
        self.check_error(self.post("/search", "  "), 422, "invalid_request")
        self.model.assert_not_called()

    def test_browser_citations_and_failure_feedback(self):
        def post(url, json, **kwargs):
            self.assertTrue(url.endswith("/ask"))
            return self.client.post("/ask", json=json)

        self.enterContext(patch.object(ui.httpx2, "post", side_effect=post))
        self.model.return_value = "Evidence [2] [1] [2]"
        text, sources = ui.ask("reflection tokens", "keyword")
        self.assertIn("[2]", text)
        self.assertEqual(sources.splitlines(), ["[2] 2.pdf, p. 2, passage 1", "[1] 1.pdf, p. 1, passage 1"])
        self.model.return_value = INSUFFICIENT
        messages = [ui.ask(q, "keyword") for q in ("reflection tokens", "  ", "Neptune")]
        self.model.side_effect = TimeoutError("secret")
        messages.append(ui.ask("reflection tokens", "keyword"))
        self.assertEqual(len(set(messages)), 4)
        self.assertTrue(all(msg and not refs for msg, refs in messages))

    def test_failures_are_distinct_and_redacted(self):
        self.model.return_value = "secret [8]"
        self.check_error(self.post("/ask"), 502, "model_error")
        for error, status, code in (
            (TimeoutError("secret"), 504, "model_timeout"),
            (RuntimeError("secret"), 500, "internal_error"),
            (ConfigurationError("secret"), 503, "model_unconfigured"),
        ):
            self.model.side_effect = error
            self.check_error(self.post("/ask"), status, code)

    def test_vector_errors_preserve_their_source(self):
        encoder = self.encoder.return_value
        encoder.query.side_effect = EncoderError("secret", query_too_long=True)
        self.check_error(self.post("/search", retriever="vector"), 422, "invalid_request")
        encoder.query.side_effect = EncoderError("secret")
        self.check_error(self.post("/ask", retriever="vector"), 503, "encoder_unavailable")
        encoder.documents.assert_not_called()
        encoder.query.side_effect = None
        encoder.query.return_value = [1, 0]
        encoder.documents.return_value = [[1]] * 6
        self.check_error(self.post("/ask", retriever="vector"), 500, "internal_error")
        self.model.assert_not_called()
        encoder.documents.return_value = [[1, 0]] * 6
        self.assertEqual(self.post("/search", retriever="vector").status_code, 200)
        self.encoder.assert_called_once()

    def test_concurrent_vector_requests_after_failed_initialization(self):
        encoder = self.encoder.return_value
        encoder.documents.side_effect = [EncoderError("secret"), [[1, 0], [0, 1]] * 3]
        encoder.query.side_effect = lambda q: [1, 0] if q == "a" else [0, 1]
        self.check_error(self.post("/search", "a", retriever="vector"), 503, "encoder_unavailable")
        self.assertEqual(self.post("/search").status_code, 200)

        def first(q):
            hits = self.post("/search", q, retriever="vector").json()["hits"]
            self.assertAlmostEqual(hits[0]["score"], 1)
            return hits[0]["filename"]

        with ThreadPoolExecutor(2) as pool:
            self.assertEqual(list(pool.map(first, ["a", "b"])), ["1.pdf", "2.pdf"])
        self.encoder.assert_called_once()
        self.assertEqual(encoder.documents.call_count, 2)
