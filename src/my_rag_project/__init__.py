import argparse
import sys
from pathlib import Path

import httpx2
from dotenv import dotenv_values
from google import genai
from google.genai import errors, types

from .retrieval import INSUFFICIENT, build_prompt, cite_answer, read_papers, search


ENV_FILE = Path(".env")
PAPERS_DIR = Path("data/papers")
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
    parser = argparse.ArgumentParser(description="Ask Gemini directly or use local research papers.")
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--search", action="store_true", help="Search local PDFs offline")
    modes.add_argument("--rag", action="store_true", help="Answer using cited PDF passages")
    parser.add_argument("question", help="Question or search terms")
    args = parser.parse_args(argv)
    question = args.question.strip()
    if not question:
        parser.error("the question must contain text")

    if args.search or args.rag:
        try:
            hits = search(question, read_papers(PAPERS_DIR))
        except (OSError, ValueError) as error:
            parser.error(str(error))
        if not hits:
            print(INSUFFICIENT)
            return 0
        if args.search:
            for i, (score, passage) in enumerate(hits, start=1):
                print(f"[{i}] {passage.location} (score {score})\n{passage.text}\n")
            return 0
        question = build_prompt(question, hits)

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
            if args.rag:
                try:
                    answer = cite_answer(answer, hits)
                except ValueError as error:
                    print(error, file=sys.stderr)
                    return 1
            print(answer)
            return 0
        message = "Gemini returned no answer text."

    print(message, file=sys.stderr)
    return 1
