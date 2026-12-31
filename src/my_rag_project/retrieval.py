import re

from .chunking import Chunk


STOP_WORDS = set(
    "a an and are as at be by do does for how in is of on or the to use what when with".split()
)


def keywords(text: str) -> set[str]:
    return set(re.findall(r"[a-z0-9]+", text.casefold())) - STOP_WORDS


def search(question: str, passages: list[Chunk]) -> list[tuple[int, Chunk]]:
    terms = keywords(question)
    minimum = 2 if len(terms) >= 3 else 1
    hits = []
    for passage in passages:
        score = len(terms & keywords(passage.text))
        if score >= minimum:
            hits.append((score, passage))
    # Stable sorting preserves the filename, page and passage order for ties.
    hits.sort(key=lambda hit: -hit[0])
    top = hits[:5]
    # For comparisons, favor a second source that mentions the named acronym.
    acronyms = {word.lower() for word in re.findall(r"\b[A-Z]{2,}\b", question)}
    if len(top) == 5 and len({p.filename for _, p in top}) == 1:
        for candidate in hits[5:]:
            passage = candidate[1]
            if passage.filename == top[0][1].filename:
                continue
            if acronyms and not acronyms.intersection(keywords(passage.text)):
                continue
            top[-1] = candidate
            break
    return top


def cosine_search(passages: list[Chunk], vectors, query, k: int = 5) -> list[tuple[float, Chunk]]:
    import numpy as np

    matrix = np.asarray(vectors, dtype=np.float64)
    query = np.asarray(query, dtype=np.float64)
    if k < 1 or query.ndim != 1 or matrix.shape != (len(passages), query.size):
        raise ValueError("Expected one matching vector per chunk and a positive result limit.")
    norms = np.linalg.norm(matrix, axis=1)
    length = np.linalg.norm(query)
    if not (np.isfinite(norms).all() and np.isfinite(length) and length and norms.all()):
        raise ValueError("Vectors must have finite, nonzero lengths.")
    scores = (matrix / norms[:, None]) @ (query / length)
    order = np.argsort(-scores, kind="stable")[:k]
    return [(float(scores[i]), passages[i]) for i in order]
