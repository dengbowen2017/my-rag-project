# My RAG Project

This project will be developed entirely through vibe coding, with Codex handling all code implementation under my guidance.

The project will evolve incrementally, starting with a simple LLM API call and gradually progressing toward a fully functional agentic RAG system.

All `AGENTS.md` files will be preserved in this repository to document how I guide Codex through each stage of development and how the system evolves over time.

The goal is not only to build an agentic RAG system, but also to explore how AI-assisted development can be used to incrementally design and implement a complex software system.

## Ask through the browser or API (V3)

Run `uv sync --locked` from the repository root. Put the [five papers](doc/plans/v1/plan.md#fixed-corpus) in `data/papers/`. Configure the local `.env` as described below for answers. Search and health work without a Gemini key.

Start the API in one terminal.

```sh
uv run --locked uvicorn my_rag_project.api:app --host 127.0.0.1 --port 8000 --workers 1
```

Start the browser interface in another terminal from the same directory.

```sh
uv run --locked python -m my_rag_project.ui
```

Open [Ask the papers](http://127.0.0.1:7860/) and try “Where are positional encodings added in the Transformer?” with keyword search. Verify the citation against page 6 of `1706.03762.pdf`. Switch to vector to compare. An answer may be withheld if the retrieved passages lack support.

Check [health](http://127.0.0.1:8000/health) or use [interactive API docs](http://127.0.0.1:8000/docs) to send this JSON to `POST /search` for ranked excerpts or `POST /ask` for a cited answer.

```json
{"question": "Where are positional encodings added in the Transformer?", "retriever": "keyword"}
```

The API sends up to five excerpts and the question to Gemini for grounded answers. Empty results skip generation. The Gemini request timeout is 30 seconds and the UI waits up to 90 seconds for the local API. The first vector request downloads BGE if needed and builds document vectors in memory. If it times out, check the server and retry after initialization. Restart the API after changing PDFs. Stop each process with Ctrl+C. Keep these unauthenticated services on loopback.

See the [response and error contract](doc/plans/v3/plan.md#http-contract) and [synchronous design](doc/adr/0005-v3-web-service.md). For redirected CLI output on Windows, set `$env:PYTHONUTF8 = "1"` in PowerShell if the system encoding cannot represent paper text.

## Search by meaning (V2)

Run `uv sync --locked` in the repository root. Use English queries and the five papers below. The first vector request downloads BAAI/bge-small-en-v1.5 into `.venv/bge`. Rebuilding the virtual environment removes this cache. No Gemini key is needed for search.

```powershell
uv run --locked my-rag-project --search --retriever vector "How can a model critique its own answer?"
uv run --locked my-rag-project --rag --retriever vector "Which similarity function does DPR use for question and passage vectors?"
```

For offline search after setup, set `$env:HF_HUB_OFFLINE = "1"` and run `uv run --offline --locked my-rag-project --search --retriever vector "What is multi-head attention?"`. RAG still needs Gemini access. Omitting `--retriever` or choosing `keyword` preserves V1 ranking. Direct questions do not accept this option.

Vector mode embeds each page-local passage on every invocation and returns up to five cosine neighbors. Higher scores indicate closer vectors within this method. Scores are not confidence estimates and cannot be compared with keyword counts. Even unrelated questions can return neighbors. Check the cited text. Inputs exceeding 512 model tokens including the query instruction are rejected.

Run `uv run --locked python scripts/evaluate_v2.py` for the [four-way evaluation](doc/plans/v2/plan.md#evaluation). It uses local embeddings and no Gemini calls. The overlap variant is confined to this experiment.

## Search papers and ask grounded questions (V1)

Run `uv sync --locked` from the repository root. Place the [five reference PDFs](doc/plans/v1/plan.md#fixed-corpus) in `data/papers/`. Search works offline without an API key. For grounded answers, configure Gemini as described below. The CLI sends the question and up to five selected excerpts to Gemini.

```powershell
uv run my-rag-project --search "What are reflection tokens in Self-RAG?"
uv run my-rag-project --rag "How do RAG-Sequence and RAG-Token differ?"
```

Search scores count distinct matching English terms. Queries with at least three keywords require two matches. If one paper fills all five slots, the best qualifying passage from another paper takes the last slot when available. For queries with uppercase acronyms, this second source must also match an acronym. Page numbers count from the first PDF page. Check citations against the original pages because extraction can reorder columns or distort formulas.

The [fixed evaluation questions](tests/v1_questions.json) run with the unit tests when all five PDFs are present. A missing corpus skips that check. The generated PDF fixtures run independently.

## Ask Gemini directly (V0)

V0 sends one question to Gemini 3.5 Flash-Lite through the native Gemini Developer API and prints the answer. You need uv, Python 3.12, and a Google AI Studio API key.

From the repository root, run the following in PowerShell. The conditional copy creates `.env` on a clean checkout and preserves a file you already configured.

```powershell
uv sync --locked
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
```

Set `GEMINI_API_KEY` in `.env`. The CLI defaults to `gemini-3.5-flash-lite` and reads `GEMINI_MODEL` if you configure one. Git ignores `.env`. Run the command from the directory that contains `.env`.

```powershell
uv run my-rag-project "What is 2 + 2? Reply with the number only."
```

Run the credential-free tests with `uv run --locked python -m unittest discover -s tests -v`. See the [V0 implementation plan](doc/plans/v0/plan.md) for the live acceptance check and [Google's model documentation](https://aistudio.google.com/docs/models/gemini-3.5-flash-lite) for model information.
