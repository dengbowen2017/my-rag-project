"""Run the frozen English retrieval comparison from the repository root."""

import json
from pathlib import Path
from statistics import mean
from time import perf_counter

from my_rag_project.chunking import split_pages
from my_rag_project.documents import read_pages
from my_rag_project.embeddings import Encoder
from my_rag_project.retrieval import cosine_search, search


def report(label, cases, results, elapsed):
    print(label, "mean ranking ms", round(mean(elapsed) * 1000, 3))
    for kind in ("exact", "paraphrase", "comparison", "negative"):
        coverage = []
        ranks = []
        pages_found = duplicates = 0
        for case, hits in zip(cases, results, strict=True):
            if case["kind"] != kind:
                continue
            expected = case["pages"]
            files = [chunk.filename for _, chunk in hits]
            duplicates += len(hits) - len({chunk.text for _, chunk in hits})
            if not expected:
                ranks.append(str(len(hits)))
                continue
            ranks.append("/".join(str(files.index(f) + 1) if f in files else "-" for f in expected))
            coverage.append(len(set(files) & expected.keys()) / len(expected))
            pages_found += all(any(c.filename == f and c.page == p for _, c in hits)
                               for f, p in expected.items())
        print(kind, " ".join(ranks), "duplicate texts", duplicates)
        if coverage:
            print("recall", mean(coverage), "complete", coverage.count(1), "pages", pages_found)


def main():
    cases = json.loads(Path("tests/v2_questions.json").read_text(encoding="utf-8"))
    required = {name for case in cases for name in case["pages"]}
    pages = [p for p in read_pages(Path("data/papers")) if p.filename in required]
    if len(required) != 5 or {p.filename for p in pages} != required:
        raise SystemExit("Incomplete five-paper corpus")
    encoder = Encoder()
    queries = [encoder.query(case["question"]) for case in cases]
    baseline = {c.text for c in split_pages(pages)}
    for overlap, labels in [(0, "AB"), (100, "CD")]:
        chunks = split_pages(pages, overlap=overlap)
        print("overlap", overlap, "chunks", len(chunks), "new", sum(c.text not in baseline for c in chunks))
        start = perf_counter()
        vectors = encoder.documents([c.text for c in chunks])
        print("document encoding seconds", round(perf_counter() - start, 3))
        for label in labels:
            results, elapsed = [], []
            for case, query in zip(cases, queries, strict=True):
                start = perf_counter()
                hits = (search(case["question"], chunks) if label in "AC"
                        else cosine_search(chunks, vectors, query))
                elapsed.append(perf_counter() - start)
                results.append(hits)
            report(label, cases, results, elapsed)


if __name__ == "__main__":
    main()
