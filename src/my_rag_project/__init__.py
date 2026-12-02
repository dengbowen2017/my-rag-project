import argparse
import sys
from pathlib import Path

import httpx2
from dotenv import dotenv_values
from google import genai
from google.genai import errors, types


ENV_FILE = Path(".env")
DEFAULT_MODEL = "gemini-3.5-flash-lite"


def _ask_model(question: str, api_key: str, model: str) -> str:
    http_options = types.HttpOptions(
        timeout=30_000,
        retry_options=types.HttpRetryOptions(attempts=1),
    )
    with genai.Client(vertexai=False, api_key=api_key, http_options=http_options) as client:
        response = client.models.generate_content(
            model=model,
            contents=question,
            config=types.GenerateContentConfig(max_output_tokens=1024),
        )

    return (response.text or "").strip()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Send one question to the configured Gemini model.")
    parser.add_argument("question", help="The question to send to the model")
    question = parser.parse_args(argv).question.strip()
    if not question:
        parser.error("the question must contain text")

    try:
        settings = dotenv_values(ENV_FILE, interpolate=False, encoding="utf-8-sig")
    except (OSError, UnicodeError):
        parser.error("could not read .env as UTF-8 from the current directory")

    api_key = (settings.get("GEMINI_API_KEY") or "").strip()
    model = (settings.get("GEMINI_MODEL") or "").strip() or DEFAULT_MODEL
    if not api_key:
        parser.error("set GEMINI_API_KEY in .env")

    try:
        answer = _ask_model(question, api_key, model)
    except httpx2.TimeoutException:
        message = "The Gemini request timed out. Try again."
    except httpx2.RequestError:
        message = "Could not connect to Gemini. Check your network connection."
    except errors.APIError as error:
        match error.code:
            case 400:
                message = "Gemini rejected the request (HTTP 400). Check the API key and model in .env."
            case 401 | 403:
                message = f"Gemini denied access (HTTP {error.code}). Check GEMINI_API_KEY and project permissions."
            case 404:
                message = "Gemini could not find the model (HTTP 404). Check GEMINI_MODEL and project access."
            case 429:
                message = "Gemini limited the request (HTTP 429). Check your Google project quota."
            case _:
                message = f"The Gemini request failed (HTTP {error.code}). Try again later."
    else:
        if answer:
            print(answer)
            return 0
        message = "Gemini returned no answer text."

    print(message, file=sys.stderr)
    return 1
