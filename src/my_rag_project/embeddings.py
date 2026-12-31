from copy import deepcopy
from pathlib import Path

import numpy as np

MODEL = "BAAI/bge-small-en-v1.5"
QUERY_PREFIX = "Represent this sentence for searching relevant passages: "


class Encoder:
    def __init__(self):
        try:
            from fastembed import TextEmbedding

            self.model = TextEmbedding(model_name=MODEL, cache_dir=str(Path(".venv/bge")), threads=4)
            # Count the exact model tokens, including special tokens, before inference.
            self.tokenizer = deepcopy(self.model.model.tokenizer)
            self.tokenizer.no_truncation()
            self.tokenizer.no_padding()
        except Exception as exc:
            raise ValueError(
                "Could not load BGE. Check the model cache or network and retry, "
                "or use --retriever keyword."
            ) from exc

    def _encode(self, texts: list[str]) -> np.ndarray:
        for i, text in enumerate(texts, 1):
            size = len(self.tokenizer.encode(text).ids)
            if size > 512:
                raise ValueError(f"BGE input {i} has {size} tokens (limit 512). Shorten the input.")
        try:
            return np.stack(list(self.model.embed(texts, batch_size=16)))
        except Exception as exc:
            raise ValueError("BGE encoding failed. Retry or use --retriever keyword.") from exc

    def documents(self, texts: list[str]) -> np.ndarray:
        return self._encode(texts)

    def query(self, question: str) -> np.ndarray:
        return self._encode([QUERY_PREFIX + question])[0]
