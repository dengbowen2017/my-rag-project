# ADR 0001 · AiHubMix Chat Completions for V0

**Status** — Superseded by [ADR 0002](0002-v0-native-gemini-api.md).

## Context

V0 needs one hosted text model behind the command-line entry point. The project owner selected AiHubMix and Coding GLM 5.4 (free) and will place the API key in a local `.env` file. AiHubMix documents an OpenAI-compatible Chat Completions endpoint for this model. [AiHubMix model documentation](https://aihubmix.com/model/coding-glm-5.4-free)

## Decision

Use the `openai` Python SDK as the client for `https://aihubmix.com/v1` and select the model through `AIHUBMIX_MODEL`. Use `python-dotenv` to read `.env` from the working directory. Keep the provider URL fixed and send one synchronous request with client retries disabled. Track `.env.example` with a blank key and keep `.env` ignored by Git.

The project owner later selected Gemma 4 31B It (free) for the AiHubMix integration. The configuration template uses `gemma-4-31b-it-free`, which AiHubMix documents for the same Chat Completions endpoint. [AiHubMix Gemma model documentation](https://aihubmix.com/model/gemma-4-31b-it-free)

## Alternatives

- A direct HTTP client would reduce reliance on the SDK and require local request, response, and error handling.
- The original plan proposed OpenAI's hosted Responses API. The selected AiHubMix model has a provider-documented Chat Completions integration.
- Using only shell environment variables would avoid dotenv parsing. The project owner requested a shared local file for configuration.

## Consequences and Evaluation

V0 adds two direct dependencies and relies on AiHubMix availability, account access, and quota. Mock the provider in automated checks and verify the configured model and CLI error handling. Complete one live request after the project owner supplies the key. Record those results separately in the [V0 plan](../plans/v0/plan.md).
