# V1 Implementation Plan · Minimal RAG

**Status** — Local acceptance passed on `stage-v01`. GitHub delivery is pending.

## Goal and scope

Follow the [V1 roadmap](../../roadmap.md#v1--minimal-rag) to answer questions from five local research papers. The owner approved using original PDFs and pypdf for this stage. This adapts the roadmap's text inputs to the final paper assistant while keeping acquisition manual. Users should be able to inspect ranked passages, verify an answer against a specific PDF page, and recognize when the corpus lacks evidence.

## Fixed corpus

Save each linked version under `data/papers/` using the filename below. Page numbers count from the first PDF page, including any cover sheet. Keep the versions fixed when comparing later retrieval methods.

| Paper | Local filename | Source | Pages |
| --- | --- | --- | ---: |
| Attention Is All You Need | `1706.03762.pdf` | [1706.03762v7](https://arxiv.org/pdf/1706.03762v7) | 15 |
| Dense Passage Retrieval for Open-Domain Question Answering | `2004.04906.pdf` | [2004.04906v3](https://arxiv.org/pdf/2004.04906v3) | 13 |
| Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks | `2005.11401.pdf` | [2005.11401v4](https://arxiv.org/pdf/2005.11401v4) | 19 |
| Leveraging Passage Retrieval with Generative Models for Open Domain Question Answering | `2007.01282.pdf` | [2007.01282v2](https://arxiv.org/pdf/2007.01282v2) | 6 |
| Self-RAG: Learning to Retrieve, Generate, and Critique through Self-Reflection | `2310.11511.pdf` | [2310.11511v1](https://arxiv.org/pdf/2310.11511v1) | 30 |

## Design and decisions

V0 sends the question directly to Gemini. It cannot identify which local paper supports an answer. V1 adds retrieval before generation and exposes search independently so a missed source can be diagnosed before evaluating the model.

Manual Markdown excerpts would simplify ingestion but require curation for each paper. The approved pypdf approach adds a dependency and incurs parsing time on each invocation. Two-column layouts, hyphenation, and equations may distort extracted text. Compare returned passages with the PDF pages during acceptance. Defer semantic chunking and embeddings to V2 and automated acquisition and Docling to V7.

**[Approved CLI](../../adr/0003-v1-local-pdf-retrieval.md)** — Preserve the V0 positional question for direct model calls. Add mutually exclusive `--search` and `--rag` options for offline retrieval and grounded answers. Reuse the [Gemini decision](../../adr/0002-v0-native-gemini-api.md).

## Implementation sequence

1. Add pypdf with uv and update the lockfile. Read PDFs in filename order. Extract text page by page, normalize whitespace, and split on paragraph boundaries with a bounded fallback for long blocks. Keep each passage within one page and retain its filename, page number, and passage index. Report unreadable files and distinguish an unusable corpus from a valid search with no matches.
2. Tokenize questions and passages consistently, normalize case, and ignore common English function words. Rank by distinct matching query terms. Discard zero-score passages and break ties by filename, page, and passage index. Start with the top five passages. Print scores, text, and locations in search mode before loading any Gemini settings.
3. In RAG mode, pass only the selected passages, their numbered identifiers, and the question to Gemini. Treat the paper text as evidence. Ask for citations and an explicit insufficient-evidence response when needed. Resolve cited identifiers against the retrieved set and display filename and page. Reject unknown references. Skip generation for zero hits.
4. Add the fixed questions below to a machine-readable evaluation fixture. Test ranking, source mapping, zero hits, invalid references, unreadable PDFs, and V0 compatibility. Use small generated PDF fixtures and mocked Gemini calls in [shared CI](../../../.github/workflows/ci.yml). Run the five-paper evaluation locally and document setup and commands in the README.

## Fixed evaluation questions

| Question | Expected source or behavior |
| --- | --- |
| What is multi-head attention? | Transformer, 1706.03762 |
| How does dense passage retrieval use a dual encoder? | DPR, 2004.04906 |
| How do RAG-Sequence and RAG-Token differ? | RAG, 2005.11401 |
| How does Fusion-in-Decoder combine retrieved passages? | FiD, 2007.01282 |
| What are reflection tokens in Self-RAG? | Self-RAG, 2310.11511 |
| How does Self-RAG decide when to retrieve compared with the original RAG model? | Self-RAG and RAG, 2310.11511 and 2005.11401 |
| What is the orbital period of Neptune? | Insufficient evidence, even if incidental words match |

## Acceptance and verification

- Run `uv sync --locked`, `uv run --locked my-rag-project --help`, and `uv run --locked python -m unittest discover -s tests -v`. Verify the installed CLI and offline tests without credentials.
- Run `uv run my-rag-project --search "What are reflection tokens in Self-RAG?"` without a key. Verify the expected paper appears in the top five and inspect the cited page. Repeat for the other questions. Record expected source hits and misses, including both sources for the comparison.
- With a local Gemini key, run `uv run my-rag-project --rag "How do RAG-Sequence and RAG-Token differ?"`. Verify the distinction and each citation against the original PDF. Repeat with the Neptune question and require an explicit statement of insufficient evidence.
- Verify the historical V0 command still works. Complete the [stage delivery workflow](../../../AGENTS.md#stage-branches-and-delivery) through a PR into `main`. Verify shared CI after merging and retain `origin/stage-v01`.

## Completion record

On December 17, 2026, pypdf extracted 286 passages across all 83 pages. The initial ranking missed the original RAG paper in the comparison and retrieved an unrelated use of “period” for the Neptune question. Queries with three or more keywords now require two matches. If one source fills all five slots, the last slot can go to another paper matching a query acronym when present. This heuristic can omit useful single-term matches.

Locked installation, CLI help, and all 13 automated tests passed. The [fixed set](../../../tests/v1_questions.json) returned every expected paper in the top five for six answerable questions, including both papers for the comparison. The Neptune query returned zero hits. These are development-set results. They measure source coverage and do not establish answer accuracy on new questions.

The live Gemini CLI distinguished sequence-level and token-level retrieval and cited page 3 of 2005.11401.pdf, passages 1 and 2. The direct V0 arithmetic question returned 4. The Neptune CLI check reported insufficient evidence. Full manual review of all PDF text and GitHub delivery remain outstanding.
