# ADR 0002 · Native Gemini API for V0

**Status** — Accepted on December 2, 2026. Supersedes [ADR 0001](0001-v0-aihubmix-chat-completions.md).

## Context and Decision

The project owner selected Google AI Studio for V0 and chose Gemini 3.5 Flash-Lite after evaluating model access. Use the Google Gen AI Python SDK and the Gemini Developer API's native `generate_content` endpoint for one synchronous text request. Configure the client explicitly for the Developer API with the key from the local `.env`. Default to `gemini-3.5-flash-lite` when `GEMINI_MODEL` is unset. [Google Gemini text generation documentation](https://aistudio.google.com/docs/text-generation?generate-content=true)

## Alternatives

The previous gateway integration depends on a different account and an OpenAI-compatible endpoint. Google also offers an OpenAI compatibility layer and a native Interactions API. Native `generate_content` directly covers the single-turn text use case.

## Consequences and Evaluation

The switch replaces the OpenAI SDK and retains the existing CLI and dotenv parser. HTTPX2 exceptions distinguish transport failures from Gemini API errors. The live check relies on Google project access, quota, and any applicable billing. Use a short, non-sensitive question to verify the installed CLI and mock the SDK boundary for credential-free tests. See the [V0 plan](../plans/v0/plan.md).
