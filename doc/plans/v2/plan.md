# V2 · Modular RAG

**Status** — Approved on December 23, 2026. English only. See [ADR 0004](../../adr/0004-v2-modular-retrieval.md).

## Goal and scope

Meet the [V2 roadmap](../../roadmap.md#v2--modular-rag) by tracing a question from a local PDF to ranked evidence and a cited answer. Measure how splitting and ranking affect retrieval independently. Keep the five PDFs, pypdf, Gemini and the installed CLI. Defer web APIs, databases, persistent document vectors, automated ingestion, hybrid ranking and reranking.

## Starting point and design

V1 splits paragraphs within each page at 1,200 characters. Its [completion record](../v1/plan.md#completion-record) reports 286 passages across 83 pages. Recheck this baseline before refactoring. Preserve stop words, minimum overlap, tie order and the second-source heuristic.

| Module | Responsibility |
| --- | --- |
| `__init__.py` | Preserve the installed entry point. Parse arguments, select a ranker, print results and handle errors. |
| `documents.py` | Extract normalized pages in filename and page order. Retain one-based PDF page numbers and warnings for unreadable files. |
| `chunking.py` | Produce immutable chunks with text, filename, page and one-based position on the page. |
| `embeddings.py` | Load FastEmbed only for vector requests. Batch document encoding and encode questions with the same model using the appropriate query instructions once. |
| `retrieval.py` | Return ordered hits containing a chunk and score. Keep both ranking functions independent of Gemini. |
| `generation.py` | Reuse the Gemini call, construct evidence prompts, validate reference numbers and resolve them to original locations. |

For a direct question, call Gemini without reading papers. For search or RAG, load pages, split once, rank and take up to five hits. Search stops there. RAG passes numbered evidence to Gemini. Resolve each number against that request's ordered hits. Return insufficient evidence without a model call for empty results. Reject unknown citations and allow explicit abstention.

Use the filename as the local document ID. Derive chunk IDs from filename, PDF page, splitting configuration and page-local ordinal. IDs repeat for unchanged text, extraction and settings. They may change when a PDF or splitter changes. Display the human-readable V1 location independently of rank.

## CLI

```powershell
uv run my-rag-project "What is 2 + 2?"
uv run my-rag-project --search "What are reflection tokens in Self-RAG?"
uv run my-rag-project --search --retriever vector "How can a model critique its own answer?"
uv run my-rag-project --rag --retriever vector "How do RAG-Sequence and RAG-Token differ?"
```

Accept `--retriever keyword|vector` only with `--search` or `--rag`. Omission keeps keyword ranking. Label scores by method. A model load failure must explain how to retry or select keyword mode. Never silently switch methods.

## Implementation order after approval

1. Run the existing suite and five-paper baseline. Freeze the independent questions and expected evidence before tuning.
2. Extract modules without changing V1 output contracts. Test both citation mapping and direct mode independently.
3. Keep V1 splitting as default. Add an evaluation-only variant with the same paragraph and page boundaries, 1,200-character maximum and up to 100 characters of whole-word overlap between adjacent windows within a paragraph. Ensure forward progress. Count how many windows actually change.
4. Lock FastEmbed and NumPy with uv. Verify Python 3.12 installation, CPU inference, model download and offline reuse on the target machine. Check untruncated token lengths with the model tokenizer including special tokens and prefixes. Fail clearly on overflow and review splitting before continuing.
5. Normalize nonzero vectors and compute matrix–query dot products. Reject invalid dimensions, nonfinite values and zero norms. Sort descending with stable source order for ties. Keep raw top-five cosine results for evaluation. Avoid guessing a similarity cutoff.
6. Connect the CLI, run the evaluation and update the README with setup, costs, examples and limitations. Record the decision and outcomes before delivery.

## Evaluation

Use [V1 questions](../../../tests/v1_questions.json) for development and regression only. Require all five files and report skips as incomplete. Preserve the six positive source sets and the Neptune negative case for default keyword search.

Before tuning, create `tests/v2_questions.json` with one new exact-term question and one equivalent paraphrase per paper, a two-paper comparison and two unrelated questions. Verify expected filenames and supporting PDF pages manually. Freeze the set and keep it out of parameter selection. Report any later reuse for tuning.

| Run | Splitter | Ranker |
| --- | --- | --- |
| A | V1 | Keyword |
| B | V1 | Vector |
| C | Overlap | Keyword |
| D | Overlap | Vector |

Compare A/B and C/D for ranking, A/C and B/D for overlap. Reuse identical chunks within each pair of rankers. Report per-question ranks, fraction of expected papers in the top five and count of questions covering all expected papers. Break results down by exact terms, paraphrases and comparison. Inspect whether the retrieved text actually supports the answer. Report duplicate evidence and misses. Record model revision, settings, chunk counts, document encoding time and query ranking time separately from downloads.

Exclude negatives from source recall. Record returned hits and inspect RAG abstention separately. A nearest neighbor can be unrelated. Do not equate a high score or a valid reference number with factual support. Completion requires a reproducible comparison, including regressions, without assuming a vector win.

## Verification and delivery

- Run `uv sync --locked`, `uv run --locked my-rag-project --help` and `uv run --locked python -m unittest discover -s tests -v` in [shared CI](../../../.github/workflows/ci.yml). Use small pages and known vectors to check boundaries, IDs, cosine order, ties, invalid inputs and fewer than five hits. Mock model calls for CLI routing, failure paths, abstention and citation mapping in both modes. Keep the five-paper keyword regression active.
- Locally run the CLI examples and repeat vector search after caching with network access disabled. Check keyword search without credentials or model files. Run all four evaluation configurations with real embeddings where applicable and save the reproduction command and results here.
- With local Gemini credentials, run both RAG modes on the same exact question, paraphrase, comparison and negative cases. Check cited statements against PDF pages, both sources for comparison and explicit abstention for unrelated questions. Record unsupported claims as failures. Smoke-test direct mode separately.
- Follow the [delivery rules](../../../AGENTS.md#stage-branches-and-delivery). Verify PR checks and post-merge CI, then retain the remote stage branch.

## Completion record

The 150-character overlap produced 520 tokens on Self-RAG page 8. At 125 characters the maximum was 515. At 100 it was 499, within the 512-token limit. This adjustment used only token counts before evaluation. The original splitter peaked at 466.

### Local verification on December 23, 2026

The V1 baseline had 83 pages, 286 passages and 15 passing tests. The suite passed after each step (15, 17, 18, 20, 22 tests through V2.5). Locked sync, installed help, all 22 offline tests and the five-paper keyword regression passed. Provider and encoder calls in unit tests use mocks. Separate CPU checks used Python 3.12.14, FastEmbed 0.10.0, four threads and Qdrant/bge-small-en-v1.5-onnx-Q revision aa8f8b060edb00e03bfdd08813a2949946c8ba55. Cached search worked with HF_HUB_OFFLINE=1. The model produced 384 components per text.

### Four-way comparison

Run `uv run --locked python scripts/evaluate_v2.py` from the repository root. The [frozen cases](../../../tests/v2_questions.json) were written before ranking changes using pypdf text from the five source pages. Each row shows first source ranks for the five exact and five paraphrased questions in file order. A dash indicates a miss. The comparison lists DPR then FiD. Page counts require every designated page for a question in the top five. Negatives show returned hit counts.

| Run | Exact | Paraphrases | Comparison | Complete sources | Complete pages (exact / paraphrase / comparison) | Negatives | Mean rank ms |
| --- | --- | --- | --- | --- | --- | --- | --- |
| A | 1 1 1 1 1 | 1 1 1 - 1 | 1/3 | 10/11 | 5/1/0 | 0, 4 | 10.572 |
| B | 1 1 1 1 1 | 1 1 1 2 1 | 1/2 | 11/11 | 5/3/0 | 5, 5 | 0.641 |
| C | 1 1 1 1 1 | 1 1 1 - 1 | 1/2 | 10/11 | 5/1/0 | 0, 4 | 10.973 |
| D | 1 1 1 1 1 | 1 1 1 5 1 | 1/2 | 11/11 | 4/2/0 | 5, 5 | 0.743 |

Mean source recall was 100% on exact and comparison questions for all runs. Paraphrase recall was 80% for keywords and 100% for vectors. Only the FiD paraphrase changed source coverage. Overlap added 11 chunks (297 total, 217 texts absent from the baseline). It reduced vector page coverage. No top five contained identical texts. Partial redundancy was not quantified. Keep default splitting and keyword ranking. This small sample cannot establish general superiority.

Document encoding took 12.955 s for A/B chunks and 13.523 s for C/D chunks, shared only within the experiment. Keyword search alone skips encoding. Timings are a single local run. Ranking averages cover 13 questions and exclude PDF parsing, downloads, inference and generation. They do not measure CLI latency.

### Live Gemini checks

Direct arithmetic returned 4. The CLI examples ran. Vector RAG distinguished sequence and token marginalization with references to 2005.11401.pdf page 3, passages 1 and 2. Both modes correctly answered the DPR dot-product question citing 2004.04906.pdf page 3. Both reported insufficient evidence on each negative (one keyword case short-circuited without Gemini).

Both modes also abstained on the DPR paraphrase and comparison. These are unanswered positive cases. Neither paraphrase result included the designated DPR page. For the comparison, both returned both papers but missed at least one designated page. Keyword rank 3 (2007.01282.pdf, page 3, passage 2) explicitly describes both dot-product scoring and independent encoding. Abstention there missed available evidence. Page matches are a proxy. Evidence review sampled the live cases and did not grade every hit. Preserve these observations without tuning on the held-out questions.

Implementation and local comparison are complete. Live positive-case gaps remain open. Remote CI, PR and post-merge verification are pending.
