from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from . import ENV_FILE, PAPERS_DIR
from .chunking import Chunk
from .embeddings import EncoderError
from .generation import ModelError
from .schemas import AnswerResponse, ErrorDetail, ErrorResponse, HealthResponse, Query, SearchResponse
from .service import ConfigurationError, Corpus


@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        app.state.corpus = Corpus(PAPERS_DIR)
    except (ValueError, OSError):
        app.state.corpus = None
    yield


app = FastAPI(title="Local paper search", lifespan=lifespan)


def error_responses(*statuses: int):
    return {status: {"model": ErrorResponse} for status in statuses}


def failure(status: int, code: str, message: str):
    body = ErrorResponse(error=ErrorDetail(code=code, message=message))
    return JSONResponse(body.model_dump(), status_code=status)


@app.exception_handler(RequestValidationError)
def invalid_request(request, exc):
    return failure(422, "invalid_request", "Enter a question and choose keyword or vector.")


@app.exception_handler(EncoderError)
def encoder_failure(request, exc: EncoderError):
    if exc.query_too_long:
        return failure(422, "invalid_request", "Shorten the question or use keyword search.")
    return failure(503, "encoder_unavailable", "Vector search failed. Try keyword search.")


@app.exception_handler(ConfigurationError)
def configuration_failure(request, exc: ConfigurationError):
    return failure(503, "model_unconfigured", "Check the server's Gemini settings.")


@app.exception_handler(ModelError)
def model_failure(request, exc: ModelError):
    return failure(502, "model_error", "Gemini could not provide a valid cited answer.")


@app.exception_handler(Exception)
def unexpected_error(request, exc):
    return failure(500, "internal_error", "The request could not be completed.")


def unavailable():
    return failure(503, "corpus_unavailable", "Check the local papers and restart the API.")


@app.get("/health", response_model=HealthResponse, responses=error_responses(500, 503))
def health(request: Request):
    return {"status": "ok"} if request.app.state.corpus else unavailable()


def location(rank: int, chunk: Chunk):
    return dict(id=rank, filename=chunk.filename, page=chunk.page, passage=chunk.index)


@app.post("/search", response_model=SearchResponse, responses=error_responses(422, 500, 503))
def search(query: Query, request: Request):
    corpus = request.app.state.corpus
    if corpus is None:
        return unavailable()
    hits = corpus.retrieve(query.question, query.retriever)
    return {
        "status": "ok" if hits else "no_results",
        "retriever": query.retriever,
        "hits": [
            dict(**location(i, chunk), score=score, text=chunk.text)
            for i, (score, chunk) in enumerate(hits, 1)
        ],
    }


@app.post(
    "/ask", response_model=AnswerResponse, responses=error_responses(422, 500, 502, 503, 504)
)
def ask(query: Query, request: Request):
    corpus = request.app.state.corpus
    if corpus is None:
        return unavailable()
    try:
        result = corpus.ask(query.question, query.retriever, ENV_FILE)
    except TimeoutError:
        return failure(504, "model_timeout", "Gemini timed out. Try again.")
    return {
        "status": result.status,
        "retriever": query.retriever,
        "answer": result.text,
        "citations": [location(i, chunk) for i, chunk in result.citations],
    }
