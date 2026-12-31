from copy import deepcopy
from pathlib import Path

import numpy as np

MODEL = "BAAI/bge-small-en-v1.5"
QUERY_PREFIX = "Represent this sentence for searching relevant passages: "


class EncoderError(ValueError):
    def __init__(self, message: str, *, query_too_long: bool = False):
        super().__init__(message)
        self.query_too_long = query_too_long


class Encoder:
    def __init__(self):
        try:
            from fastembed import TextEmbedding

            self.model = TextEmbedding(model_name=MODEL, cache_dir=str(Path(".venv/bge")), threads=4)
        except Exception as exc:
            raise EncoderError(
                "Could not load BGE. Check the model cache or network and retry, "
                "or use --retriever keyword."
            ) from exc

        # Count tokens before FastEmbed applies truncation.
        self.tokenizer = deepcopy(self.model.model.tokenizer)
        self.tokenizer.no_truncation()
        self.tokenizer.no_padding()

    def _encode(self, texts: list[str], *, is_query: bool = False) -> np.ndarray:
        for i, text in enumerate(texts, 1):
            size = len(self.tokenizer.encode(text).ids)
            if size > 512:
                raise EncoderError(
                    f"BGE input {i} has {size} tokens (limit 512). Shorten the input.",
                    query_too_long=is_query,
                )
        try:
            vectors = list(self.model.embed(texts, batch_size=16))
        except Exception as exc:
            raise EncoderError("BGE encoding failed. Retry or use --retriever keyword.") from exc
        return np.stack(vectors)

    def documents(self, texts: list[str]) -> np.ndarray:
        return self._encode(texts)

    def query(self, question: str) -> np.ndarray:
        return self._encode([QUERY_PREFIX + question], is_query=True)[0]
