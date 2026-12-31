import re
import sys
from dataclasses import dataclass
from pathlib import Path

from pypdf import PdfReader
from pypdf.errors import PyPdfError


@dataclass(frozen=True)
class Page:
    filename: str
    number: int
    text: str


def read_pages(directory: Path) -> list[Page]:
    pages = []
    for path in sorted(directory.glob("*.pdf")):
        paper = []
        try:
            with path.open("rb") as file:
                reader = PdfReader(file)
                for number, page in enumerate(reader.pages, start=1):
                    text = re.sub(r"(?<=\w)-\s*\n(?=[a-z])", "", page.extract_text())
                    if text.strip():
                        paper.append(Page(path.name, number, text))
        except (OSError, PyPdfError, ValueError) as error:
            print(f"Skipping {path.name}: {error}", file=sys.stderr)
            continue
        if not paper:
            print(f"No extractable text in {path.name}.", file=sys.stderr)
        pages.extend(paper)
    if not pages:
        raise ValueError(f"No readable PDF text in {directory}. Check the paper files.")
    return pages
