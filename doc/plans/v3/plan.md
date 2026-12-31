# V3 · Web service

**Status** — Complete for local V3 acceptance on January 1, 2027. Branch `stage-v03` started from `99fe7be` (V2, PR #3). See the delivery checks below.

## Goal and scope

The [V3 roadmap](../../roadmap.md#v3--web-service) calls for a local HTTP API and browser interface over the existing five English papers. A user can inspect ranked passages through FastAPI or ask a single grounded question through either FastAPI or Gradio. The browser displays a completed answer and the sources it cites.

Preserve direct Gemini access in the CLI only. Keep the current split, top five, keyword default, optional cosine ranking and strict evidence prompt. Defer uploads, persistent indexes, PostgreSQL, containers, public hosting, authentication, streaming, conversation history and ranking changes.

## Starting point and data flow

The [V2 plan and results](../v2/plan.md) and [ADR 0004](../../adr/0004-v2-modular-retrieval.md) establish the baseline. In V2 the [CLI](../../../src/my_rag_project/__init__.py) read and split PDFs per invocation, selected a ranker, handled empty hits, loaded Gemini settings and formatted failures. [Generation](../../../src/my_rag_project/generation.py) validates bracketed references and appends a printable source list. HTTP needs structured results without parsing terminal output.

1. The CLI parses arguments. FastAPI validates JSON. Gradio sends the question and retrieval method to FastAPI over HTTP. Only the API process needs the corpus and Gemini settings for browser use.
2. A shared service receives a trimmed question and method. It uses the existing document reader, splitter and rankers. Search returns ranked chunks and scores without reading Gemini credentials.
3. A grounded question runs that same search once. Empty hits end the request immediately. Otherwise the service builds the existing prompt and calls [native Gemini](../../adr/0002-v0-native-gemini-api.md). Preserve explicit abstention even when a vector query returns five hits.
4. Validate references once against this request's hits. Preserve their original rank numbers and first appearance order, removing repeated references. The CLI prints its existing bibliography. The API returns structured citations. Gradio renders the returned text and sources without reranking or calling Gemini.

## Decisions and approval

On December 31, 2026 the user selected synchronous calls for V3 and requested documentation of the deferred asynchronous design. See [ADR 0005](../../adr/0005-v3-web-service.md). The UI uses the existing `httpx2` dependency.

| Limitation and need | Proposal and alternatives | Cost or risk | Verification |
| --- | --- | --- | --- |
| CLI orchestration mixes terminal output with retrieval and generation. HTTP needs the same behavior. | Extract small functions in `service.py`. Keeping orchestration in the CLI would require capturing stdout or duplicating logic. | Refactoring could change exit codes or citation numbering. | Run existing CLI tests and compare ordered hits and citations across interfaces. |
| The CLI has no HTTP contract. | Use FastAPI, Pydantic models and Uvicorn with synchronous handlers for blocking work. A standard-library server would require manual validation and error mapping. | More dependencies and potential conflicts with the locked Gemini stack. | Verify locked installation, CLI help, validation and API tests on the project Python version. |
| A direct Gradio callback into retrieval would bypass the API. | Run Gradio separately on loopback. Use a server-side HTTP client with a finite timeout. Check existing `httpx2` compatibility before adding another direct client dependency. | Two processes, connection failures and timeout handling. | Stop the API and verify visible feedback and recovery after restart. |
| V2 measured about 13 seconds for document encoding in one local run. Repeating that work per request risks slow responses. | Load chunks once per API process and lazily reuse document vectors. Rebuilding per request is simpler. Disk persistence belongs to V4. | Memory use, stale PDFs and concurrent first requests. | Count loads and encodes, test concurrent initialization and compare first and repeated requests. |

## HTTP contract

Both POST routes accept a JSON object with required string `question` and optional `retriever` (`keyword` by default or `vector`). Trim whitespace. Reject blank questions, wrong types, unknown methods and extra fields. No client-supplied paths, credentials or model names.

| Route | Successful response |
| --- | --- |
| `GET /health` | HTTP 200 with `{"status":"ok"}` when the local corpus is ready. Never call Gemini or initialize embeddings. |
| `POST /search` | HTTP 200 with `status` (`ok` or `no_results`), `retriever` and ordered `hits`. Each hit has `id`, `score`, `text`, `filename`, `page` and `passage`. Empty results return an empty list. |
| `POST /ask` | HTTP 200 with `status`, `retriever`, `answer` and `citations`. For `answered`, return text with inline markers and cited items containing `id`, `filename`, `page` and `passage`. For `no_results` or `insufficient_evidence`, return a null answer and empty citations. |

IDs are one-based ranks within a request. Page and passage numbers are one-based and come from the original chunk. Scores retain the selected ranker's units. Never present all retrieved hits as citations.

Return errors as `{"error":{"code":"invalid_request","message":"Enter a question."}}` with a safe message appropriate to the cause.

| HTTP | Code | Condition |
| --- | --- | --- |
| 422 | `invalid_request` | Invalid JSON, invalid fields or a vector query exceeding 512 tokens including the prefix and special tokens |
| 503 | `corpus_unavailable` | Missing, unreadable or empty corpus |
| 503 | `encoder_unavailable` | Vector initialization or encoding failed |
| 503 | `model_unconfigured` | Generation requires missing or unreadable settings |
| 502 | `model_error` | Provider failure, incomplete generation, empty answer or invalid citations |
| 504 | `model_timeout` | Gemini timed out |
| 500 | `internal_error` | Unexpected application failure |

Keep credentials, absolute paths, tracebacks and raw provider responses out of HTTP errors and UI output. Gradio must distinguish an unreachable API from an API-reported Gemini failure and clear previous citations after any unsuccessful submission.

## Implementation order after approval

1. **Protect the baseline.** Verify shared CI on the V2 merge commit. Run the existing suite and capture CLI results on the [five PDFs](../v1/plan.md#fixed-corpus). Preserve the [CLI contract](../../adr/0003-v1-local-pdf-retrieval.md), including direct mode without PDFs.
2. **Extract the workflow.** Move shared orchestration into `service.py` and separate citation validation from terminal formatting in `generation.py`. Keep argument parsing, printing and exit codes in the CLI. Test empty hits, abstention, repeated and invalid references before adding HTTP.
3. **Start the API.** Update project dependencies and lockfile. Add `api.py` and request/response models in `schemas.py`. Use one Uvicorn worker. On startup load a snapshot of `data/papers/`. On corpus failure keep health and both POST routes available to report 503. Restart to reload changed or repaired PDFs.
4. **Expose search.** Add both rankers. Guard first vector initialization with a lock, publish only complete state and permit retry after failure. Serialize encoder access until safe concurrent use is established. Keep queries and hits request-local. Confirm keyword search still works after encoder failure.
5. **Expose grounded answers.** Implement the answer contract, map service failures and configure a bounded model timeout. Test with deterministic provider responses. Ensure no generation occurs for empty hits.
6. **Connect the browser.** Add `ui.py` with a question field, retrieval selector, submit action, result message and citation list. Bind both processes to loopback with public sharing disabled. Document startup order, first vector download, timeouts and restart behavior in the README.
7. **Verify and deliver.** Run the checks below, record evidence and remaining limitations, then open the stage PR under the [project delivery rules](../../../AGENTS.md#stage-branches-and-delivery).

## Acceptance and verification

### Shared CI

Reuse [shared CI](../../../.github/workflows/ci.yml). Run `uv sync --locked`, `uv run --locked my-rag-project --help` and `uv run --locked python -m unittest discover -s tests -v`. Use small synthetic chunks, an in-process API test client, mocked encoder and Gemini calls, and a stub HTTP transport for the Gradio callback. Require no local PDFs, credentials, network calls during tests or model downloads.

- Verify defaults, ordered top-five results, score values, one-based locations, citation order and CLI compatibility. Compare cosine scores with a tolerance.
- Exercise every documented error and both abstention paths. Assert no model call for invalid input or zero hits. Check that unrelated concurrent requests cannot exchange citations.
- Verify one successful document encoding across simultaneous first requests, fresh query encoding per search, recovery from a failed initialization and no encoder use for keyword requests.
- Check that the UI calls `/ask`, renders only returned citations and clears stale answers on errors. Use a simulated provider timeout and a separate connection failure.

### Local acceptance after implementation

Launch commands from the repository root in separate terminals are `uv run --locked uvicorn my_rag_project.api:app --host 127.0.0.1 --port 8000 --workers 1` and `uv run --locked python -m my_rag_project.ui`. Open Gradio at `http://127.0.0.1:7860`. Use the API at `http://127.0.0.1:8000`.

| Check | Input and expected evidence |
| --- | --- |
| Five-paper regression | Confirm all five files and run the [V1 cases](../../../tests/v1_questions.json). A skipped corpus check is incomplete. Without Gemini credentials, verify health and keyword search. |
| Real retrieval | Run the [13 frozen V2 cases](../../../tests/v2_questions.json) through CLI search and HTTP search in both modes. Compare ordered filename, page and passage tuples on identical chunks. Record differences against V2 and investigate any interface mismatch. Keep held-out cases out of tuning. |
| Live Gemini and browser | Ask “Where are positional encodings added in the Transformer?” via API and Gradio in both modes. Check the claim against `1706.03762.pdf`, page 6, and verify that displayed markers resolve to supporting passages. Compare support and source locations across independent calls. Record any abstention on a positive case. |
| Distinct feedback | Submit whitespace, then “What is the orbital period of Neptune?” with keyword search. Expect invalid input and zero hits respectively. Use a controlled failing provider in a local test instance to verify model failure via both interfaces. Label it simulated. Stop the API separately to verify connection feedback. |
| Negative evidence | Ask “What is the melting point of tungsten?” in vector mode with live Gemini. Inspect returned passages and require abstention if evidence is absent. Record unsupported claims as failures. |
| Resource reuse | Record startup, first and repeated search times separately for each method with the same question. Document model cache state and exclude generation. Restart and verify that the corpus is reloaded. |

## Completion record

### Local checks on December 31, 2026

Tested the working tree based on `99fe7be` with Windows, CPython 3.12.15 and five PDFs. The baseline passed 22 tests. After extraction and web integration, locked sync, installed CLI help, compilation and all 27 tests passed including the five-paper regression with no skips. Mocked checks covered concurrent encoding, retry, provider failure, timeout, invalid citations, disconnected API, redaction and UI feedback. A simulated failed corpus load followed by a new application lifespan recovered. The lifecycle hook uses the framework's async context manager. Request handlers, the Gradio callback, encoder and Gemini calls are synchronous.

### Real retrieval

With cached BGE files and offline model loading, all 26 comparisons (13 frozen cases × two methods) matched between installed CLI and live HTTP search, including ordered filename, page and passage. Redirected CLI output required `PYTHONUTF8=1` on this Windows machine. V2 splitting yielded 286 chunks. In-process startup took 1.37 s from entering TestClient through corpus load, excluding imports. One local pair of HTTP searches for the positional encoding question took 38 ms then 15 ms for keyword and 10.18 s then 8 ms for vector. The first vector call included document encoding. These single observations exclude generation and do not estimate throughput.

### Live Gemini and browser

The API and Gradio both answered the positional encoding question in keyword mode with [4], `1706.03762.pdf` page 6, passage 1. The PDF confirms the addition to input embeddings at the bottoms of the encoder and decoder stacks. Both vector calls abstained on that positive case. Rank 4 contained page 6 passage 2 and the top five omitted passage 1. Preserve this gap without tuning on the frozen case. The live vector API also abstained on tungsten. The browser distinguished whitespace, Neptune with zero hits and insufficient evidence, clearing prior citations.

### Controlled failure checks

With a local Uvicorn instance and a simulated Gemini read timeout, Gradio displayed “Gemini timed out. Try again.” with empty citations. After stopping the API, the UI callback reported an unreachable local service. Both test servers were stopped.

### Exception handling follow-up

The encoder and citation validator now raise their own errors directly. Both endpoints use the same encoder handler. Only FastEmbed construction and inference use broad SDK exception handling. Unexpected vector shape failures reach the generic 500 response. All 29 tests passed, including the five-paper regression and simulated SDK failures. With cached BGE and offline loading, a 520-word repeated query returned 422 from both endpoints. A subsequent vector search returned five hits. This follow-up used no live Gemini calls.

### V3 review follow-up

Gemini transport errors and completion checks now live in `generation.py`. Require a candidate with finish reason `STOP` and nonblank text. Grounded answers also require well-formed, in-range numeric citations. Documented error responses share the runtime error schema. Response validators enforce status consistency with hits, answer text and citations.

Compilation and all 32 tests passed. In-process API checks with simulated Gemini SDK responses returned 502 for token-limited output even with a complete citation, 502 for a broken citation with normal completion and 200 for a valid response. The generated OpenAPI document listed the expected errors for all three endpoints. With cached BGE and five PDFs, two oversized vector queries followed by two valid searches initialized one encoder, returned 422 twice and then returned five hits twice. No live provider call was made during this follow-up.

### Final acceptance on January 1, 2027

The V3 web service meets the roadmap criteria. Verification used the final stage files in this commit on Windows with Python 3.12.15, the five reference PDFs and cached BGE weights. The V2 ranking and strict prompt remain unchanged.

| Check | Final result |
| --- | --- |
| Local CI equivalents | Python compilation, locked sync and installed CLI help passed. All 35 tests passed with no skips, including the five-paper regression. SDK failures and concurrency scenarios used mocks. |
| Corpus and resources | Without a credential file, health and keyword search succeeded. Application startup took 1.89 s excluding imports. A second application lifespan loaded a fresh snapshot with the same 286 chunks. |
| Retrieval parity | All 26 installed CLI and live HTTP search pairs matched in ordered filename, page and passage across 13 frozen questions and both methods. First source ranks and negative hit counts matched V2 runs A and B. Complete source sets remained 10/11 for keyword and 11/11 for vector. |
| Live Gemini | The API and Gradio independently returned a supported keyword answer about positional encodings with citation [4] to page 6, passage 1 of `1706.03762.pdf`. Both abstained in vector mode. Its top five still contained passage 2 on that page and omitted passage 1. This remains a positive-case retrieval gap. The live vector API abstained on tungsten despite five hits. |
| Feedback | The browser distinguished whitespace, no keyword matches for Neptune and insufficient evidence, with no stale citations. A simulated Gemini timeout returned HTTP 504 and a distinct Gradio callback message. Stopping the API produced a different connection message. Both local servers were stopped. |

Two consecutive HTTP searches took 11.7 ms and 10.0 ms for keyword, then 16.11 s and 10.4 ms for vector. The first vector call included document encoding. These individual samples exclude Gemini and were collected alongside the CLI evaluation. They demonstrate reuse and do not establish a latency target.

### Delivery

Shared CI passed on the V2 base `99fe7be`. Check [repository CI](https://github.com/dengbowen2017/my-rag-project/actions/workflows/ci.yml) for the stage push and PR before merging. Verify CI on the resulting main commit before beginning V4.
