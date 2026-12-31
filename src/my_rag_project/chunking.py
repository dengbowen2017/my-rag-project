import re
import textwrap
from dataclasses import dataclass

from .documents import Page


@dataclass(frozen=True)
class Chunk:
    filename: str
    page: int
    index: int
    text: str
    width: int = 1200
    overlap: int = 0

    @property
    def chunk_id(self) -> str:
        return f"{self.filename}:p{self.page}:{self.width}-{self.overlap}:{self.index}"

    @property
    def location(self) -> str:
        return f"{self.filename}, p. {self.page}, passage {self.index}"


def windows(text: str, width: int, overlap: int):
    if not overlap:
        yield from textwrap.wrap(text, width=width)
        return

    start = 0
    while start < len(text):
        end = min(start + width, len(text))
        if end < len(text) and text[end] != " ":
            boundary = text.rfind(" ", start + 1, end)
            if boundary != -1:
                end = boundary
        yield text[start:end]
        if end == len(text):
            break
        # Split oversized words without dropping characters or repeating fragments.
        if text[end] != " ":
            start = end
            continue
        following = end + 1
        next_end = text.find(" ", following)
        if next_end == -1:
            next_end = len(text)
        # Reserve room for at least one new word on the next iteration.
        earliest = max(start + 1, end - overlap, next_end - width)
        boundary = text.find(" ", earliest - 1, end)
        start = boundary + 1 if boundary != -1 else following


def split_pages(pages: list[Page], width: int = 1200, overlap: int = 0) -> list[Chunk]:
    if not 0 <= overlap < width:
        raise ValueError("Require 0 <= overlap < width")
    chunks = []
    for page in pages:
        index = 0
        for paragraph in re.split(r"\n\s*\n", page.text):
            for text in windows(" ".join(paragraph.split()), width, overlap):
                index += 1
                chunks.append(Chunk(page.filename, page.number, index, text, width, overlap))
    return chunks
