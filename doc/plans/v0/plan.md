# V0 Implementation Plan · Minimal LLM Application

**Status** — The native Gemini integration passed local acceptance. GitHub delivery is pending.

**Delivery** — `stage-v00` → pull request into `main` → milestone `v00`. See the [V0 roadmap](../../roadmap.md#v0--minimal-llm-application) and the [project development guide](../../../AGENTS.md).

## Goal and Scope

From a clean checkout, a user can install the project with uv and run `uv run my-rag-project "<question>"` to get one text answer from Gemini 3.5 Flash-Lite. The CLI reads the Google AI Studio API key from `.env` in the current directory and reports common failures clearly.

V0 covers the Python CLI, one synchronous text request, local configuration, tests, and stage CI. Document loading, retrieval, citations, conversation state, streaming, and service infrastructure belong to later stages.

## Starting Point

- The repository specifies Python 3.12 as the development version, uses uv with a lockfile, and has no runtime dependencies.
- `pyproject.toml` declares the `my-rag-project` command, but the checkout has no `src/my_rag_project/` package. `main.py` and `src/test.py` are placeholder code.
- The shared CI checks Python syntax. V0 needs a stage workflow that installs the project and exercises the actual CLI and its error handling.

## Architecture

Use the Google Gen AI SDK and the native `generate_content` method with `gemini-3.5-flash-lite`, the model the project owner selected for V0. The [accepted ADR](../../adr/0002-v0-native-gemini-api.md) records the trade-offs and alternatives. [Google text generation documentation](https://aistudio.google.com/docs/text-generation?generate-content=true)

The CLI uses `python-dotenv` to read `GEMINI_API_KEY` and the optional `GEMINI_MODEL` from `.env`. If no model is set, it uses `gemini-3.5-flash-lite`. The local file is ignored by Git. `.env.example` has a blank key and the default model ID. Live use requires network access, a valid Google AI Studio key, model access, and available quota.

The CLI validates the question and configuration, sends one text input to the Gemini Developer API, and prints the text result. The SDK has a 30-second timeout and a single HTTP attempt. Configuration and provider errors go to standard error with a nonzero exit code. The local `.env` file supplies the credential without putting it in command arguments or Git history.

## Implementation Sequence

1. Record the Google AI Studio decision, update `.env.example`, and keep the existing private `.env` and Git ignore rule.
2. Align the uv package layout with the declared `my_rag_project:main` entry point and retire the placeholder files. Add the approved dependency and update `uv.lock`.
3. Implement argument parsing, environment validation, and the single model request. Handle missing or blank input, missing configuration, authentication errors, timeouts, other provider failures, and empty text results.
4. Add focused tests with Python's `unittest` and `unittest.mock`. Use the [V0 workflow](../../../.github/workflows/stage-v00.yml) for pushes to `stage-v00` and PRs from it to `main`. Run the locked installation, the CLI help smoke check, and the unit tests in stage CI.
5. Add English setup and PowerShell examples to `README.md`. Run the acceptance checks and record each result below before merging and tagging the milestone.

## Acceptance Checks

| Check | Procedure | Expected result |
| --- | --- | --- |
| Clean install | In a clean checkout, run `uv sync --locked`. | The project and its locked dependencies install successfully. |
| CLI smoke check | With no configured API key, run `uv run --locked my-rag-project --help`. | Usage is printed and the process exits successfully. |
| Configuration validation | Use test fixtures for a missing `.env` and a blank key. Test a blank question with valid fixture configuration. | The CLI reports the missing key or invalid question on standard error, returns a nonzero exit code, and makes no model request. |
| Mocked model response and failures | Run `uv run --locked python -m unittest discover -s tests -v`. Mock the SDK boundary for a successful response, authentication error, timeout, other provider failure, and empty text. | A successful call prints the expected text and exits zero. Failures return nonzero with a useful message. The expected model and question reach the SDK once for a valid request. Tests run without provider credentials or network access to the provider. |
| Live API request | Set `GEMINI_API_KEY` in the local `.env` and use the default `gemini-3.5-flash-lite`. Run `uv run my-rag-project "What is 2 + 2? Reply with the number only."` from the repository root. | The CLI prints `4` and exits zero. A valid key, model access, and available quota are required. |
| GitHub delivery | Verify shared and stage CI on the PR. After merging, verify shared CI on the landed `main` commit. Push its annotated `v00` tag and inspect the milestone workflow result. | Required checks pass, the tag points to the landed commit, and the `v00` GitHub Release exists. |

## Completion Record

- The Google AI Studio integration supersedes the original AiHubMix integration.
- Automated verification passed all six credential-free unit tests.
- On December 2, 2026, the installed CLI called `gemini-3.5-flash-lite` with the acceptance question, printed `4`, and exited with code 0.
