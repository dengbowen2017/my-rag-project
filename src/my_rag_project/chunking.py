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

    @property
    def location(self) -> str:
        return f"{self.filename}, p. {self.page}, passage {self.index}"


def split_pages(pages: list[Page]) -> list[Chunk]:
    chunks = []
    for page in pages:
        index = 0
        for paragraph in re.split(r"\n\s*\n", page.text):
            for text in textwrap.wrap(" ".join(paragraph.split()), width=1200):
                index += 1
                chunks.append(Chunk(page.filename, page.number, index, text))
    return chunks
