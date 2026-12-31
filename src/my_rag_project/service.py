from dataclasses import dataclass
from pathlib import Path
from threading import Lock
from typing import Literal

from dotenv import dotenv_values

from .chunking import Chunk, split_pages
from .documents import read_pages
from .generation import INSUFFICIENT, ask_model, build_prompt, cited_passages
from .retrieval import cosine_search, search


@dataclass
class Answer:
    status: Literal["answered", "no_results", "insufficient_evidence"]
    text: str | None
    citations: list[tuple[int, Chunk]]


class ConfigurationError(ValueError):
    pass


class Corpus:
    def __init__(self, directory: Path):
        self.chunks = split_pages(read_pages(directory))
        self._encoder = None
        self._vectors = None
        self._lock = Lock()

    def retrieve(self, question: str, method: str) -> list[tuple[float, Chunk]]:
        if method == "keyword":
            return search(question, self.chunks)
        if method != "vector":
            raise ValueError("Unknown retrieval method.")
        from .embeddings import Encoder

        with self._lock:
            if self._encoder is None:
                self._encoder = Encoder()
            query = self._encoder.query(question)
            if self._vectors is None:
                vectors = self._encoder.documents([chunk.text for chunk in self.chunks])
                # Publish only a matrix that passed shape and norm checks.
                hits = cosine_search(self.chunks, vectors, query)
                self._vectors = vectors
                return hits
        return cosine_search(self.chunks, self._vectors, query)

    def ask(self, question: str, method: str, env_file: Path) -> Answer:
        hits = self.retrieve(question, method)
        if not hits:
            return Answer("no_results", None, [])
        answer = generate(build_prompt(question, hits), env_file)
        if answer == INSUFFICIENT:
            return Answer("insufficient_evidence", None, [])
        return Answer("answered", answer, cited_passages(answer, hits))


def generate(question: str, env_file: Path) -> str:
    try:
        settings = dotenv_values(env_file, interpolate=False, encoding="utf-8-sig")
    except (OSError, UnicodeError):
        raise ConfigurationError("could not read .env as UTF-8 from the current directory")

    api_key = (settings.get("GEMINI_API_KEY") or "").strip()
    model = (settings.get("GEMINI_MODEL") or "").strip() or "gemini-3.5-flash-lite"
    if not api_key:
        raise ConfigurationError("set GEMINI_API_KEY in .env")

    return ask_model(question, api_key, model)
