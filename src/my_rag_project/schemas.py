from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

Retriever = Literal["keyword", "vector"]


class Query(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    question: str = Field(min_length=1)
    retriever: Retriever = "keyword"


class ErrorDetail(BaseModel):
    code: str
    message: str


class ErrorResponse(BaseModel):
    error: ErrorDetail


class HealthResponse(BaseModel):
    status: Literal["ok"]


class Citation(BaseModel):
    id: int
    filename: str
    page: int
    passage: int


class Hit(Citation):
    text: str
    score: float


class SearchResponse(BaseModel):
    status: Literal["ok", "no_results"]
    retriever: Retriever
    hits: list[Hit]

    @model_validator(mode="after")
    def check_hits(self) -> Self:
        if (self.status == "ok") != bool(self.hits):
            raise ValueError("Only successful searches must contain hits.")
        return self


class AnswerResponse(BaseModel):
    status: Literal["answered", "no_results", "insufficient_evidence"]
    retriever: Retriever
    answer: str | None
    citations: list[Citation]

    @model_validator(mode="after")
    def check_answer(self) -> Self:
        if self.status == "answered":
            if not self.answer or not self.answer.strip() or not self.citations:
                raise ValueError("An answered question requires text and citations.")
        elif self.answer is not None or self.citations:
            raise ValueError("An unanswered question must have a null answer and no citations.")
        return self
