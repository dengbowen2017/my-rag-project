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
