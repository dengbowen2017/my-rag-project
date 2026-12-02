# My RAG Project

This project will be developed entirely through vibe coding, with Codex handling all code implementation under my guidance.

The project will evolve incrementally, starting with a simple LLM API call and gradually progressing toward a fully functional agentic RAG system.

All `AGENTS.md` files will be preserved in this repository to document how I guide Codex through each stage of development and how the system evolves over time.

The goal is not only to build an agentic RAG system, but also to explore how AI-assisted development can be used to incrementally design and implement a complex software system.

## Run V0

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
